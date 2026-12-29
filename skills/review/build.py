"""Build a portable, version-pinned reader from trusted manuscript exports.

Uses Python's standard library and Poppler. Optionally consume a matching
SyncTeX build. The build never runs TeX, downloads papers or reads credentials.
"""
import argparse
import base64
import collections
import concurrent.futures
from datetime import datetime, timedelta
import functools
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parent
FILES = ("main.tex", "references.bib", "exports/preview.pdf", "exports/source.zip")


def b64(value):
    return base64.b64encode(value).decode("ascii")


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True).stdout


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def inputs(folder, spec):
    data = {name: (folder / name).read_bytes() for name in FILES}
    for name, value in data.items():
        if git_blob(value) != spec["blobs"][name]:
            raise ValueError(f"{name} differs from the manuscript revision in the catalog")
    with zipfile.ZipFile(io.BytesIO(data[FILES[3]])) as project:
        for entry in project.namelist():
            path = (folder / entry).resolve()
            if not path.is_relative_to(folder.resolve()) or path.is_dir():
                raise ValueError(f"Unexpected ZIP entry {entry}")
            if project.read(entry) != path.read_bytes():
                raise ValueError(f"ZIP differs from working tree at {entry}")
        for name in FILES[:2]:
            if project.read(name) != data[name]:
                raise ValueError(f"Missing manuscript input {name}")
    return data


def pdf_layout(path):
    raw = run("pdftotext", "-enc", "UTF-8", "-bbox-layout", str(path), "-").decode()
    # A few math font glyphs map to XML control characters. Preserve the
    # printed shapes in the vector layer and flag unknown text in a quotation.
    raw = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "�", raw)
    root = ET.fromstring(raw)
    return root.findall(".//{*}page")


def vector(pdf, number, temp):
    dest = temp / f"page-{number}.svg"
    run("pdftocairo", "-svg", "-f", str(number), "-l", str(number), str(pdf), str(dest))
    markup = dest.read_bytes()
    # The browser uses these as isolated images, never as live HTML.
    return b64(gzip.compress(markup, compresslevel=6, mtime=0))


def tokens(string):
    return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", string).lower())


def source_phrases(tex):
    by_phrase = collections.defaultdict(set)
    for n, raw in enumerate(tex.splitlines(), 1):
        words = tokens(re.sub(r"\\(?:cite\w*|ref|label)\{[^}]*\}|\\[a-zA-Z]+", " ", raw))
        for length in (1, 2, 3):
            for i in range(len(words) - length + 1):
                by_phrase[tuple(words[i:i+length])].add(n)
    return by_phrase


def locate(text, index, sync_line):
    """Prefer distinctive exact phrases, especially in tabularx and figures."""
    words = tokens(text)
    scores = collections.Counter()
    for n in (3, 2, 1):
        for i in range(len(words) - n + 1):
            key = tuple(words[i:i+n])
            matches = index.get(key, ())
            if len(matches) == 1 and (n > 1 or len(key[0]) > 5):
                scores[next(iter(matches))] += n * n
    if scores:
        best, score = scores.most_common(1)[0]
        if score >= 4 or (len(words) <= 3 and (not sync_line or abs(sync_line - best) < 22)):
            return best
    return sync_line


def source_point(folder, number, row):
    if not folder:
        return None
    x = (float(row.get("xMin")) + float(row.get("xMax"))) / 2
    y = (float(row.get("yMin")) + float(row.get("yMax"))) / 2
    result = run("synctex", "edit", "-o", f"{number}:{x:.2f}:{y:.2f}:main.pdf",
                 cwd=folder).decode(errors="replace")
    match = re.search(r"^Input:.*[/\\]main\.tex\nLine:(\d+)", result, re.M)
    return int(match[1]) if match else None


def bibliography(bib, sync):
    starts = {m[1]: bib.count("\n", 0, m.start()) + 1
              for m in re.finditer(r"^@\w+\s*\{\s*([^,]+),", bib, re.M)}
    if not sync:
        return {}
    aux = (sync / "main.aux").read_text()
    return {int(m[2]): starts.get(m[1])
            for m in re.finditer(r"\\bibcite\{([^}]+)\}\{\{(\d+)\}", aux)}


def review_history(folder):
    """Expose dates and links only, grouped by numbered review request."""
    requests = [(int(m[1]), p) for p in folder.glob("review*")
                if p.is_dir() and (m := re.fullmatch(r"review([1-9][0-9]*)", p.name))]
    history = []
    for request, directory in sorted(requests, reverse=True):
        rounds = []
        for record in directory.glob("round*/receipt.json"):
            match = re.fullmatch(r"round(0|[1-9][0-9]*)", record.parent.name)
            if not match:
                continue
            receipt = json.loads(record.read_text(encoding="utf-8"))
            report = record.with_name("R1.md")
            when = datetime.fromisoformat(receipt["r1_received_at"])
            if (when.utcoffset() != timedelta(hours=9) or
                    hashlib.sha256(report.read_bytes()).hexdigest() != receipt["r1_sha256"]):
                raise ValueError(f"Invalid R1 receipt at {record}")
            entry = {"round": int(match[1]), "receivedAt": when.isoformat(timespec="seconds"),
                     "report": report.relative_to(folder).as_posix()}
            if "manuscript_sha256" in receipt:
                pdf = record.with_name("manuscript.pdf")
                if not pdf.is_file() or hashlib.sha256(pdf.read_bytes()).hexdigest() != receipt["manuscript_sha256"]:
                    raise ValueError(f"Invalid review PDF at {pdf}")
                entry["pdf"] = pdf.relative_to(folder).as_posix()
            rounds.append(entry)
        if rounds:
            rounds.sort(key=lambda r: r["round"], reverse=True)
            group = {"request": request, "rounds": rounds}
            if (directory / "README.md").is_file():
                group["summary"] = f"{directory.name}/README.md"
            history.append(group)
    return history


def compile_paper(spec, repository, sync):
    slug = spec["id"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("Invalid paper ID")
    if not re.fullmatch(r"[a-f0-9]{40}", spec["revision"]):
        raise ValueError("Expected a full manuscript commit ID")
    folder = ROOT.parent / "papers" / slug
    data = inputs(folder, spec)
    pdf = folder / FILES[2]
    nodes = pdf_layout(pdf)
    if sync:
        for filename in FILES[:2]:
            if (sync / filename).read_bytes() != data[filename]:
                raise ValueError(f"Stale SyncTeX input {filename}")
        other = sync / "main.pdf"
        if not (sync / "main.synctex.gz").is_file() or (
            run("pdftotext", "-layout", pdf, "-") != run("pdftotext", "-layout", other, "-")
        ):
            raise ValueError("SyncTeX needs the same typeset document")
    sources = {key: data[key].decode() for key in FILES[:2]}
    tex = sources["main.tex"]
    index = source_phrases(tex)
    refs = bibliography(sources["references.bib"], sync)
    pages = []
    active_ref = None
    in_refs = False
    with tempfile.TemporaryDirectory() as tmp, concurrent.futures.ThreadPoolExecutor(4) as pool:
        for number, node in enumerate(nodes, 1):
            width, height = (float(node.get(s)) for s in ("width", "height"))
            rows = node.findall(".//{*}line")
            lines = [" ".join(w.text or "" for w in row.findall("{*}word")) for row in rows]
            if any(s.strip() in ("References", "Bibliography") for s in lines):
                in_refs = True
            nearest = ([None] * len(rows) if in_refs else
                       list(pool.map(functools.partial(source_point, sync, number), rows)))
            words = []
            for row_id, (row, text, point) in enumerate(zip(rows, lines, nearest)):
                if in_refs:
                    match = re.match(r"^\s*\[(\d+)\]", text)
                    if match:
                        active_ref = refs.get(int(match[1]))
                    line = active_ref
                else:
                    line = locate(text, index, point)
                    if line and line > len(tex.splitlines()):
                        line = None
                if float(row.get("yMin")) < height * .066 or float(row.get("yMax")) > height * .94:
                    line = None
                for word in row.findall("{*}word"):
                    if not word.text:
                        continue
                    bounds = [round(float(word.get(k)), 2) for k in ("xMin", "yMin", "xMax", "yMax")]
                    words.append([*bounds, unicodedata.normalize("NFKC", word.text), row_id, line])
            title = (spec["outline"][number-1] if number <= len(spec["outline"]) else
                     "참고문헌" if in_refs else f"{number}쪽")
            pages.append(dict(width=width, height=height, words=words, title=title,
                              source=FILES[1 if in_refs else 0], svg=vector(pdf, number, Path(tmp))))
    return {**spec, "pages": pages, "repository": repository, "sources": sources,
            "reviewHistory": review_history(folder),
            "pdf": b64(data[FILES[2]]), "zip": b64(data[FILES[3]])}


def read_catalog(path):
    if not path.exists():
        return {"repository": "", "papers": []}
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict) or not isinstance(cfg.get("papers"), list):
        raise ValueError("Expected a catalog with a papers array")
    repo = cfg.get("repository", "")
    if (cfg["papers"] or repo != "") and (
        not isinstance(repo, str) or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo)
    ):
        raise ValueError("Invalid GitHub repository")
    return {"repository": repo, "papers": cfg["papers"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Output library.json path")
    parser.add_argument("--sync", action="append", default=[], metavar="PAPER=BUILD_DIR")
    args = parser.parse_args()
    cfg = read_catalog(ROOT / "catalog.json")
    sync = dict(pair.split("=", 1) for pair in args.sync)
    repo = cfg["repository"]
    library = []
    for spec in cfg["papers"]:
        path = sync.pop(spec["id"], None)
        paper = compile_paper(spec, repo, Path(path).resolve() if path else None)
        print(paper["id"], len(paper["pages"]), "pages",
              sum(len(p["words"]) for p in paper["pages"]), "words")
        library.append(paper)
    if sync or len({p["id"] for p in library}) != len(library):
        raise ValueError("Duplicate catalog entry or unknown SyncTeX target")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(library, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
