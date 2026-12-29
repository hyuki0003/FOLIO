"""Run a local command or import saved evidence under a locked Folio plan."""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}")
SHA256 = re.compile(r"[0-9a-f]{64}")
CONDITIONS = ("dataset", "split_sha256", "protocol", "checkpoint_rule")
STATES = ("launched", "running", "completed", "failed")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def safe(path):
    path = path.absolute()
    check(".." not in path.parts and not any(p.is_symlink() for p in (path, *path.parents)),
          "Use a direct path without links or '..'.")
    return path


def read(path):
    check(safe(path).is_file(), f"Expected a regular file for {path.name}.")
    return path.read_bytes()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate JSON keys.")
    return obj


def decode(data):
    obj = json.loads(data, object_pairs_hook=unique)
    check(isinstance(obj, dict), "Expected a JSON object.")
    return obj


def write(path, obj):
    data = (json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()
    pending = safe(path).with_suffix(".tmp")
    with pending.open("xb") as out:
        out.write(data)
    pending.replace(path)
    return digest(data)


def locked(folder):
    lock = decode(read(folder / "locked.json"))
    plan = lock.get("plan")
    check(type(lock.get("schema")) is int and lock["schema"] == 1 and isinstance(plan, dict),
          "Expected a schema 1 plan lock.")
    encoded = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    check(lock.get("sha256") == digest(encoded.encode()), "Plan fingerprint mismatch.")
    check(plan.get("id") == folder.name and ID.fullmatch(folder.name), "Plan directory mismatch.")
    check(plan.get("kind") in ("experiment", "retrospective"), "Unsupported plan kind.")
    check(all(isinstance(plan.get(k), str) and plan[k].strip() for k in CONDITIONS)
          and SHA256.fullmatch(plan["split_sha256"]), "Invalid plan conditions.")
    methods, seeds, metrics = (plan.get(k) for k in ("methods", "seeds", "metrics"))
    check(isinstance(methods, dict) and methods and isinstance(metrics, dict) and metrics
          and all(isinstance(v, dict) and "unit" in v and "direction" in v for v in metrics.values()),
          "Invalid plan methods or metrics.")
    check(seeds == ["fixed"] or (isinstance(seeds, list) and seeds
          and all(type(s) is int and s >= 0 for s in seeds)), "Invalid plan seeds.")
    return plan, lock["sha256"]


def reserve(folder, run_id):
    runs = safe(folder / ".runs")
    runs.mkdir(mode=0o700, exist_ok=True)
    target = runs / run_id
    try:
        target.mkdir(mode=0o700)
    except FileExistsError:
        raise ValueError("Run ID already used. Choose a new ID.") from None
    return target


def local(args, record, command):
    check(VERSION.fullmatch(args.code), "Use a commit or short version label.")
    config = safe(args.config)
    record.update(source="local", code_version=args.code, config_sha256=digest(read(config)))
    run = reserve(args.plan, args.id)
    write(run / "record.json", record)
    metrics = run / "metrics.json"
    env = dict(os.environ, FOLIO_RUN_DIR=str(run), FOLIO_METRICS=str(metrics), FOLIO_CONFIG=str(config),
               FOLIO_METHOD=args.method, FOLIO_SEED=str(args.seed))
    status = {"exp_id": args.id, "state": "running", "exit_code": None, "log": "run.log",
              "started_at": now(), "last_heartbeat": now()}
    write(run / "status.json", status)
    with (run / "run.log").open("xb") as log:
        try:
            child = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=env)
        except OSError:
            log.write(b"Could not launch the requested executable.\n")
            code = 127
        else:
            try:
                while True:
                    try:
                        code = child.wait(timeout=30)
                        break
                    except subprocess.TimeoutExpired:
                        status.update(last_heartbeat=now())
                        write(run / "status.json", status)
            except KeyboardInterrupt:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
                code = 130
    if metrics.exists() or metrics.is_symlink():
        record["metrics_sha256"] = digest(read(metrics))
        write(run / "record.json", record)
    status.update(state="completed" if code == 0 else "failed", exit_code=code, ended_at=now(),
                  last_heartbeat=now())
    write(run / "status.json", status)
    print(args.id, status["state"], code)
    return 128 - code if code < 0 else code


def imported(args, record, plan):
    hashes = {}

    def artifact(path, key):
        data = read(path)
        hashes[key] = digest(data)
        return decode(data)

    meta = artifact(args.metadata, "metadata.json")
    for key in (*CONDITIONS, "method", "seed"):
        check(type(meta.get(key)) is type(record[key]) and meta[key] == record[key],
              f"Metadata mismatch for {key}.")
    for key, pattern in (("code_version", VERSION), ("config_sha256", SHA256)):
        check(isinstance(meta.get(key), str) and pattern.fullmatch(meta[key]), f"Invalid {key}.")
        record[key] = meta[key]
    if args.job_id is not None:
        check(VERSION.fullmatch(args.job_id), "Use a short job ID.")
        record["job_id"] = args.job_id
    record["artifact_sha256"] = hashes
    source = safe(args.source)
    status = {"exp_id": args.id, "started_at": None, "last_heartbeat": None, "log": None}
    if source.is_dir():
        record["source"] = "run-dir"
        original = artifact(source / "status.json", "status.json")
        state, code = original.get("state"), original.get("exit_code")
        check(state in STATES and (code is None or type(code) is int), "Invalid run status.")
        status.update(state=state, exit_code=code)
        for key in ("started_at", "last_heartbeat", "ended_at"):
            value = original.get(key)
            if isinstance(value, str) and re.fullmatch(r"[0-9T:.+Z -]+", value):
                status[key] = value
        path = safe(source / "metrics.json")
        values = artifact(path, "metrics.json") if path.exists() else None
    else:
        original = artifact(source, "seed-json.json")
        rows = original.get("records")
        check(original.get("verdict") == "PASS" and isinstance(rows, list), "Expected PASS records in the seed report.")
        matches = [r for r in rows if isinstance(r, dict) and type(r.get("seed")) is int
                   and r["seed"] == args.seed]
        check(len(matches) == 1, "Expected exactly one report record for this seed.")
        values = matches[0]
        record.update(source="seed-json", verdict="PASS")
        if "test_size" in values:
            check(type(values["test_size"]) is int and values["test_size"] > 0, "Invalid test size.")
            record["test_size"] = values["test_size"]
        status.update(state="completed", exit_code=None, exit_code_source="reader_verdict")
    if values is not None:
        metrics = {k: values[k] for k in plan["metrics"] if values.get(k) is not None}
        check(all(type(v) in (int, float) and math.isfinite(v) for v in metrics.values()),
              "Expected finite numeric metric values.")
    run = reserve(args.plan, args.id)
    if values is not None:
        record["metrics_sha256"] = write(run / "metrics.json", metrics)
    write(run / "record.json", record)
    write(run / "status.json", status)
    print(args.id, status["state"], status["exit_code"])


def show(folder):
    print("run_id state exit_code")
    runs = safe(folder / ".runs")
    if runs.exists():
        for run in sorted(runs.iterdir()):
            check(ID.fullmatch(run.name) and safe(run).is_dir(), "Unexpected run entry.")
            path = safe(run / "status.json")
            status = decode(read(path)) if path.exists() else {}
            state, code = status.get("state"), status.get("exit_code")
            print(run.name, state if state in STATES else "unknown", code if type(code) is int else "-")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("start", "import", "status"):
        sub = commands.add_parser(name)
        sub.add_argument("plan", type=Path)
        if name == "status":
            continue
        sub.add_argument("--id", required=True)
        sub.add_argument("--method", required=True)
        sub.add_argument("--seed", required=True)
        if name == "start":
            sub.add_argument("--code", required=True)
            sub.add_argument("--config", type=Path, required=True)
        else:
            sub.add_argument("--source", type=Path, required=True)
            sub.add_argument("--metadata", type=Path, required=True)
            sub.add_argument("--job-id")
    argv = sys.argv[1:]
    split = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:split])
    command = argv[split + 1:]
    if (args.action == "start" and not command) or (args.action != "start" and split < len(argv)):
        parser.error("Only start takes and requires '-- COMMAND [ARGS ...]'.")
    try:
        args.plan = safe(args.plan)
        plan, fingerprint = locked(args.plan)
        if args.action == "status":
            return show(args.plan)
        check(ID.fullmatch(args.id), "Invalid run ID.")
        check(args.method in plan["methods"], "Unplanned method.")
        check(re.fullmatch(r"fixed|0|[1-9][0-9]*", args.seed), "Invalid seed.")
        if args.seed != "fixed":
            args.seed = int(args.seed)
        check(args.seed in plan["seeds"], "Unplanned seed.")
        record = {"run_id": args.id, "plan_sha256": fingerprint, "method": args.method, "seed": args.seed}
        record.update({k: plan[k] for k in CONDITIONS})
        if args.action == "start":
            check(plan["kind"] == "experiment", "Retrospective plans are import only.")
            return local(args, record, command)
        return imported(args, record, plan)
    except (OSError, ValueError, OverflowError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    sys.exit(main())
