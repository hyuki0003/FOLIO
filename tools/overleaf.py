"""Preview one manuscript, then publish to a reviewed Overleaf Git revision."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {
    "sections": {".tex"},
    "figures": {".tex", ".pdf", ".png", ".jpg", ".jpeg", ".eps"},
    "tables": {".tex", ".csv", ".tsv", ".dat"},
    "styles": {".cls", ".sty", ".bst", ".bbx", ".cbx", ".def"},
}


def sources(paper):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", paper):
        raise ValueError("Use a lowercase, hyphen-separated paper ID.")
    base = ROOT / "papers" / paper
    if base.parent.is_symlink() or base.is_symlink() or not (base / "main.tex").is_file():
        raise ValueError("Expected a real papers/<id>/ directory containing main.tex.")
    items = [base / "main.tex", base / "references.bib"]
    for folder, extensions in ALLOWED.items():
        directory = base / folder
        if directory.is_symlink():
            raise ValueError(f"Refusing linked source directory {folder}.")
        items.extend(p for p in directory.rglob("*") if p.suffix.lower() in extensions)
    for path in sorted(items):
        rel = path.relative_to(base)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(base):
            raise ValueError(f"Refusing linked source {rel}.")
        if path.is_file():
            if path.stat().st_size > 50 * 1024 * 1024:
                raise ValueError(f"File exceeds 50 MiB: {rel}")
            yield rel.as_posix(), path


def connection(args):
    config = {}
    defaults = [Path(".research_integrations/config.local.json"), Path("config.local.json")]
    path = args.config or next((p for p in defaults if p.is_file()), None)
    if path:
        config = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(config, dict):
            raise ValueError("Expected a JSON configuration object.")
        if isinstance(config.get("env"), dict):
            config = {**config, **config["env"]}
    projects = config.get("OVERLEAF_PROJECTS", {})
    target = args.project or (projects.get(args.paper) if isinstance(projects, dict) else None)
    match = re.fullmatch(
        r"(?:https://(?:(?:www\.)?overleaf\.com/project/|(?:git@)?git\.overleaf\.com/))?"
        r"([0-9a-fA-F]{24})/?", str(target)
    )
    if not match:
        raise ValueError("Set --project to an Overleaf project URL or 24-digit hexadecimal ID.")
    token = os.environ.get("OVERLEAF_GIT_TOKEN") or config.get("OVERLEAF_GIT_TOKEN")
    if not isinstance(token, str) or not token.strip() or any(c.isspace() for c in token):
        raise ValueError("Set OVERLEAF_GIT_TOKEN in the environment or private configuration.")
    return match[1].lower(), token


def git_runner(work, token):
    # A fresh Git environment prevents inherited URLs, credential stores and hooks.
    helper = work / "askpass"
    helper.write_text('#!/bin/sh\nprintf "%s\\n" "$OVERLEAF_GIT_TOKEN"\n')
    helper.chmod(0o700)
    env = {
        "HOME": str(work), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_ALLOW_PROTOCOL": "https", "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": str(helper), "OVERLEAF_GIT_TOKEN": token,
    }

    def git(*args, data=None):
        cmd = ["git", "-c", "http.followRedirects=false", "-c", "user.name=Manuscript publisher",
               "-c", "user.email=publisher@localhost", *args]
        cwd = work if args[0] == "clone" else work / "target.git"
        result = subprocess.run(cmd, cwd=cwd, env=env, input=data, capture_output=True, timeout=180)
        if result.returncode:
            raise RuntimeError(f"git {args[0]} failed ({result.returncode}). Check access and preview again.")
        return result.stdout

    return git


def tree(git, ref):
    entries = {}
    for entry in git("ls-tree", "-rz", ref).split(b"\0"):
        if entry:
            header, name = entry.split(b"\t", 1)
            mode, _, digest = header.decode().split()
            entries[os.fsdecode(name)] = (mode, digest)
    return entries


def sync(git, remote, paper, files, expected):
    # A bare clone lets us insert exact source bytes without checking out remote paths.
    git("clone", "--quiet", "--bare", "--single-branch", "--no-tags", remote, "target.git")
    ref = git("symbolic-ref", "HEAD").decode().strip()
    head = git("rev-parse", "--verify", "HEAD").decode().strip()
    print(f"Paper {paper}  |  {ref}  |  HEAD {head}")
    if expected is not None and expected != head:
        raise ValueError("Overleaf HEAD differs from the reviewed revision. Preview again.")
    before = tree(git, head)
    changes = {}
    for name, path in files:
        digest = git("hash-object", "-w", "--stdin", data=path.read_bytes()).decode().strip()
        if before.get(name) == ("100644", digest):
            continue
        if name in before and before[name][0] != "100644":
            raise ValueError(f"Unexpected remote file mode for {name}.")
        print("Replace" if name in before else "Add", name)
        changes[name] = ("100644", digest)
    if not changes:
        print("All source files already match.")
        return
    if expected is None:
        print("Preview only. Review replacements before using --publish --expect-head.")
        return
    git("read-tree", head)
    for name, (mode, digest) in changes.items():
        git("update-index", "--add", "--cacheinfo", mode, digest, name)
    staged = git("write-tree").decode().strip()
    if tree(git, staged) != {**before, **changes}:
        raise RuntimeError("The staged source files differ from the planned update.")
    message = (
        f"Make the reviewed {paper} manuscript available in Overleaf\n\n"
        "Constraint: Keep unrelated Overleaf files intact.\n"
        "Scope-risk: narrow\n"
        "Tested: Verified the staged Git tree against the planned source file changes."
    )
    commit = git("commit-tree", staged, "-p", head, "-m", message).decode().strip()
    git("push", "--quiet", "origin", f"{commit}:{ref}")
    if git("ls-remote", "--exit-code", "origin", ref).split()[0].decode() != commit:
        raise RuntimeError("Remote HEAD verification failed. Inspect Overleaf before retrying.")
    print(f"Verified Overleaf revision {commit}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper", help="Directory ID under papers/")
    parser.add_argument("--config", type=Path, help="Private JSON file with token and optional project map")
    parser.add_argument("--project", help="Overleaf project URL or ID, overriding the paper's map entry")
    parser.add_argument("--publish", action="store_true", help="Send changes after preview")
    parser.add_argument("--expect-head", help="Exact full Overleaf commit SHA reviewed in preview")
    args = parser.parse_args()
    if args.publish != bool(args.expect_head):
        parser.error("--publish and --expect-head must be used together.")
    try:
        files = list(sources(args.paper))
        project, token = connection(args)
        print(f"https://www.overleaf.com/project/{project}")
        with tempfile.TemporaryDirectory(prefix="overleaf-") as work:
            git = git_runner(Path(work), token)
            sync(git, f"https://git@git.overleaf.com/{project}", args.paper, files, args.expect_head)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Stopped. {exc}\n")


if __name__ == "__main__":
    main()
