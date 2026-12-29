"""Prepare Folio Space, install selected skills, or share a portable kit."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CODEX = Path(".agents/skills")
CLIENTS = {"codex": CODEX, "claude": Path(".claude/skills")}
CONTENTS = {
    "research-setup": ["scripts/project.py", "references/workflow.md"],
    "research-integrations": [
        "scripts/lit_core.py", "scripts/lit_read.py", "scripts/lit_search.py", "scripts/lit_venues.json",
        "scripts/lit_venues.py", "scripts/lit_zotero.py", "scripts/literature_mcp.py", "scripts/zotero_mcp.py",
    ],
    "research-planning": ["scripts/plan.py", "references/protocol.md"],
    "paper-reproduction": [],
    "research-execution": ["scripts/run.py"],
    "research-analysis": ["scripts/analyze.py", "scripts/sources.py", "references/evidence.md"],
    "paper-writing": [
        "references/writing.md", "scripts/lint_tex.py", "scripts/export.py", "scripts/manuscript_inputs.py",
    ],
    "paper-review": [
        "references/panel.md", "references/reviewer.md", "references/checklist_items.txt",
        "scripts/review_round.py", "scripts/verify_round.py", "scripts/manuscript_inputs.py",
    ],
}
READER = ("review/.gitignore", "review/pin.py", "review/build.py", "review/assemble.mjs", "review/index.html",
          "review/inline.js", "review/handoff.js", "review/app.js", "review/style.css")


def inputs(folder, reader, only=None):
    """Map project paths to bundled files. Never walk research data, settings, or caches."""
    files = {}
    for skill, resources in CONTENTS.items():
        if only and skill != only:
            continue
        for name in ["SKILL.md", "agents/openai.yaml", *resources]:
            files[folder / skill / name] = Path(skill) / name
    if reader:
        files.update({Path(name): Path(name) for name in READER})
    return files


def local_file(root, rel):
    path = root / rel
    if any((root / part).is_symlink() for part in [rel, *rel.parents]):
        raise ValueError(f"Linked path is not eligible: {path}")
    return path


def install(target, client, reader, only=None):
    if not target.is_dir():
        raise ValueError(f"Choose an existing project folder: {target}")
    target = target.resolve()
    folder = CLIENTS[client]
    # In a full Folio checkout Codex already reads this very directory.
    already_linked = (target / folder).is_symlink() and (target / folder).resolve() == ROOT
    planned = {}
    conflicts = set()
    for dest, src in inputs(folder, reader, only).items():
        data = local_file(ROOT, src).read_bytes()
        if already_linked and dest.is_relative_to(folder):
            continue
        path = local_file(target, dest)
        if path.exists():
            if not path.is_file() or path.read_bytes() != data:
                conflicts.add(dest)
        elif any(p.exists() and not p.is_dir() for p in path.parents):
            conflicts.add(dest)
        elif dest.is_relative_to(folder) and (target / folder / dest.parts[2]).exists():
            # A partial or different skill may have the same name. Leave it intact.
            conflicts.add(dest)
        else:
            planned[path] = data
    if conflicts:
        raise ValueError("No files installed. Review conflicts first:\n" + "\n".join(map(str, sorted(conflicts))))
    for path, data in planned.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    selection = only or f"{len(CONTENTS)} skills"
    print(f"{len(planned)} files added. {selection} ready in {target / folder}")
    if reader:
        print("Offline reader files ready.")


def setup(client):
    """Prepare the current checkout without starting a paper or replacing a reader."""
    root = Path.cwd()
    papers = local_file(root, Path("papers"))
    catalog = local_file(root, Path("review/catalog.json"))
    library = local_file(root, Path("review/library.json"))
    page = local_file(root, Path("review/index.local.html"))
    if papers.exists() and not papers.is_dir():
        raise ValueError(f"Expected a folder: {papers}")
    for path in (catalog, library, page):
        if path.exists() and not path.is_file():
            raise ValueError(f"Expected a file: {path}")
    if not page.exists() and not shutil.which("node"):
        raise ValueError("Folio Space needs Node.js. Install Node.js 24 and run setup again.")

    install(root, client, reader=True)
    papers.mkdir(exist_ok=True)
    if not page.exists():
        # Build from the registered catalog only. Keep any previous library intact.
        with tempfile.TemporaryDirectory(dir=page.parent) as tmp:
            data = Path(tmp) / "library.json"
            html = Path(tmp) / "index.local.html"
            subprocess.run([sys.executable, "-B", "review/build.py", "--out", data], check=True)
            subprocess.run(["node", "review/assemble.mjs", "--html", html], check=True,
                           env={**os.environ, "FOLIO_LIBRARY": str(data)}, stdout=subprocess.DEVNULL)
            if not catalog.exists():
                with catalog.open("x", encoding="utf-8") as f:
                    f.write('{"repository":"","papers":[]}\n')
            if not library.exists():
                with library.open("xb") as f:
                    f.write(data.read_bytes())
            with page.open("xb") as f:
                f.write(html.read_bytes())
    check = CLIENTS[client] / "research-setup/scripts/project.py"
    subprocess.run([sys.executable, "-B", check, "check"], check=True)
    print("Workspace", root)
    print("Papers", papers)
    print("Folio Space", page.as_uri())


def share(target):
    """Copy only the documented files, never a working directory or a user's settings."""
    files = [*inputs(Path(), reader=True), Path("README.md"), Path("portable.py")]
    payload = {name: local_file(ROOT, name).read_bytes() for name in files}
    target.mkdir(parents=True, exist_ok=False)
    for name, data in payload.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    print(f"{len(payload)} files ready in {target}. Open {target / 'README.md'} to start.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    workspace = commands.add_parser("setup", help="Prepare papers/ and local Folio Space here without starting a paper.")
    workspace.add_argument("--client", choices=CLIENTS, default="codex")
    deploy = commands.add_parser("install", help="Install into one project without overwriting existing files.")
    deploy.add_argument("project", type=Path)
    deploy.add_argument("--client", choices=CLIENTS, default="codex")
    deploy.add_argument("--only", choices=CONTENTS, help="Install one skill without changing its siblings.")
    deploy.add_argument("--with-reader", action="store_true", help="Also copy the offline reader build files.")
    copy = commands.add_parser("share", help="Create a standalone skills folder at a new path.")
    copy.add_argument("folder", type=Path)
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.exit(1, "Use Python 3.10 or newer.\n")
    try:
        if args.action == "setup":
            setup(args.client)
        elif args.action == "install":
            install(args.project, args.client, args.with_reader, args.only)
        else:
            share(args.folder)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
