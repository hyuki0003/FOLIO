"""Exercise the installed review CLI from a temporary workspace with spaces in its paths."""
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPT = Path(__file__).resolve().parent / "paper-review/scripts/review_round.py"
ROLES = ("R1", "R2", "R3", "R4")


def report(role, number=0):
    decision, score = ("Accept", 5) if role in ROLES[:2] else ("Minor revision", 4)
    rows = [f"# {role} · Round {number}", "초록과 표의 수치를 대조했다.", f"Decision: {decision}"]
    if number:
        rows.append(f"| {role}-{number - 1}-1 | resolved | 표 1에서 확인 |")
    rows += [f"| {role}-{number}-1 | Minor | 표 2 | 단위 누락 | 표 제목 | 단위 추가 |",
             "| A0 | 구성 | Partly met | 1 | 서론 |", "| A1 | 근거 | Not met | 0 | 표 1 |"]
    rows += [f"| A{i} | 항목 | Met | 2 | 표 1 |" for i in range(2, 14)]
    rows += [f"| B{i} | 규정 | NA | NA | 투고처 미정 |" for i in range(1, 13)]
    return "\n".join([*rows, "Score total: 25/28", f"Overall score: {score}/5", ""])


class PanelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Folio test ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "REVIEW_"))}
        self.env.update(TMPDIR=tmp.name, TZ="UTC", REVIEW_COMMIT="f" * 40)
        self.paper = self.root / "새 논문"
        self.request = self.paper / "review1"
        self.request.mkdir(parents=True)
        self.guide = self.request / "guidelines_for_reviewers.md"
        self.guide.write_text("투고처 미정")
        self.pdf = self.paper / "exports/preview.pdf"
        self.pdf.parent.mkdir()
        self.pdf.write_bytes(b"%PDF-1.7\nfirst")
        (self.paper / "main.tex").write_text("manuscript")
        (self.paper / "references.bib").write_text("@article{ref}")
        (self.paper / "README.md").write_text("paper index")
        (self.paper / "notes.tex").write_text("internal notes")

    def cli(self, *args, ok=True):
        p = subprocess.run([sys.executable, "-B", SCRIPT, *map(str, args)], cwd=self.root, env=self.env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode == 0, ok, p.stderr or p.stdout)
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout.strip() if ok else p.stderr

    def prepare(self, number=0, *args):
        root = Path(self.cli("prepare", self.request, number, *args))
        self.assertEqual(root.parent, self.root.resolve())
        self.assertEqual(root.stat().st_mode & 0o077, 0)
        for role in ROLES:
            (root / role / "report.md").write_text(report(role, number))
        return root

    def archive(self, name, content):
        with zipfile.ZipFile(self.pdf.with_name("source.zip"), "w") as z:
            for base in ("main.tex", "references.bib"):
                z.write(self.paper / base, base)
            z.writestr(name, content)

    def test_frozen_inputs_receipt_and_scores(self):
        figure = self.paper / "figures/one image.png"
        figure.parent.mkdir()
        figure.write_bytes(b"image")
        self.archive("figures/one image.png", figure.read_bytes())
        root = self.prepare()
        for role in ROLES:
            files = {p.relative_to(root / role).as_posix() for p in (root / role).rglob("*") if p.is_file()}
            self.assertEqual(files, {"report.md", self.guide.name, "manuscript/main.tex",
                                     "manuscript/references.bib", "manuscript/figures/one image.png",
                                     "manuscript/preview.pdf"})
        source = root / "R1/report.md"
        stamp = int(datetime.fromisoformat("2024-12-28T15:01:02+00:00").timestamp())
        os.utime(source, (stamp, stamp))
        pdf = self.pdf.read_bytes()
        self.pdf.write_bytes(b"%PDF-1.7\nlater")
        self.cli("verify", root)
        folder = self.request / "round0"
        self.assertFalse(folder.exists())
        self.cli("collect", root)
        self.assertEqual((folder / "R1.md").read_bytes(), source.read_bytes())
        self.assertEqual((folder / "R1.md").stat().st_mtime_ns, source.stat().st_mtime_ns)
        self.assertEqual((folder / "manuscript.pdf").read_bytes(), pdf)
        self.assertEqual(json.loads((folder / "receipt.json").read_text()), {
            "r1_received_at": "2024-12-29T00:01:02+09:00", "r1_sha256": sha256(source.read_bytes()).hexdigest(),
            "manuscript_sha256": sha256(pdf).hexdigest()})
        self.assertIn(sha256(pdf).hexdigest() + "  manuscript/preview.pdf", (folder / "inputs.sha256").read_text())
        scores = (folder / "scores.md").read_text()
        index = (self.request / "README.md").read_text()
        for text in (scores, index):
            self.assertIn("2024-12-29 00:01:02 KST", text)
        self.assertIn("| | **Total** | **25/28** |", scores)
        self.assertIn("| R3 | Minor revision | 4/5 | 0 | 0 | 1 | 25/28 |", index)
        self.assertIn("| Total | | 18/20 |", index)
        self.assertIn("at least two 5s): MET", index)
        self.cli("collect", root, ok=False)
        self.assertEqual((self.request / "README.md").read_text(), index)
        self.assertEqual((self.paper / "README.md").read_text(), "paper index")

    def test_re_evaluation_handoff(self):
        self.cli("collect", self.prepare())
        folder = self.request / "round1"
        folder.mkdir()
        for role in ROLES:
            (folder / f"response_{role}.md").write_text(f"answer {role}")
        (folder / "response_letter.md").write_text("all answers")
        root = self.prepare(1)
        for role in ROLES:
            self.assertEqual((root / role / "previous_report.md").read_text(), report(role))
            self.assertEqual((root / role / "response.md").read_text(), f"answer {role}")
            self.assertFalse((root / role / "response_letter.md").exists())
        (root / "R4/response.md").write_text("answer R1")
        self.cli("collect", root, ok=False)
        self.assertFalse((folder / "R1.md").exists())
        (root / "R4/response.md").write_text("answer R4")
        self.cli("collect", root)
        index = (self.request / "README.md").read_text()
        self.assertIn("round1/response_letter.md", index)
        self.assertEqual(index.count("## Round "), 2)

    def test_invalid_or_changed_input_leaves_no_records(self):
        root = self.prepare()
        path = root / "R4/report.md"
        path.unlink()
        self.cli("collect", root, ok=False)
        for before, after in (("B12", "B11"), ("R4-0-1", "R2-0-1"), ("25/28", "26/28"),
                              ("4/5", "5/5"), ("Partly met | 1", "Partly met | 0")):
            with self.subTest(before=before):
                path.write_text(report("R4").replace(before, after))
                self.cli("collect", root, ok=False)
        path.write_text(report("R4"))
        self.cli("verify", root)
        for role in ROLES:
            (root / role / "manuscript/main.tex").write_text("changed in all four packets")
        self.cli("collect", root, ok=False)
        self.assertFalse((self.request / "round0").exists())
        self.assertFalse((self.request / "README.md").exists())

    def test_disallowed_archives(self):
        (self.paper / "sections").mkdir()
        (self.paper / "sections/draft.tex").write_bytes(b"private")
        (self.paper / "sections/linked.tex").symlink_to(self.paper / "notes.tex")
        for name in ("../main.tex", "review1/round0/R1.md", "sections/draft.tex", "sections/linked.tex"):
            with self.subTest(name=name):
                self.archive(name, b"private")
                self.cli("prepare", self.request, 0, ok=False)
        (self.paper / "sections/intro.tex").write_bytes(b"current")
        self.archive("sections/intro.tex", b"out of date")
        self.cli("prepare", self.request, 0, ok=False)

    @unittest.skipUnless(shutil.which("git"), "optional Git unavailable")
    def test_only_matching_commit_is_recorded(self):
        def git(*args):
            return subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                                   *args], cwd=self.root, env=self.env, text=True, check=True,
                                  capture_output=True).stdout.strip()

        git("init", "--quiet")
        git("add", "--force", "--", self.paper.name)
        commit = git("commit-tree", git("write-tree"), "-m", "Test fixture")
        self.cli("prepare", self.request, 0, "--commit", "HEAD", ok=False)
        root = self.prepare(0, "--commit", commit)
        self.pdf.write_bytes(b"%PDF-1.7\nuncommitted")
        self.cli("prepare", self.request, 0, "--commit", commit, ok=False)
        self.cli("collect", root)
        receipt = json.loads((self.request / "round0/receipt.json").read_text())
        self.assertEqual(receipt["manuscript_commit"], commit)


if __name__ == "__main__":
    unittest.main()
