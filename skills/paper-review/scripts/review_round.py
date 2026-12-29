"""Folio 원고 심사 자료를 분리하고 네 보고서를 검증해 한 회차씩 보관합니다."""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import zipfile

from manuscript_inputs import source_path
from verify_round import ITEMS, LEVELS, parse_report, require


ROLES = ("R1", "R2", "R3", "R4")
KST = timezone(timedelta(hours=9), "KST")
GUIDE = "guidelines_for_reviewers.md"
PDF = "manuscript/preview.pdf"
PRIVATE = re.compile(r"(?:^|[./ _-])(drafts?|notes?|review\d+|secrets?|credentials?|private|"
                     r"passwords?|tokens?|api[_-]?keys?|초안|메모|비공개)(?:[./ _-]|$)", re.I)


def read(path):
    require(path.is_file() and not path.is_symlink() and not path.parent.is_symlink(),
            f"일반 파일이 필요합니다 {path}")
    return path.read_bytes()


def fingerprints(files):
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def check_commit(paper, commit, common):
    if commit is None:
        return
    require(re.fullmatch("[a-f0-9]{40}", commit), "--commit에는 전체 40자리 SHA를 쓰세요")

    def git(*args):
        proc = subprocess.run(["git", "--no-replace-objects", "cat-file", *args],
                              cwd=paper, capture_output=True)
        require(proc.returncode == 0, f"Git에서 확인할 수 없습니다 {args[-1]}")
        return proc.stdout

    require(git("-t", commit).strip() == b"commit", "원고 커밋이 필요합니다")
    for name, data in common.items():
        if name.startswith("manuscript/"):
            path = "exports/preview.pdf" if name == PDF else name.removeprefix("manuscript/")
            require(git("blob", f"{commit}:./{path}") == data, f"커밋과 심사본 불일치 {path}")


def manuscript(paper):
    inputs = {name: source_path(paper, name).read_bytes() for name in ("main.tex", "references.bib")}
    preview = read(paper / "exports/preview.pdf")
    require(preview.startswith(b"%PDF-"), "exports/preview.pdf를 확인하세요")
    archive = paper / "exports/source.zip"
    require(not archive.is_symlink(), f"심볼릭 링크를 사용할 수 없습니다 {archive}")
    if archive.exists():
        with zipfile.ZipFile(archive) as project:
            seen = set()
            for entry in project.infolist():
                name = entry.filename
                require(name not in seen and not stat.S_ISLNK(entry.external_attr >> 16)
                        and not PRIVATE.search(name), f"허용되지 않는 ZIP 항목 {name}")
                seen.add(name)
                path = source_path(paper, name)
                data = inputs[name] if name in inputs else path.read_bytes()
                require(len(data) == entry.file_size and project.read(entry) == data,
                        f"로컬 파일과 ZIP 불일치 {name}")
                inputs[name] = data
            require(inputs.keys() == seen, "ZIP에 main.tex와 references.bib를 포함하세요")
    return {PDF: preview, **{f"manuscript/{name}": data for name, data in inputs.items()}}


def handoff(request, number, role):
    if number == 0:
        return {}
    return {"previous_report.md": read(request / f"round{number - 1}/{role}.md"),
            "response.md": read(request / f"round{number}/response_{role}.md")}


def destination(request, number):
    require(re.fullmatch(r"review[1-9]\d*", request.name) and request.is_dir()
            and not request.is_symlink() and not request.parent.is_symlink(), f"심사 요청 폴더 오류 {request}")
    require(type(number) is int and number >= 0, "라운드는 0 이상의 정수입니다")
    folder = request / f"round{number}"
    index = request / "README.md"
    require(not folder.is_symlink() and not index.is_symlink(), "기록 경로의 심볼릭 링크를 제거하세요")
    if index.exists():
        require(not re.search(rf"^## Round {number}\s*$", read(index).decode(), re.M),
                f"이미 기록한 라운드입니다 {folder}")
    for name in ["receipt.json", "scores.md", "manuscript.pdf", "inputs.sha256",
                 *(f"{role}.md" for role in ROLES)]:
        path = folder / name
        require(not path.exists() and not path.is_symlink(), f"기존 기록을 보존합니다 {path}")
    return folder


def prepare(request, number, commit):
    request = request.absolute()
    destination(request, number)
    common = {GUIDE: read(request / GUIDE), **manuscript(request.parent)}
    require(common[GUIDE].strip(), "심사 기준이 비어 있습니다")
    check_commit(request.parent, commit, common)
    personal = {role: handoff(request, number, role) for role in ROLES}
    root = Path(tempfile.mkdtemp(prefix="folio-review-")).resolve()
    manifest = {"request": str(request), "round": number, "commit": commit,
                "common": fingerprints(common), "personal": {}}
    for role, extra in personal.items():
        (root / role).mkdir(mode=0o700)
        for name, data in (common | extra).items():
            path = root / role / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        manifest["personal"][role] = fingerprints(extra)
    (root / "assignment.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(root)


def verify(root):
    manifest = json.loads(read(root / "assignment.json"))
    request, number = Path(manifest["request"]), manifest["round"]
    folder = destination(request, number)
    reports, originals, times = {}, {}, {}
    for role in ROLES:
        packet = root / role
        require(not packet.is_symlink() and packet.is_dir(), f"심사 폴더 오류 {role}")
        files = {}
        for path in packet.rglob("*"):
            require(not path.is_symlink(), f"심볼릭 링크 금지 {path}")
            if not path.is_dir():
                files[path.relative_to(packet).as_posix()] = read(path)
        require("report.md" in files, f"{role} 보고서 누락")
        raw = files.pop("report.md")
        extra = handoff(request, number, role)
        require(fingerprints(extra) == manifest["personal"][role], f"{role} 재심 자료 변경")
        for name, data in extra.items():
            require(files.pop(name, None) == data, f"{role}의 {name} 불일치")
        require(fingerprints(files) == manifest["common"], f"{role} 심사 입력 변경")
        if role == "R1":
            check_commit(request.parent, manifest["commit"], files)
            pdf = files[PDF]
        require(raw not in originals.values() and raw != extra.get("previous_report.md"),
                f"{role} 보고서 중복")
        try:
            reports[role] = parse_report(raw.decode(), role, number)
        except ValueError as exc:
            raise ValueError(f"{role} {exc}") from exc
        originals[role] = raw
        times[role] = (packet / "report.md").stat().st_mtime_ns
    return folder, manifest, reports, originals, times, pdf


def score_table(number, reports, received):
    lines = [f"# Round {number} · 점검표", "", f"[R1 수신](R1.md) · {received}", "",
             "Met 2점, Partly met 1점, Not met 0점으로 평가하고 NA는 합계에서 제외합니다.", "",
             "| ID | Item | R1 | R2 | R3 | R4 |", "|:-|:-|-:|-:|-:|-:|"]
    for key, label in ITEMS.items():
        values = [r.grades[key] for r in reports.values()]
        lines.append(f"| {key} | {label} | " + " | ".join(v if v == "NA" else f"{v}/2" for v in values) + " |")
    for part, label in (("A", "Part A total"), ("B", "Part B total"), ("", "Total")):
        totals = [f"**{r.total(part)}**" for r in reports.values()]
        lines.append(f"| | **{label}** | " + " | ".join(totals) + " |")
    return "\n".join(lines) + "\n"


def collect(folder, manifest, reports, originals, times, pdf):
    received = datetime.fromtimestamp(times["R1"] // 1_000_000_000, KST)
    stamp = received.strftime("%Y-%m-%d %H:%M:%S %Z")
    receipt = {"r1_received_at": received.isoformat(), "r1_sha256": sha256(originals["R1"]).hexdigest(),
               "manuscript_sha256": sha256(pdf).hexdigest()}
    links = [f"[{role}]({folder.name}/{role}.md)" for role in ROLES]
    links += [f"[{title}]({folder.name}/{name})" for title, name in
              (("심사본 PDF", "manuscript.pdf"), ("입력", "inputs.sha256"),
               ("수신 기록", "receipt.json"), ("점검표", "scores.md"))]
    if manifest["commit"]:
        receipt["manuscript_commit"] = manifest["commit"]
        links.append(f"원고 커밋 `{manifest['commit']}`")
    if (folder / "response_letter.md").is_file():
        links.append(f"[저자 답변]({folder.name}/response_letter.md)")
    number = manifest["round"]
    lines = [f"\n## Round {number}\n", f"[R1 수신]({folder.name}/R1.md) · {stamp}", "",
             " · ".join(links), "", f"전체 취합 · {datetime.now(KST):%Y-%m-%d %H:%M:%S %Z}\n",
             "| Reviewer | Decision | Overall | Critical | Major | Minor | Checklist |",
             "|:-|:-|-:|-:|-:|-:|-:|"]
    for role, report in reports.items():
        counts = " | ".join(str(report.comments[level]) for level in LEVELS)
        lines.append(f"| {role} | {report.decision} | {report.score}/5 | {counts} | {report.total()} |")
    scores = [r.score for r in reports.values()]
    lines.append(f"| Total | | {sum(scores)}/20 | | | | |")
    met = min(scores) >= 4 and scores.count(5) >= 2
    lines.append(f"\nStopping criterion (every overall score >= 4, at least two 5s): {'MET' if met else 'not met'}\n")

    inputs = "".join(f"{digest}  {name}\n" for name, digest in sorted(manifest["common"].items()))
    outputs = {"manuscript.pdf": pdf, "inputs.sha256": inputs.encode(),
               "scores.md": score_table(number, reports, stamp).encode(),
               **{f"{role}.md": data for role, data in originals.items()},
               "receipt.json": (json.dumps(receipt, indent=2) + "\n").encode()}
    folder.mkdir(exist_ok=True)
    for name, data in outputs.items():
        with (folder / name).open("xb") as out:
            out.write(data)
        if Path(name).stem in times:
            ns = times[Path(name).stem]
            os.utime(folder / name, ns=(ns, ns))
    index = folder.parent / "README.md"
    with index.open("a", encoding="utf-8") as stream:
        if not stream.tell():
            stream.write(f"# 심사 요청 · {folder.parent.name}\n\n[심사 기준]({GUIDE})\n")
        stream.write("\n".join(lines))
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare", help="새 비공개 폴더에 심사 자료 준비")
    prep.add_argument("request", type=Path)
    prep.add_argument("number", type=int)
    prep.add_argument("--commit", help="소스와 PDF를 대조할 원고 커밋의 전체 SHA")
    for command in ("verify", "collect"):
        commands.add_parser(command).add_argument("packets", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            prepare(args.request, args.number, args.commit)
        else:
            folder, manifest, reports, originals, times, pdf = verify(args.packets)
            if args.command == "collect":
                collect(folder, manifest, reports, originals, times, pdf)
            else:
                for role, report in reports.items():
                    print(f"{role} {report.decision} {report.score}/5 · 점검표 {report.total()}")
    except (ValueError, OSError, KeyError, zipfile.BadZipFile, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
