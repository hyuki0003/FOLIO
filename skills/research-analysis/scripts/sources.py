"""Read local run snapshots and literature tables without importing project-specific code."""

import csv
import hashlib
import io
import json
import math
import re
from pathlib import Path

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}")
HASH = re.compile(r"[0-9a-f]{64}")
CONDITIONS = ("dataset", "split_sha256", "protocol", "checkpoint_rule")
CSV_FIELDS = ("run_id", "method", "seed", "state", "code_version", "config_sha256", *CONDITIONS)
RUN_FIELDS = (*CSV_FIELDS, "role", "metric", "unit", "value", "flag", "source", "source_line",
              "exit_code", "test_size", "job_id", "metrics_sha256")
LIT_FIELDS = ("evidence_id", "study_id", "source_line", "title", "version", "identifier", "source_location",
              "population", "comparison", "metric", "value", "unit", "claim", "limitations", "flag")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def safe(path: Path):
    path = path.absolute()
    require(".." not in path.parts and not any(p.is_symlink() for p in (path, *path.parents)),
            "Use a direct path without links or '..'.")
    return path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path, key, hashes):
    require(safe(path).is_file(), f"Expected a regular file for {key}.")
    data = path.read_bytes()
    hashes[key] = digest(data)
    return data


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON keys.")
    return obj


def parse(data):
    obj = json.loads(data, object_pairs_hook=unique)
    require(isinstance(obj, dict), "Expected a JSON object.")
    return obj


def lock_plan(folder, hashes):
    lock = parse(read(folder / "locked.json", "locked.json", hashes))
    plan = lock.get("plan")
    require(type(lock.get("schema")) is int and lock["schema"] == 1 and isinstance(plan, dict),
            "Expected a schema 1 lock.")
    encoded = json.dumps(plan, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    require(lock.get("sha256") == digest(encoded.encode()), "Plan fingerprint mismatch.")
    require(plan.get("id") == folder.name and ID.fullmatch(folder.name) and folder.parent.name == "plans"
            and folder.parents[1].name == "evidence" and folder.parents[2].name == plan.get("paper_id"),
            "Lock does not belong to this plan directory.")
    require(plan.get("kind") in ("experiment", "retrospective", "survey")
            and isinstance(plan.get("study_ids"), list), "Invalid plan. Use research-planning.")
    if plan["kind"] != "survey":
        require(all(plan.get(k) for k in (*CONDITIONS, "methods", "seeds", "metrics"))
                and list(plan["methods"].values()).count("baseline") == 1, "Missing experiment design.")
    return plan, lock["sha256"]


def table(data, required):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    fields = reader.fieldnames or []
    require(fields and all(fields) and len(set(fields)) == len(fields), "Ambiguous or missing CSV headers.")
    require(set(required) <= set(fields), "Missing CSV fields: " + ", ".join(sorted(set(required) - set(fields))))
    for row in reader:
        require(None not in row and None not in row.values(), f"Malformed CSV near line {reader.line_num}.")
        yield reader.line_num, {k: v.strip() for k, v in row.items()}


def literature(path, selected, hashes, explicit):
    output, found = [], set()
    if safe(path).exists() or explicit:
        for line, row in table(read(path, "studies.csv", hashes), ()):
            key = row.get("study_id") or row.get("bibtex_key")
            require(key, f"Expected study_id or bibtex_key near line {line}.")
            if selected and key not in selected:
                continue
            found.add(key)
            item = {k: row.get(k, "") for k in LIT_FIELDS}
            item.update(study_id=key, source_line=line, title=item["title"] or row.get("study", ""),
                        identifier=item["identifier"] or row.get("record_url") or row.get("evidence_url", ""),
                        version=item["version"] or row.get("publication", ""),
                        population=item["population"] or row.get("signal", ""),
                        comparison=item["comparison"] or row.get("variation", ""),
                        limitations=item["limitations"] or row.get("interpretation_limit", ""))
            if not item["claim"]:
                item["claim"] = " / ".join(row[k] for k in ("earlier_evaluation", "target_evaluation") if row.get(k))
            gaps = [k for k in ("identifier", "source_location", "limitations") if not item[k]]
            if item["value"]:
                gaps.extend(k for k in ("metric", "unit") if not item[k])
            elif not item["claim"]:
                gaps.append("claim")
            item["flag"] = "missing_" + "+".join(gaps) if gaps else "check_original"
            output.append(item)
    for key in selected:
        if key not in found:
            output.append({"study_id": key, "flag": "missing_study"})
    for number, entry in enumerate(output, 1):
        entry["evidence_id"] = f"LIT-{number:03d}"
    return output


def csv_runs(path, hashes):
    by_id = {}
    for line, row in table(read(path, "external-runs.csv", hashes), (*CSV_FIELDS, "metric", "unit", "value")):
        run_id = row["run_id"]
        require(ID.fullmatch(run_id), f"Invalid run ID near line {line}.")
        record = {k: row.get(k, "") for k in (*CSV_FIELDS, "test_size", "job_id", "exit_code")}
        record.update(source="csv", metrics_sha256=hashes["external-runs.csv"])
        previous, metrics = by_id.setdefault(run_id, (record, {}))
        require(previous == record, f"Inconsistent metadata for {run_id}.")
        metric = row["metric"]
        require(metric not in metrics, f"Repeated metric for {run_id}. Keep one row per run and metric.")
        metrics[metric] = (row["value"], row["unit"], line)
    for record, metrics in by_id.values():
        yield record, metrics, ""


def local_runs(folder, plan, fingerprint, hashes):
    runs = safe(folder / ".runs")
    if not runs.exists():
        return

    def load(directory, name):
        key = f"{directory.name}/{name}.json"
        return parse(read(directory / (name + ".json"), key, hashes))

    for run in sorted(runs.iterdir()):
        require(ID.fullmatch(run.name) and safe(run).is_dir(), "Unexpected entry in .runs.")
        record, metrics, error = {}, {}, ""
        try:
            record = load(run, "record")
            status = load(run, "status")
            require(record.get("run_id") == status.get("exp_id") == run.name
                    and record.get("plan_sha256") == fingerprint, "Foreign run.")
            source = record.get("source")
            require(source in ("local", "run-dir", "seed-json"), "Unknown run source.")
            require(plan["kind"] != "retrospective" or source != "local", "Unexpected local run.")
            record.update(state=status.get("state"), exit_code=status.get("exit_code"))
            if source == "seed-json":
                require(status.get("exit_code_source") == "reader_verdict" and record.get("verdict") == "PASS"
                        and status.get("exit_code") is None, "Unconfirmed reader verdict.")
            if record["state"] == "completed":
                values = load(run, "metrics")
                require(record.get("metrics_sha256") == hashes[run.name + "/metrics.json"], "Metrics changed.")
                metrics = {name: (value, plan["metrics"][name]["unit"], "")
                           for name, value in values.items() if name in plan["metrics"]}
        except (OSError, ValueError):
            error = "invalid_snapshot"
        record["run_id"] = run.name
        yield record, metrics, error


def metadata_flag(r, plan):
    if r.get("method") not in plan["methods"]:
        return "unplanned_method"
    if str(r.get("seed")) not in {str(s) for s in plan["seeds"]}:
        return "unplanned_seed"
    state, code = r.get("state"), r.get("exit_code")
    if state != "completed":
        return state if state in ("failed", "running", "launched", "cancelled") else "unknown_state"
    if r["source"] == "csv":
        if code not in ("", "0"):
            return "invalid_exit"
    elif r["source"] != "seed-json" and (type(code) is not int or code != 0):
        return "invalid_exit"
    for key in CONDITIONS:
        if r.get(key) != plan[key]:
            return "mismatch_" + key
    for key, rule in (("config_sha256", HASH), ("code_version", VERSION)):
        if not rule.fullmatch(str(r.get(key, ""))):
            return "invalid_" + key
    if r.get("test_size", "") != "" and not re.fullmatch("[1-9][0-9]*", str(r["test_size"])):
        return "invalid_test_size"
    return ""


def observations(folder, plan, fingerprint, path, hashes):
    attempts, seen, output = [], set(), []
    attempts.extend(local_runs(folder, plan, fingerprint, hashes))
    if path:
        attempts.extend(csv_runs(path, hashes))
    for record, metrics, error in attempts:
        run_id = record["run_id"]
        require(run_id not in seen, f"Run {run_id} occurs in more than one source.")
        seen.add(run_id)
        reason = error or metadata_flag(record, plan)
        for name, spec in plan["metrics"].items():
            row = {k: record.get(k, "") for k in RUN_FIELDS}
            row.update(metric=name, seed=str(record.get("seed", "")), role=plan["methods"].get(row["method"], ""))
            flag = reason
            if name not in metrics:
                flag = flag or "missing_metric"
            else:
                value, unit, line = metrics[name]
                row.update(unit=unit, source_line=line)
                if unit != spec["unit"]:
                    flag = flag or "mismatch_unit"
                try:
                    require(type(value) in (int, float) or row["source"] == "csv", "Invalid numeric type.")
                    require(math.isfinite(float(value)), "Non-finite value.")
                    row["value"] = value
                except (ValueError, TypeError, OverflowError):
                    flag = flag or "invalid_value"
            row["flag"] = flag or "ok"
            output.append(row)
    return output
