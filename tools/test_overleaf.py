"""Offline checks. Run from the repository root with python3 -B tools/test_overleaf.py."""

from argparse import Namespace
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import overleaf


class PublishTest(unittest.TestCase):
    def test_only_known_project_hosts(self):
        project = "abcdef01" * 3
        args = Namespace(paper="draft", config=None, project="https://www.overleaf.com/project/" + project)
        with patch.dict("os.environ", {"OVERLEAF_GIT_TOKEN": "offline-placeholder"}):
            with patch.object(Path, "is_file", return_value=False):
                self.assertEqual(overleaf.connection(args)[0], project)
                args.project = "https://example.org/project/" + project
                with self.assertRaises(ValueError):
                    overleaf.connection(args)
        with self.assertRaises(ValueError):
            list(overleaf.sources("../draft"))

    def test_publish(self):
        # Forbid every network protocol even if the publication URL changes.
        run = subprocess.run

        def offline(*args, **kwargs):
            kwargs["env"]["GIT_ALLOW_PROTOCOL"] = "file"
            return run(*args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper = root / "papers/draft"
            (paper / "sections").mkdir(parents=True)
            (paper / "main.tex").write_text("edited")
            (paper / "sections/results.tex").write_text("results")
            (paper / "preview.pdf").write_bytes(b"excluded")
            (paper / "README.md").write_text("private notes")
            with patch.object(overleaf, "ROOT", root):
                files = list(overleaf.sources("draft"))
            self.assertEqual([x for x, _ in files], ["main.tex", "sections/results.tex"])
            origin = root / "origin.git"
            origin.mkdir()
            seed = root / "seed"
            seed.mkdir()
            env = {"HOME": tmp, "PATH": "/usr/bin:/bin", "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_ALLOW_PROTOCOL": "file"}

            def git(folder, *args):
                return run(["git", "-c", "user.name=Test", "-c", "user.email=test@localhost", *args],
                           cwd=folder, env=env, capture_output=True, check=True).stdout.decode().strip()

            git(origin, "init", "--bare", "-b", "master")
            git(seed, "init", "-b", "master")
            (seed / "main.tex").write_text("original")
            (seed / "unrelated.tex").write_text("preserve")
            git(seed, "add", ".")
            git(seed, "commit", "-m", "Create an offline test fixture")
            git(seed, "push", str(origin), "master")
            initial = git(origin, "rev-parse", "HEAD")

            def publish(expected):
                with tempfile.TemporaryDirectory(dir=tmp) as work, patch.object(subprocess, "run", offline):
                    isolated = overleaf.git_runner(Path(work), "")
                    overleaf.sync(isolated, str(origin), "draft", files, expected)

            publish(None)
            self.assertEqual(git(origin, "rev-parse", "HEAD"), initial)
            publish(initial)
            current = git(origin, "rev-parse", "HEAD")
            self.assertEqual(git(origin, "rev-parse", "HEAD^"), initial)
            self.assertEqual(git(origin, "show", "HEAD:unrelated.tex"), "preserve")
            self.assertEqual(git(origin, "show", "HEAD:main.tex"), "edited")
            self.assertEqual(git(origin, "show", "HEAD:sections/results.tex"), "results")
            publish(current)
            with self.assertRaisesRegex(ValueError, "differs"):
                publish(initial)
            self.assertEqual(git(origin, "rev-parse", "HEAD"), current)


if __name__ == "__main__":
    unittest.main()
