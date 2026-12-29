"""Exercise the research workflow with synthetic records, without network or model dependencies."""

import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SETUP = ROOT / "research-setup/scripts/project.py"
PLAN = ROOT / "research-planning/scripts/plan.py"
EXECUTE = ROOT / "research-execution/scripts/run.py"
ANALYZE = ROOT / "research-analysis/scripts/analyze.py"
CONFIG = hashlib.sha256(b"{}").hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def table(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class ResearchWorkflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Folio research ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.paper = self.root / "papers/demo"
        self.studies = self.paper / "evidence/studies.csv"
        self.plan = self.paper / "evidence/plans/HYP-001"
        self.draft = self.plan / "plan.json"
        self.report = self.plan / "reports/analysis-1"
        self.split = self.root / "split.csv"
        self.split.write_bytes(b"group,split\nprivate1,train\nprivate1,train\nprivate2,test\n")
        self.conditions = {"dataset": "toy-v1", "split_sha256": hashlib.sha256(self.split.read_bytes()).hexdigest(),
                           "protocol": "held out", "checkpoint_rule": "fixed"}
        self.config = self.root / "config.json"
        self.config.write_bytes(b"{}")
        self.cli(SETUP, "init", "demo")

    def cli(self, *args, success=True):
        result = subprocess.run([sys.executable, "-B", *map(str, args)], cwd=self.root,
                                check=False, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return (result.stdout if success else result.stderr).strip()

    def prepare(self, kind="experiment", seeds=(1, 2), lock=True, **fields):
        self.cli(PLAN, "init", self.paper, "--id", "HYP-001", "--kind", kind)
        obj = load(self.draft)
        obj.update(question="Toy question", gap="Unknown", analysis_plan="Paired comparison")
        if kind == "survey":
            obj.update(scope="test", search_strategy="provided", eligibility="test rows")
        else:
            obj.update(self.conditions, methods={"base": "baseline", "new": "proposed"},
                       primary_metric="score", split_unit="object", seeds=list(seeds),
                       metrics={"score": {"unit": "fraction", "direction": "higher"}})
            if kind == "experiment":
                obj.update(hypothesis="higher", prediction="increases", falsifier="no increase",
                           meaningful_effect="0.1", budget="one trial per seed")
            else:
                obj.update(selection="All existing test runs")
        obj.update(fields)
        write_json(self.draft, obj)
        if lock:
            self.cli(PLAN, "lock", self.plan)
        return obj

    def start(self, run, method, seed, value, success=True):
        command = ("import os,pathlib,json; "
                   "assert os.environ['FOLIO_METHOD']==" + repr(method) + "; "
                   "assert os.environ['FOLIO_SEED']==" + repr(str(seed)) + "; "
                   "assert pathlib.Path(os.environ['FOLIO_CONFIG']).read_bytes()==b'{}'; "
                   "pathlib.Path(os.environ['FOLIO_METRICS']).write_text(" + repr(json.dumps({"score": value})) + ")")
        return self.cli(EXECUTE, "start", self.plan, "--id", run, "--method", method, "--seed", seed,
                        "--code", "test-v1", "--config", self.config, "--", sys.executable, "-B", "-c",
                        command, success=success)

    def metadata(self, method, seed):
        return {**self.conditions, "code_version": "toy-v1", "config_sha256": CONFIG, "seed": seed, "method": method}

    def run_row(self, method, seed, value, **changes):
        row = {**self.metadata(method, seed), "run_id": f"{method}-{seed}", "state": "completed",
               "metric": "score", "unit": "fraction", "value": value, "test_size": 10}
        return {**row, **changes}

    def external(self, rows):
        path = self.root / "external.csv"
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_portable_install_and_discovery(self):
        shared = self.root / "transfer/skills"
        self.cli(ROOT / "portable.py", "share", shared)
        project = self.root / "새 연구"
        project.mkdir()
        self.assertIn("8 skills", self.cli(shared / "portable.py", "install", project))
        installed = project / ".agents/skills"
        present = self.cli(installed / "research-setup/scripts/project.py", "check")
        for name in ("research-planning", "research-execution", "research-analysis"):
            self.assertIn("OK " + name, present)
            self.cli(shared / "portable.py", "install", project, "--client", "claude", "--only", name)
        self.assertEqual({s.name for s in (project / ".claude/skills").iterdir()},
                         {"research-planning", "research-execution", "research-analysis"})
        self.cli(project / ".claude/skills/research-analysis/scripts/analyze.py", "--help")
        self.assertFalse((shared / "papers").exists())

    def test_group_overlap_and_fingerprint(self):
        raw = self.cli(PLAN, "audit-split", self.split)
        self.assertNotIn("private", raw)
        self.assertEqual(json.loads(raw), {"rows": 3, "groups": 2, "partitions": 2,
                                           "split_sha256": self.conditions["split_sha256"]})
        for text in ("private1,test", ",test", "missing"):
            with self.subTest(row=text):
                self.split.write_text(f"group,split\nprivate1,train\n{text}\n")
                self.assertNotIn("private", self.cli(PLAN, "audit-split", self.split, success=False))

    def test_lock_and_identity(self):
        self.cli(PLAN, "init", self.paper, "--id", "../HYP-001", success=False)
        obj = self.prepare(lock=False)
        self.assertIn("draft", self.cli(PLAN, "check", self.plan))
        for field, value in [("falsifier", "  "), ("seeds", [1, True]), ("seeds", [1, 1]),
                             ("split_sha256", "placeholder"), ("metrics", {}), ("methods", {"base": "baseline"})]:
            with self.subTest(field=field):
                write_json(self.draft, {**obj, field: value})
                self.cli(PLAN, "lock", self.plan, success=False)
                self.assertFalse((self.plan / "locked.json").exists())
        write_json(self.draft, obj)
        self.cli(PLAN, "lock", self.plan)
        self.assertIn("locked", self.cli(PLAN, "check", self.plan))
        lock = self.plan / "locked.json"
        snapshot = lock.read_bytes()
        self.cli(PLAN, "lock", self.plan, success=False)
        self.cli(PLAN, "init", self.paper, "--id", "HYP-001", success=False)
        write_json(self.draft, {**obj, "budget": "changed"})
        self.cli(PLAN, "check", self.plan, success=False)
        self.assertEqual(snapshot, lock.read_bytes())
        write_json(lock, {**load(lock), "sha256": "0" * 64})
        self.cli(EXECUTE, "status", self.plan, success=False)
        self.cli(ANALYZE, self.plan, success=False)

    def test_local_runs_pairing_and_literature(self):
        self.prepare(study_ids=["prior", "absent"])
        with self.studies.open("a", encoding="utf-8") as stream:
            stream.write("prior,Toy,v1,id-a,Table 2,test,a vs b,score,0.999,fraction,Trend,Other split\n")
            stream.write("unused,Toy,v2,id-b,Table 3,test,b vs c,score,0.4,fraction,Trend,Other split\n")
        for method, values in (("base", [0.5, 0.7]), ("new", [0.7, 0.8])):
            for seed, value in enumerate(values, 1):
                self.start(f"{method}-{seed}", method, seed, value)
        self.assertIn("already used", self.start("new-1", "new", 1, 0.99, success=False))
        self.assertIn("new-1 completed 0", self.cli(EXECUTE, "status", self.plan))
        record = load(self.plan / ".runs/new-1/record.json")
        self.assertEqual(record["config_sha256"], CONFIG)
        self.assertEqual(record["source"], "local")
        self.assertEqual((self.plan / ".gitignore").read_text().strip(), "/.runs/")
        self.cli(ANALYZE, self.plan)
        self.assertIn("verified", self.cli(ANALYZE, self.plan, "--verify"))
        lit = table(self.report / "literature.csv")
        self.assertEqual([s["study_id"] for s in lit], ["prior", "absent"])
        self.assertEqual(lit[1]["flag"], "missing_study")
        self.assertEqual(lit[0]["value"], "0.999")
        new = next(r for r in table(self.report / "summary.csv") if r["method"] == "new")
        self.assertEqual(new["comparison"], "paired")
        self.assertAlmostEqual(float(new["mean"]), 0.75)
        self.assertAlmostEqual(float(new["delta_mean"]), 0.15)
        self.assertAlmostEqual(float(new["delta_sd"]), 0.05 * (2 ** 0.5))
        self.assertEqual(len(table(self.report / "paired.csv")), 2)
        self.assertNotIn(str(self.root), (self.report / "manifest.json").read_text())
        self.cli(ANALYZE, self.plan, success=False)
        write_json(self.plan / ".runs/new-1/metrics.json", {"score": 1})
        self.cli(ANALYZE, self.plan, "--verify", success=False)
        self.cli(ANALYZE, self.plan, "--name", "next")
        next_report = self.report.parent / "next"
        self.assertIn("invalid_snapshot", {r["flag"] for r in table(next_report / "runs.csv")})
        self.assertTrue(all(r["delta"] == "" for r in table(next_report / "paired.csv")))

    def test_failure_retry_fixed_seed_and_duplicate(self):
        self.prepare(seeds=["fixed"])
        self.cli(EXECUTE, "start", self.plan, "--id", "first", "--method", "base", "--seed", "fixed",
                 "--code", "test-v1", "--config", self.config, "--", sys.executable, "-c", "raise SystemExit(7)",
                 success=False)
        self.assertIn("first failed 7", self.cli(EXECUTE, "status", self.plan))
        self.start("retry", "base", "fixed", 0)
        self.start("second", "new", "fixed", 1)
        self.cli(ANALYZE, self.plan)
        self.assertEqual(table(self.report / "runs.csv")[0]["flag"], "failed")
        self.assertEqual(float(table(self.report / "paired.csv")[0]["delta"]), 1)
        self.assertTrue(all(r["sd"] == "" for r in table(self.report / "summary.csv")))
        self.start("third", "new", "fixed", 0.9)
        self.cli(ANALYZE, self.plan, "--name", "again")
        pair = table(self.report.parent / "again/paired.csv")[0]
        self.assertEqual((pair["flag"], pair["delta"]), ("duplicate_completed", ""))

    def test_retrospective_import_and_no_launch(self):
        self.prepare("retrospective", seeds=[1])
        self.assertIn("import only", self.start("no", "new", 1, 1, success=False))
        meta = self.root / "meta.json"
        source = self.root / "source"
        source.mkdir()
        write_json(source / "status.json", {"state": "completed", "exit_code": 0, "cmd": "private-command"})
        write_json(source / "metrics.json", {"score": 0.6, "extra": "private-command"})
        write_json(meta, self.metadata("base", 1))
        self.cli(EXECUTE, "import", self.plan, "--id", "A", "--method", "base", "--seed", 1,
                 "--source", source, "--metadata", meta)
        reader = self.root / "reader.json"
        data = {"verdict": "PASS", "records": [{"seed": 1, "test_size": 10, "score": 0.8}],
                "summary": {"score": {"mean": 0.99}}}
        write_json(reader, data)
        args = (EXECUTE, "import", self.plan, "--id", "B", "--method", "new", "--seed", 1,
                "--source", reader, "--metadata", meta, "--job-id", "trial-1")
        self.cli(*args, success=False)
        write_json(meta, self.metadata("new", 1))
        for bad in ({"verdict": "FAIL"}, {"records": data["records"] * 2}, {"records": []}):
            write_json(reader, {**data, **bad})
            self.cli(*args, success=False)
        write_json(reader, data)
        self.cli(*args)
        run = self.plan / ".runs/B"
        self.assertEqual(load(run / "metrics.json"), {"score": 0.8})
        self.assertEqual(load(run / "record.json")["test_size"], 10)
        self.assertIsNone(load(run / "status.json")["exit_code"])
        self.assertEqual(load(run / "status.json")["exit_code_source"], "reader_verdict")
        self.cli(ANALYZE, self.plan)
        self.assertEqual(table(self.report / "paired.csv")[0]["flag"], "mismatch_test_size")
        self.assertEqual({r["source"] for r in table(self.report / "runs.csv")}, {"seed-json", "run-dir"})
        self.assertTrue(all(b"private-command" not in p.read_bytes() for p in self.plan.rglob("*") if p.is_file()))

    def test_run_directory_imports_are_paired_by_method(self):
        self.prepare("retrospective", seeds=[1])
        source = self.root / "source"
        source.mkdir()
        meta = self.root / "meta.json"
        write_json(source / "status.json", {"state": "completed", "exit_code": 0})
        for method, score in (("base", 0.5), ("new", 0.75)):
            write_json(source / "metrics.json", {"score": score})
            write_json(meta, self.metadata(method, 1))
            self.cli(EXECUTE, "import", self.plan, "--id", method, "--method", method, "--seed", 1,
                     "--source", source, "--metadata", meta)
            self.assertEqual(load(self.plan / ".runs" / method / "record.json")["source"], "run-dir")
        self.cli(ANALYZE, self.plan)
        self.cli(ANALYZE, self.plan, "--verify")
        self.assertEqual({r["run_id"]: r["source"] for r in table(self.report / "runs.csv")},
                         {"base": "run-dir", "new": "run-dir"})
        self.assertEqual(float(table(self.report / "paired.csv")[0]["delta"]), 0.25)

    def test_csv_coverage_and_exclusions(self):
        self.prepare("retrospective")
        records = [self.run_row("base", 1, 0.2), self.run_row("base", 2, 0.4), self.run_row("new", 1, 0.6)]
        path = self.external(records)
        self.cli(ANALYZE, self.plan, "--runs", path)
        self.assertEqual([r["flag"] for r in table(self.report / "paired.csv")], ["incomplete_set", "missing_run"])
        target = self.run_row("new", 2, 0.8)
        for field, value, flag in [("unit", "percent", "mismatch_unit"), ("dataset", "v2", "mismatch_dataset"),
                                   ("protocol", "other", "mismatch_protocol"), ("value", "NaN", "invalid_value"),
                                   ("split_sha256", "1" * 64, "mismatch_split_sha256"),
                                   ("checkpoint_rule", "best", "mismatch_checkpoint_rule"),
                                   ("state", "running", "running"), ("state", "failed", "failed")]:
            with self.subTest(flag=flag):
                self.external(records + [{**target, field: value}])
                self.cli(ANALYZE, self.plan, "--runs", path, "--name", flag)
                folder = self.report.parent / flag
                self.assertIn(flag, [r["flag"] for r in table(folder / "runs.csv")])
                self.assertTrue(all(not r["delta"] for r in table(folder / "paired.csv")))
        self.external(records + [target, target])
        self.cli(ANALYZE, self.plan, "--runs", path, "--name", "bad", success=False)
        self.external(records + [target])
        self.cli(ANALYZE, self.plan, "--runs", path, "--name", "complete")
        self.cli(ANALYZE, self.plan, "--runs", path, "--name", "complete", "--verify")
        row = table(self.report.parent / "complete/paired.csv")[0]
        self.assertAlmostEqual(float(row["delta"]), 0.4)

    def test_survey_only_and_existing_bibliography(self):
        self.prepare("survey")
        self.studies.write_text("bibtex_key,study,interpretation_limit,source_location,record_url,target_evaluation\n"
                                "study1,Toy,Other split,Table A,id-a,Only the target was measured\n")
        self.cli(ANALYZE, self.plan, "--runs", self.studies, success=False)
        self.cli(EXECUTE, "status", self.plan, success=False)
        self.cli(ANALYZE, self.plan)
        self.assertEqual({p.name for p in self.report.iterdir()}, {"report.md", "literature.csv", "manifest.json"})
        row = table(self.report / "literature.csv")[0]
        self.assertEqual((row["study_id"], row["limitations"], row["identifier"]), ("study1", "Other split", "id-a"))
        self.assertEqual(row["source_line"], "2")
        (self.report / "report.md").write_text("edited")
        self.cli(ANALYZE, self.plan, "--verify", success=False)

    @unittest.skipUnless(os.name == "posix", "POSIX links")
    def test_protected_paths(self):
        self.prepare()
        (self.plan / ".runs").symlink_to(self.root, target_is_directory=True)
        self.start("outside", "base", 1, 0.5, success=False)
        self.assertFalse((self.root / "outside").exists())
        self.cli(ANALYZE, self.plan, "--name", "../unsafe", success=False)
        (self.plan / "reports").symlink_to(self.root, target_is_directory=True)
        self.cli(ANALYZE, self.plan, success=False)
        self.assertFalse((self.root / "analysis-1").exists())

    def test_share_only_contains_tools_and_documentation(self):
        share = self.root / "share" / "skills"
        self.cli(ROOT / "portable.py", "share", share)
        files = [p.relative_to(share) for p in share.rglob("*") if p.is_file()]
        self.assertEqual(len([p for p in files if p.name == "SKILL.md"]), 8)
        self.assertEqual([p.as_posix() for p in files if p.suffix == ".json"],
                         ["research-integrations/scripts/lit_venues.json"])
        self.assertFalse(any("papers" in p.parts or p.suffix in {".tex", ".bib", ".csv", ".pdf", ".zip"}
                             for p in files))
