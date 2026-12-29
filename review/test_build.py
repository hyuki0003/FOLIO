import base64
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

from build import FILES, git_blob, inputs, pdf_layout, read_catalog, review_history, vector
from pin import candidate


def fixture_pdf():
    """Build one selectable line without a stored PDF or a TeX installation."""
    stream = b"BT /F1 12 Tf 24 72 Td (Page one) Tj ET\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 180 108] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"endstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(b"%d 0 obj\n" % number + obj + b"\nendobj\n")
    xref = len(pdf)
    size = len(objects) + 1
    pdf.extend(b"xref\n0 %d\n0000000000 65535 f \n" % size)
    for offset in offsets:
        pdf.extend(b"%010d 00000 n \n" % offset)
    pdf.extend(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n" % (size, xref))
    pdf.extend(b"%%EOF\n")
    return bytes(pdf)


class Starter(unittest.TestCase):
    def test_empty_reader_never_discovers_unregistered_manuscripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = root / "catalog.json"
            (root / "papers" / "unlisted").mkdir(parents=True)
            blank = {"repository": "", "papers": []}
            self.assertEqual(read_catalog(catalog), blank)
            self.assertFalse(catalog.exists())
            catalog.write_text('{"papers":[]}')
            self.assertEqual(read_catalog(catalog), blank)
            for data in [{}, {"papers": {}}, {"papers": [{"id": "unlisted"}]},
                         {"repository": "invalid", "papers": []}]:
                with self.subTest(data=data):
                    catalog.write_text(json.dumps(data))
                    with self.assertRaises(ValueError):
                        read_catalog(catalog)


class Publication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "papers/fixture"
        (self.folder / "exports").mkdir(parents=True)
        (self.folder / "main.tex").write_text(
            "\\documentclass{article}\n\\begin{document}\nPage one\n\\end{document}\n"
        )
        (self.folder / "references.bib").write_bytes(b"")
        (self.folder / "exports/preview.pdf").write_bytes(fixture_pdf())
        with zipfile.ZipFile(self.folder / "exports/source.zip", "w") as project:
            for name in FILES[:2]:
                project.write(self.folder / name, name)
        self.spec = {
            "id": self.folder.name,
            "blobs": {name: git_blob((self.folder / name).read_bytes()) for name in FILES},
        }
        self.library = {"repository": "example/work", "papers": [self.spec]}

    def test_review_history_keeps_repeat_requests_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            paper = Path(tmp)
            self.assertEqual(review_history(paper), [])
            for i, name in enumerate(["review1/round0", "review1/round2", "review1/round10",
                                      "review10/round0", "review2/round0"]):
                folder = paper / name
                folder.mkdir(parents=True)
                (folder.parent / "README.md").write_text("Review summary")
                report = f"Private reviewer text {i}".encode()
                (folder / "R1.md").write_bytes(report)
                (folder / "receipt.json").write_text(json.dumps({
                    "r1_received_at": f"2024-01-01T14:01:0{i}+09:00",
                    "r1_sha256": hashlib.sha256(report).hexdigest(),
                }))
            for unrelated in ("review0", "review01", "review-notes", "review", "review1.bak"):
                shutil.copytree(paper / "review2", paper / unrelated)
            history = review_history(paper)
            self.assertEqual([item["request"] for item in history], [10, 2, 1])
            self.assertEqual([item["summary"] for item in history],
                             [f"review{n}/README.md" for n in (10, 2, 1)])
            self.assertEqual([item["round"] for item in history[-1]["rounds"]], [10, 2, 0])
            self.assertEqual(history[0]["rounds"][0], {
                "round": 0, "receivedAt": "2024-01-01T14:01:03+09:00",
                "report": "review10/round0/R1.md",
            })
            self.assertNotIn("Private reviewer text", json.dumps(history))
            (folder / "R1.md").write_text("Replaced report")
            with self.assertRaisesRegex(ValueError, "Invalid R1 receipt"):
                review_history(paper)

    def test_review_manuscript_link_uses_the_verified_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            paper = Path(tmp)
            folder = paper / "review1" / "round0"
            folder.mkdir(parents=True)
            (folder / "R1.md").write_bytes(b"review")
            pdf = folder / "manuscript.pdf"
            pdf.write_bytes(b"reviewed copy")
            (folder / "receipt.json").write_text(json.dumps({
                "r1_received_at": "2024-01-01T14:10:35+09:00",
                "r1_sha256": hashlib.sha256(b"review").hexdigest(),
                "manuscript_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
            }))
            entry = review_history(paper)[0]["rounds"][0]
            self.assertEqual(entry["pdf"], "review1/round0/manuscript.pdf")
            pdf.write_bytes(b"later copy")
            with self.assertRaisesRegex(ValueError, "Invalid review PDF"):
                review_history(paper)

    def test_catalog_and_zip(self):
        for spec in self.library["papers"]:
            folder = self.root / "papers" / spec["id"]
            data = inputs(folder, spec)
            self.assertEqual(set(data), set(FILES))
            with zipfile.ZipFile(folder / "exports/source.zip") as project:
                self.assertIn("main.tex", project.namelist())
                self.assertFalse(any(Path(name).parts[0].startswith("review") for name in project.namelist()))

    def test_pin_checks_git_and_files_without_mutating_other_papers(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            slug = self.spec["id"]
            target = repo / "papers" / slug
            (target / "exports").mkdir(parents=True)
            for name in FILES:
                shutil.copyfile(self.folder / name, target / name)
            def git(*args):
                return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()
            git("init", "-q")
            git("add", "papers")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "-qm", "Provide an isolated manuscript fixture for publication checks\n\nScope-risk: narrow")
            self.library["papers"].append({"id": "unrelated-fixture"})
            pinned = candidate(repo, self.library, slug, "HEAD")
            self.assertEqual(pinned["papers"][0]["revision"], git("rev-parse", "HEAD"))
            self.assertEqual(pinned["papers"][0]["blobs"], self.spec["blobs"])
            self.assertEqual(pinned["papers"][1:], self.library["papers"][1:])
            (target / "main.tex").write_bytes(b"unpublished text")
            with self.assertRaisesRegex(ValueError, "main.tex differs"):
                candidate(repo, self.library, slug, "HEAD")
            mismatched = {**self.spec, "blobs": {**self.spec["blobs"], "main.tex":git_blob(b"unpublished text")}}
            with self.assertRaisesRegex(ValueError, "ZIP differs"):
                inputs(target, mismatched)

    def test_vector_export_has_a_text_layer(self):
        pdf = self.folder / FILES[2]
        pages = pdf_layout(pdf)
        self.assertEqual(len(pages), 1)
        self.assertEqual([w.text for w in pages[0].findall(".//{*}word")], ["Page", "one"])
        with tempfile.TemporaryDirectory() as tmp:
            svg = gzip.decompress(base64.b64decode(vector(pdf, 1, Path(tmp))))
            self.assertIn(b"<svg", svg)
            self.assertIn(b"viewBox=", svg)


if __name__ == "__main__":
    unittest.main()
