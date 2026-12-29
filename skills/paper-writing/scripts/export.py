"""Build a paper from explicitly selected LaTeX inputs and export its PDF and Overleaf ZIP."""

import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

from manuscript_inputs import source_path


def compile_pdf(build: Path) -> Path:
    def run(*command):
        result = subprocess.run(command, cwd=build, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", timeout=180)
        if result.returncode:
            raise ValueError(f"{command[0]} failed\n{result.stdout[-1800:]}")

    latex = ("pdflatex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode", "main.tex")
    run(*latex)
    aux = (build / "main.aux").read_text(errors="replace")
    if r"\bibdata{" in aux and r"\citation{" in aux:
        run("bibtex", "main")
    run(*latex)
    run(*latex)
    log = (build / "main.log").read_text(errors="replace")
    if "There were undefined" in log or "There were multiply-defined" in log:
        raise ValueError("Check unresolved or duplicate citations and references before exporting.")
    for line in log.splitlines():
        if "Overfull " in line or "Warning:" in line:
            print(line)
    return build / "main.pdf"


def export(paper, extra, pdf, replace):
    sources = ["main.tex", "references.bib", *extra]
    if len(set(sources)) != len(sources):
        raise ValueError("Specify each extra input once.")
    out = paper / "exports"
    targets = [out / name for name in ("preview.pdf", "source.zip")]
    if out.is_symlink() or any(p.is_symlink() or (p.exists() and not p.is_file()) for p in targets):
        raise ValueError("Expected a regular exports directory and files.")
    if not replace and any(p.exists() for p in targets):
        raise ValueError("Existing export. Check the intended version before using --replace.")
    inputs = {name: source_path(paper, name).read_bytes() for name in sources}
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        work = Path(temp)
        build = work / "source"
        build.mkdir()
        with zipfile.ZipFile(work / "source.zip", "w") as archive:
            for name, data in inputs.items():
                archive.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
                archive.extract(name, build)
        compiled = pdf if pdf is not None else compile_pdf(build)
        with compiled.open("rb") as stream:
            if stream.read(5) != b"%PDF-":
                raise ValueError("Expected a PDF.")
        shutil.copyfile(compiled, work / "preview.pdf")
        for target in targets:
            (work / target.name).replace(target)
            print(target)
    print("ZIP", *inputs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper", type=Path)
    parser.add_argument("--include", action="append", default=[], metavar="RELATIVE_FILE",
                        help="Repeat for every additional compiler input, relative to the paper.")
    parser.add_argument("--pdf", type=Path, help="Use a separately verified PDF instead of running pdfLaTeX.")
    parser.add_argument("--replace", action="store_true", help="Update existing preview.pdf and source.zip.")
    opts = parser.parse_args()
    try:
        export(opts.paper, opts.include, opts.pdf, opts.replace)
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"{error}\n")
