"""Prepare Folio Space, install selected skills, or share a portable kit."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CODEX = Path(".agents/skills")
CLIENTS = {"codex": CODEX, "claude": Path(".claude/skills")}
MCP_FILES = {"codex": Path(".codex/config.toml"), "claude": Path(".mcp.json")}
MCP_ENV = {
    "literature": ["FOLIO_RESEARCH_HOME", "OPENALEX_API_KEY", "LIT_CONTACT_EMAIL", "S2_API_KEY",
                   "ELSEVIER_API_KEY", "LIT_PREPRINT_MIN_CITATIONS", "LIT_PREPRINT_MIN_CITATIONS_PER_YEAR"],
    "zotero": ["FOLIO_RESEARCH_HOME", "ZOTERO_LOCAL", "ZOTERO_USER_ID", "ZOTERO_GROUP_ID", "ZOTERO_API_KEY"],
}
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
    local_file(target, folder.parent)
    # Both client paths in a FOLIO checkout link directly to the bundled skills.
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


def probe_mcp(name, command):
    """Ask a bundled stdio server for its tools without calling any of them."""
    messages = [
        {"id": 1, "method": "initialize", "params": {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "folio-setup", "version": "1"}}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list", "params": {}},
    ]
    request = "".join(json.dumps({"jsonrpc": "2.0", **message}) + "\n" for message in messages)
    try:
        result = subprocess.run([command["command"], *command["args"]], input=request, encoding="utf-8",
                                capture_output=True, check=True, timeout=10)
        replies = {row["id"]: row["result"] for row in map(json.loads, result.stdout.splitlines())}
        tools = {tool["name"] for tool in replies[2]["tools"]}
        if replies[1]["serverInfo"]["name"] != name or not tools:
            raise ValueError
    except (subprocess.SubprocessError, KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"MCP {name} · 로컬 서버의 도구 목록을 확인할 수 없습니다.") from exc
    print(f"MCP {name} · 로컬 도구 {len(tools)}개 확인")


def codex_table(name, spec):
    # JSON strings and arrays of strings are valid TOML values. Never copy secret values.
    fields = {**spec, "env_vars": MCP_ENV[name]}
    return f"[mcp_servers.{name}]\n" + "".join(
        f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in fields.items())


def unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate keys in .mcp.json. Existing settings preserved.")
    return dict(pairs)


def merge_mcp(client, original, commands):
    """Keep other settings and all existing server definitions, including disabled ones."""
    if client == "codex":
        tables = {name: codex_table(name, cmd) for name, cmd in commands.items()}
        fresh = "\n".join(tables.values())
        if not original.strip() or original == fresh:
            return fresh
        try:
            import tomllib
        except ModuleNotFoundError:  # Python 3.10 can create a fresh TOML file without a parser.
            print("MCP 등록 보류 · 기존 TOML을 유지했습니다. 자동 병합에는 Python 3.11 이상이 필요합니다.")
            return original
        servers = tomllib.loads(original).get("mcp_servers", {})
    else:
        config = json.loads(original or "{}", object_pairs_hook=unique_keys)
        if not isinstance(config, dict):
            raise TypeError("Expected an object in .mcp.json. Existing settings preserved.")
        servers = config.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        raise TypeError("Invalid MCP server configuration. Existing settings preserved.")

    missing = []
    for name, command in commands.items():
        if name not in servers:
            missing.append(name)
        else:
            current = servers[name]
            if (not isinstance(current, dict) or current.get("enabled") is False
                    or any(current.get(k) != v for k, v in command.items())):
                print(f"MCP {name} · 기존 동명 설정 유지, 클라이언트에서 확인 필요")
    if not missing:
        return original
    if client == "codex":
        updated = original + "\n\n" + "\n".join(tables[name] for name in missing)
        tomllib.loads(updated)  # A pre-existing inline table may not be extended.
        return updated
    for name in missing:
        servers[name] = {"type": "stdio", **commands[name]}
    return json.dumps(config, ensure_ascii=False, indent=2) + "\n"


def register_mcp(client, path):
    scripts = (Path.cwd() / CLIENTS[client] / "research-integrations/scripts").resolve()
    # MCP stdio is UTF-8 even when a desktop client inherits a legacy console encoding.
    commands = {
        name: {"command": sys.executable, "args": ["-E", "-X", "utf8", "-B", str(scripts / f"{name}_mcp.py"), *args]}
        for name, args in (("literature", []), ("zotero", ["serve"]))
    }
    original = path.read_bytes() if path.exists() else None
    try:
        updated = merge_mcp(client, (original or b"").decode("utf-8"), commands).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"MCP 등록 보류 · {path}의 형식을 확인하세요. 기존 설정은 유지했습니다.") from exc
    # Only launch bundled commands. Never execute an existing project's server during setup.
    for name, command in commands.items():
        probe_mcp(name, command)
    if original is None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(updated)
    elif original != updated:
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            staged = Path(temp) / path.name
            staged.write_bytes(updated)
            staged.chmod(path.stat().st_mode & 0o777)
            if path.is_symlink() or path.read_bytes() != original:
                raise ValueError(f"Settings changed during setup. Review {path} before retrying.")
            staged.replace(path)
    print("MCP 프로젝트 설정", "유지" if original == updated else "저장", path)
    print("앱의 연결 상태와 계정 인증은 별도로 확인하세요. 프로젝트 신뢰와 서버 승인은 변경하지 않았습니다.")


def setup(client, with_mcp=False):
    """Prepare the current checkout without starting a paper or replacing a reader."""
    root = Path.cwd()
    papers = local_file(root, Path("papers"))
    catalog = local_file(root, Path("review/catalog.json"))
    library = local_file(root, Path("review/library.json"))
    page = local_file(root, Path("review/index.local.html"))
    if with_mcp:
        config = local_file(root, MCP_FILES[client])
        if root == Path.home().resolve() or (client == "codex" and
                config.parent == Path(os.environ.get("CODEX_HOME", "~/.codex")).expanduser().resolve()):
            raise ValueError("Choose a project directory, not the user configuration directory.")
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
    if with_mcp:
        register_mcp(client, config)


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
    workspace.add_argument("--with-mcp", action="store_true",
                           help="Register and check the bundled literature and Zotero servers for this project.")
    deploy = commands.add_parser("install", help="Install into one project without overwriting existing files.")
    deploy.add_argument("project", type=Path)
    deploy.add_argument("--client", choices=CLIENTS, default="codex")
    deploy.add_argument("--only", choices=CONTENTS, help="Install one skill without changing its siblings.")
    deploy.add_argument("--with-reader", action="store_true", help="Also copy the offline reader build files.")
    copy = commands.add_parser("share", help="Create a standalone skills folder at a new path.")
    copy.add_argument("folder", type=Path)
    args = parser.parse_args()
    if sys.version_info < (3, 10):  # noqa: UP036 - Explain the minimum version on older interpreters.
        parser.exit(1, "Use Python 3.10 or newer.\n")
    try:
        if args.action == "setup":
            setup(args.client, args.with_mcp)
        elif args.action == "install":
            install(args.project, args.client, args.with_reader, args.only)
        else:
            share(args.folder)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
