"""Exercise the files a collaborator actually receives, using a fresh home and project."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from portable import CLIENTS, CODEX, CONTENTS, READER, ROOT

try:
    import tomllib
except ModuleNotFoundError:
    tomllib = None


class PortableKit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Folio kit ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.home), "PYTHONUTF8": "1"}
        self.project = self.root / "새 연구"
        self.project.mkdir()
        self.kit = self.root / "전달용" / "skills"
        self.cli(ROOT / "portable.py", "share", self.kit)
        self.installer = self.kit / "portable.py"

    def cli(self, *args, success=True, stdin=None):
        result = subprocess.run([sys.executable, "-B", *args], cwd=self.project, env=self.env, input=stdin,
                                check=False, capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout if success else result.stderr

    def test_shared_folder_only_contains_portable_files(self):
        def snapshot(folder):
            return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

        expected = snapshot(self.kit)
        self.assertEqual({*CONTENTS, "README.md", "portable.py", "review"}, {p.parts[0] for p in expected})
        self.assertEqual(set(READER), {p.as_posix() for p in expected if p.parts[0] == "review"})
        for path, data in expected.items():
            self.assertEqual(data, (ROOT / path).read_bytes())
            self.assertFalse((self.kit / path).is_symlink())
        self.assertFalse(list(ROOT.rglob("*.zip")))
        for name in ["papers/local/main.tex", "review/catalog.json", "review/library.json", ".env",
                     "research-integrations/config.local.json", "local.key"]:
            file = self.kit / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("private test value", encoding="utf-8")
        another = self.root / "another copy"
        self.cli(self.installer, "share", another)
        self.assertEqual(expected, snapshot(another))
        self.cli(self.installer, "share", self.project, success=False)
        self.assertEqual({}, snapshot(self.project))

    @unittest.skipUnless((ROOT.parent / "review/README.md").is_file(), "full Folio checkout only")
    def test_offline_reader_matches_folio_sources(self):
        for name in READER:
            self.assertEqual((ROOT.parent / name).read_bytes(), (self.kit / name).read_bytes(), name)

    @unittest.skipUnless(os.name == "posix" and (ROOT.parent / "review/README.md").is_file(), "full checkout")
    def test_folio_checkout_links_both_clients_before_setup(self):
        for client, path in CLIENTS.items():
            with self.subTest(client=client):
                link = ROOT.parent / path
                self.assertEqual(os.readlink(link), "../skills")
                for name in CONTENTS:
                    self.assertTrue((link / name / "SKILL.md").samefile(ROOT / name / "SKILL.md"))

    @unittest.skipUnless(os.name == "posix" and shutil.which("node"), "links and Node.js")
    def test_clients_share_skills_mcp_commands_and_workspace(self):
        self.project = self.kit.parent
        for path in CLIENTS.values():
            link = self.project / path
            link.parent.mkdir()
            link.symlink_to("../skills", target_is_directory=True)
        for client in ("claude", "codex"):
            result = self.cli(self.installer, "setup", "--client", client, "--with-mcp")
            for name in CONTENTS:
                self.assertIn("OK " + name, result)
        self.assertEqual(list((self.project / "papers").iterdir()), [])
        reader = self.project / "review/index.local.html"
        original = reader.read_bytes()
        config = json.loads((self.project / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        for name in ("literature", "zotero"):
            script = self.kit / "research-integrations/scripts" / f"{name}_mcp.py"
            self.assertEqual(config[name]["args"][4], str(script.resolve()))
        if tomllib is not None:
            servers = tomllib.loads((self.project / ".codex/config.toml").read_text(encoding="utf-8"))["mcp_servers"]
            for name in ("literature", "zotero"):
                for field in ("command", "args"):
                    self.assertEqual(servers[name][field], config[name][field])
        self.cli(CODEX / "research-setup/scripts/project.py", "init", "demo")
        draft = self.project / "papers/demo/main.tex"
        draft.write_text("unfinished draft")
        (self.kit / "paper-review/SKILL.md").write_text("shared edit")
        for client, path in CLIENTS.items():
            output = self.cli(self.installer, "setup", "--client", client, "--with-mcp")
            self.assertIn("0 files added", output)
            self.assertEqual((self.project / path / "paper-review/SKILL.md").read_text(), "shared edit")
            self.assertEqual(draft.read_text(), "unfinished draft")
            self.assertEqual(reader.read_bytes(), original)

    def test_both_project_locations_and_repeat_installation(self):
        for client, prefix in [("codex", CODEX), ("claude", Path(".claude/skills"))]:
            self.cli(self.installer, "install", self.project, "--client", client)
            self.assertEqual(set(CONTENTS), {p.name for p in (self.project / prefix).iterdir()})
            for name in CONTENTS:
                for source in (self.kit / name).rglob("*"):
                    if source.is_file():
                        dest = self.project / prefix / source.relative_to(self.kit)
                        self.assertEqual(source.read_bytes(), dest.read_bytes())
            self.assertIn("0 files added", self.cli(self.installer, "install", self.project, "--client", client))
        self.assertFalse((self.project / "review").exists())
        self.cli(self.installer, "install", self.project, "--with-reader")
        self.assertTrue((self.project / "review/build.py").is_file())
        self.assertFalse((self.project / "review/catalog.json").exists())
        self.assertFalse((self.project / "papers").exists())
        self.assertFalse((self.project / ".codex/config.toml").exists())
        self.assertFalse((self.project / ".mcp.json").exists())
        self.assertFalse((self.project / ".claude/settings.json").exists())

    def test_conflict_prevents_partial_install(self):
        for client, path in CLIENTS.items():
            with self.subTest(client=client):
                existing = self.project / path / "paper-writing/SKILL.md"
                existing.parent.mkdir(parents=True)
                existing.write_text("my existing workflow", encoding="utf-8")
                self.cli(self.installer, "install", self.project, "--client", client, "--with-reader", success=False)
                self.assertEqual("my existing workflow", existing.read_text(encoding="utf-8"))
                self.assertFalse((self.project / path / "research-setup").exists())
                self.assertFalse((self.project / "review").exists())

    @unittest.skipUnless(shutil.which("node"), "Folio Space needs Node.js")
    def test_setup_prepares_space_before_any_paper(self):
        for client, prefix in [("codex", CODEX), ("claude", Path(".claude/skills"))]:
            with self.subTest(client=client):
                self.project = self.root / client
                self.project.mkdir()
                result = self.cli(self.installer, "setup", "--client", client)
                self.assertEqual({prefix.parts[0], "papers", "review"},
                                 {p.name for p in self.project.iterdir()})
                self.assertEqual([], list((self.project / "papers").iterdir()))
                for name in CONTENTS:
                    self.assertIn("OK " + name, result)
                    self.assertTrue((self.project / prefix / name / "SKILL.md").is_file())
                review = self.project / "review"
                self.assertEqual(json.loads((review / "catalog.json").read_text()), {"repository": "", "papers": []})
                self.assertEqual(json.loads((review / "library.json").read_text()), [])
                page = review / "index.local.html"
                self.assertIn(page.as_uri(), result)
                self.assertIn("Folio Space", page.read_text(encoding="utf-8"))
                self.assertNotIn("<!--papers-->", page.read_text(encoding="utf-8"))

    @unittest.skipUnless(shutil.which("node"), "Folio Space needs Node.js")
    def test_setup_mcp_registers_only_the_selected_client_once(self):
        self.env.update(S2_API_KEY="fixture-secret", ZOTERO_API_KEY="fixture-secret")
        for client, prefix in [("codex", CODEX), ("claude", Path(".claude/skills"))]:
            with self.subTest(client=client):
                self.project = self.root / f"{client} 연구"
                self.project.mkdir()
                args = (self.installer, "setup", "--client", client, "--with-mcp")
                output = self.cli(*args)
                codex, claude = self.project / ".codex/config.toml", self.project / ".mcp.json"
                config, other = (codex, claude) if client == "codex" else (claude, codex)
                self.assertFalse(other.exists())
                data = config.read_text(encoding="utf-8")
                self.assertNotIn("fixture-secret", output + data)
                scripts = self.project.resolve() / prefix / "research-integrations/scripts"
                expected = {}
                for name, extra, count in [("literature", [], 5), ("zotero", ["serve"], 6)]:
                    self.assertRegex(output, rf"MCP {name}\b.*{count}개")
                    script = scripts / f"{name}_mcp.py"
                    self.assertTrue(script.is_file())
                    expected[name] = {"command": sys.executable, "args": ["-E", "-X", "utf8", "-B", str(script), *extra]}
                if client == "claude":
                    servers = json.loads(data)["mcpServers"]
                    for name in expected:
                        self.assertEqual(servers[name].pop("type"), "stdio")
                    self.assertEqual(expected, servers)
                elif tomllib is not None:
                    servers = tomllib.loads(data)["mcp_servers"]
                    self.assertIn("S2_API_KEY", servers["literature"].pop("env_vars"))
                    self.assertIn("ZOTERO_API_KEY", servers["zotero"].pop("env_vars"))
                    self.assertEqual(expected, servers)
                else:
                    for name in expected:
                        self.assertIn(f"[mcp_servers.{name}]", data)
                before = config.read_bytes(), config.stat().st_mtime_ns
                self.cli(*args)
                self.assertEqual(before, (config.read_bytes(), config.stat().st_mtime_ns))
                self.assertEqual([], list((self.project / "papers").iterdir()))
                self.assertEqual([], list(self.home.iterdir()))

    @unittest.skipUnless(shutil.which("node"), "Folio Space needs Node.js")
    def test_setup_mcp_preserves_claude_settings_and_existing_server(self):
        config = self.project / ".mcp.json"
        existing = {"custom": True, "mcpServers": {"other": {"command": "keep"},
                                                  "literature": {"command": "mine", "args": ["local"]}}}
        config.write_text(json.dumps(existing), encoding="utf-8")
        output = self.cli(self.installer, "setup", "--client", "claude", "--with-mcp")
        self.assertIn("기존 동명 설정 유지", output)
        updated = json.loads(config.read_text(encoding="utf-8"))
        self.assertEqual("serve", updated["mcpServers"].pop("zotero")["args"][-1])
        self.assertEqual(existing, updated)

    @unittest.skipUnless(shutil.which("node"), "Folio Space needs Node.js")
    def test_setup_mcp_preserves_codex_comments_and_existing_server(self):
        config = self.project / ".codex/config.toml"
        config.parent.mkdir()
        existing = '# my settings\nmodel = "custom"\n\n[mcp_servers.zotero]\ncommand = "mine"\n'
        config.write_text(existing, encoding="utf-8")
        self.cli(self.installer, "setup", "--client", "codex", "--with-mcp")
        updated = config.read_text(encoding="utf-8")
        if tomllib is not None:
            self.assertIn(existing, updated)
            settings = tomllib.loads(updated)
            self.assertEqual(sys.executable, settings["mcp_servers"].pop("literature")["command"])
            self.assertEqual(tomllib.loads(existing), settings)
        else:
            self.assertEqual(existing, updated)

    @unittest.skipUnless(os.name == "posix", "symlink behavior")
    def test_setup_mcp_rejects_linked_config_files(self):
        for client, filename, contents in [("codex", ".codex/config.toml", "# private\n"),
                                           ("claude", ".mcp.json", "{}\n")]:
            with self.subTest(client=client):
                target = self.home / client
                target.write_text(contents, encoding="utf-8")
                link = self.project / filename
                link.parent.mkdir(exist_ok=True)
                link.symlink_to(target)
                self.assertIn("Linked path", self.cli(self.installer, "setup", "--client", client,
                                                      "--with-mcp", success=False))
                self.assertTrue(link.is_symlink())
                self.assertEqual(contents, target.read_text(encoding="utf-8"))

    @unittest.skipUnless(shutil.which("node"), "Folio Space needs Node.js")
    def test_registered_mcp_uses_utf8_on_legacy_consoles(self):
        self.cli(self.installer, "setup", "--client", "claude", "--with-mcp")
        servers = json.loads((self.project / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        query = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}) + "\n"
        for encoding in ("cp949", "cp1252"):
            self.env["PYTHONIOENCODING"] = encoding
            for name, count in [("literature", 5), ("zotero", 6)]:
                with self.subTest(encoding=encoding, server=name):
                    reply = json.loads(self.cli(*servers[name]["args"], stdin=query))
                    self.assertEqual(count, len(reply["result"]["tools"]))

    @unittest.skipUnless(shutil.which("node"), "Folio Space needs Node.js")
    def test_setup_mcp_keeps_ambiguous_settings_private(self):
        config = self.project / ".mcp.json"
        for contents in ['["secret-value"]', '{"private": "secret-value",', '{"mcpServers": [], "private": "secret-value"}',
                         '{"mcpServers": {"a": "secret-value"}, "mcpServers": {}}']:
            with self.subTest(contents=contents):
                config.write_text(contents, encoding="utf-8")
                error = self.cli(self.installer, "setup", "--client", "claude", "--with-mcp", success=False)
                self.assertNotIn("secret-value", error)
                self.assertEqual(contents, config.read_text(encoding="utf-8"))
                self.assertIn("기존 설정은 유지", error)

    @unittest.skipUnless(shutil.which("node"), "Folio Space needs Node.js")
    def test_setup_preserves_existing_manuscripts_and_space(self):
        self.cli(self.installer, "setup")
        self.cli(CODEX / "research-setup/scripts/project.py", "init", "existing-paper")
        (self.project / "papers/existing-paper/main.tex").write_text("local changes")
        review = self.project / "review"
        (review / "catalog.json").write_text('{"repository":"owner/papers","papers":[]}')
        (review / "index.local.html").write_text("personal review page")
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.project.rglob("*") if p.is_file()}
        self.assertIn("0 files added", self.cli(self.installer, "setup"))
        self.assertEqual(before, {p: (p.read_bytes(), p.stat().st_mtime_ns)
                                  for p in self.project.rglob("*") if p.is_file()})

    @unittest.skipUnless(os.name == "posix", "symlink behavior")
    def test_setup_leaves_linked_paper_or_reader_paths_alone(self):
        for name in ("papers", "review/index.local.html"):
            link = self.project / name
            link.parent.mkdir(exist_ok=True)
            link.symlink_to(self.home)
            self.assertIn("Linked path", self.cli(self.installer, "setup", success=False))
            self.assertEqual([], list(self.home.iterdir()))
            self.assertFalse((self.project / CODEX).exists())
            link.unlink()

    @unittest.skipUnless(os.name == "posix", "symlink behavior")
    def test_linked_target_is_left_alone(self):
        (self.project / ".agents").symlink_to(self.home, target_is_directory=True)
        self.cli(self.installer, "install", self.project, success=False)
        self.assertFalse((self.home / "skills").exists())

    def test_paper_and_export_are_non_destructive(self):
        self.cli(self.installer, "install", self.project)
        starter = CODEX / "research-setup/scripts/project.py"
        writer = CODEX / "paper-writing/scripts"
        self.cli(starter, "check")
        self.cli(starter, "init", "../outside", success=False)
        self.cli(starter, "init", "my-study")
        paper = self.project / "papers/my-study"
        (paper / "README.md").write_text("private research notes", encoding="utf-8")
        self.cli(starter, "init", "my-study", success=False)
        self.assertEqual((paper / "README.md").read_text(), "private research notes")
        self.assertTrue((paper / "evidence/studies.csv").is_file())
        self.cli(writer / "lint_tex.py", paper / "main.tex")
        pdf = self.root / "example.pdf"
        pdf.write_bytes(b"%PDF-1.7\nfixture")
        args = [writer / "export.py", paper, "--pdf", pdf]
        self.cli(*args, "--include", "README.md", success=False)
        self.cli(*args)
        with zipfile.ZipFile(paper / "exports/source.zip") as exported:
            self.assertEqual(set(exported.namelist()), {"main.tex", "references.bib"})
            self.assertEqual(exported.read("main.tex"), (paper / "main.tex").read_bytes())
        pdf.write_bytes(b"%PDF-1.7\nupdated")
        self.cli(*args, success=False)
        self.assertEqual((paper / "exports/preview.pdf").read_bytes(), b"%PDF-1.7\nfixture")
        self.cli(*args, "--replace")
        self.assertEqual((paper / "exports/preview.pdf").read_bytes(), pdf.read_bytes())

    def test_literature_tools_can_start_without_a_linked_account(self):
        scripts = self.kit / "research-integrations/scripts"
        self.assertIn("ICML", self.cli(scripts / "lit_search.py", "venues", "list", "ml"))
        request = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}) + "\n"
        for name, args, tool in [("literature_mcp.py", [], "lit_search"), ("zotero_mcp.py", ["serve"], "zotero_bibtex")]:
            reply = json.loads(self.cli(scripts / name, *args, stdin=request))
            self.assertIn(tool, {t["name"] for t in reply["result"]["tools"]})
        self.assertFalse((self.kit / "papers").exists())
        self.assertFalse((scripts.parent / "cache").exists())

    @unittest.skipUnless(shutil.which("pdflatex") and shutil.which("pdftotext"), "TeX and Poppler optional")
    def test_fresh_latex_export_can_be_read_locally(self):
        skills = self.kit
        self.cli(skills / "research-setup/scripts/project.py", "init", "test-tex")
        paper = self.project / "papers/test-tex"
        self.env.update({k: v for k, v in os.environ.items() if k.startswith(("TEX", "BIB", "BST", "LD_LIBRARY_PATH"))})
        self.cli(skills / "paper-writing/scripts/export.py", paper)
        data = self.cli(skills / "research-integrations/scripts/lit_search.py", "read",
                        f"file:{paper / 'exports/preview.pdf'}")
        self.assertIn("Working draft", data)


if __name__ == "__main__":
    unittest.main()
