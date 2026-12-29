"""Create a Folio research plan, check grouped splits, and freeze a reproducible snapshot."""

import argparse
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
import re

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
HYP = re.compile(r"HYP-[0-9]{3,}")
KINDS = ("experiment", "retrospective", "survey")
COMMON = ("question", "gap", "analysis_plan")
SURVEY = ("scope", "search_strategy", "eligibility")
DESIGN = ("hypothesis", "prediction", "falsifier", "meaningful_effect", "budget")
CONDITIONS = ("dataset", "split_unit", "split_sha256", "protocol", "checkpoint_rule", "primary_metric")
ROLES = ("baseline", "proposed", "ablation", "reproduction")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def safe(path):
    path = path.absolute()
    require(".." not in path.parts and not any(p.is_symlink() for p in (path, *path.parents)),
            "Use a direct path without links or '..'.")
    return path


def read(path):
    require(safe(path).is_file(), f"Expected a regular file for {path.name}.")
    return path.read_bytes()


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON keys.")
    return obj


def parse(path):
    obj = json.loads(read(path), object_pairs_hook=unique)
    require(isinstance(obj, dict), f"Expected an object in {path.name}.")
    return obj


def store(path, data):
    content = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    with safe(path).open("x", encoding="utf-8") as out:
        out.write(content + "\n")


def init(paper, plan_id, kind):
    require(HYP.fullmatch(plan_id), "Use a plan ID such as HYP-001.")
    require(ID.fullmatch(paper.name) and safe(paper / "evidence").is_dir(),
            "Choose an existing paper with an evidence directory.")
    folder = safe(paper / "evidence" / "plans" / plan_id)
    fields = SURVEY if kind == "survey" else CONDITIONS + (DESIGN if kind == "experiment" else ("selection",))
    plan = {"id": plan_id, "paper_id": paper.name, "kind": kind, "study_ids": []}
    plan.update(dict.fromkeys((*COMMON, *fields), ""))
    if kind != "survey":
        plan.update(methods={}, seeds=[], metrics={})
    folder.mkdir(parents=True, exist_ok=False)
    (folder / ".gitignore").write_text("/.runs/\n", encoding="utf-8")
    store(folder / "plan.json", plan)
    print(folder / "plan.json")


def validate(plan, folder):
    require(plan.get("id") == folder.name and HYP.fullmatch(folder.name), "Plan ID does not match directory.")
    require(folder.parent.name == "plans" and folder.parents[1].name == "evidence"
            and plan.get("paper_id") == folder.parents[2].name, "Unexpected paper ID or directory layout.")
    kind = plan.get("kind")
    require(kind in KINDS, "Invalid plan kind.")
    extra = SURVEY if kind == "survey" else CONDITIONS + (DESIGN if kind == "experiment" else ("selection",))
    missing = [k for k in (*COMMON, *extra) if not isinstance(plan.get(k), str) or not plan[k].strip()]
    require(not missing, "Fill in these fields first: " + ", ".join(missing))
    ids = plan.get("study_ids")
    require(isinstance(ids, list) and all(isinstance(v, str) and v.strip() == v and v for v in ids)
            and len(set(ids)) == len(ids), "study_ids must be a list of distinct, nonempty reference IDs.")
    if kind == "survey":
        require(not any(k in plan for k in ("seeds", "metrics", "methods")), "Keep survey plans literature-only.")
        return
    require(re.fullmatch(r"[0-9a-f]{64}", plan["split_sha256"]), "Use the SHA-256 of the actual split manifest.")
    methods = plan.get("methods")
    require(isinstance(methods, dict) and len(methods) >= 2 and list(methods.values()).count("baseline") == 1
            and all(ID.fullmatch(k) and role in ROLES for k, role in methods.items()),
            "Specify exactly one baseline and at least one proposed, ablation or reproduction method.")
    seeds = plan.get("seeds")
    require(seeds == ["fixed"] or (isinstance(seeds, list) and seeds
            and all(type(s) is int and s >= 0 for s in seeds) and len(set(seeds)) == len(seeds)),
            "Use distinct nonnegative integer seeds or the single value ['fixed'].")
    metrics = plan.get("metrics")
    require(isinstance(metrics, dict) and plan["primary_metric"] in metrics,
            "Declare the primary metric in metrics.")
    for name, spec in metrics.items():
        require(ID.fullmatch(name) and isinstance(spec, dict)
                and isinstance(spec.get("unit"), str) and spec["unit"].strip()
                and spec.get("direction") in ("higher", "lower"),
                "Each metric needs a short name, a unit and direction higher or lower.")


def check(folder, freeze):
    folder = safe(folder)
    plan = parse(folder / "plan.json")
    validate(plan, folder)
    encoded = json.dumps(plan, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    fingerprint = hashlib.sha256(encoded.encode()).hexdigest()
    target = safe(folder / "locked.json")
    if target.exists():
        lock = parse(target)
        require(type(lock.get("schema")) is int and lock["schema"] == 1 and lock.get("sha256") == fingerprint
                and lock.get("plan") == plan, "Plan differs from its lock. Use a new HYP ID for changes.")
        require(not freeze, "Plan already locked. Use check to verify the snapshot.")
    elif freeze:
        store(target, {"schema": 1, "plan": plan, "sha256": fingerprint,
                       "locked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    print("locked" if target.exists() else "draft", plan["id"], fingerprint)


def audit(path, group, split):
    data = read(path)
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    fields = rows.fieldnames or []
    require(group != split and group in fields and split in fields and len(set(fields)) == len(fields),
            "Choose distinct, unambiguous group and split columns.")
    groups, buckets, overlap = {}, set(), set()
    count = 0
    for row in rows:
        key, partition = (row.get(group) or "").strip(), (row.get(split) or "").strip()
        require(key and partition and None not in row and None not in row.values(),
                f"Empty group or split, or malformed row near line {rows.line_num}.")
        if groups.setdefault(key, partition) != partition:
            overlap.add(key)
        buckets.add(partition)
        count += 1
    require(len(buckets) >= 2, "Expected at least two partitions.")
    require(not overlap, f"Groups shared across partitions: {len(overlap)}. Do not use this split.")
    print(json.dumps({"rows": count, "groups": len(groups), "partitions": len(buckets),
                      "split_sha256": hashlib.sha256(data).hexdigest()}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    create = sub.add_parser("init", help="Create one new plan inside an existing paper.")
    create.add_argument("paper", type=Path)
    create.add_argument("--id", required=True)
    create.add_argument("--kind", choices=KINDS, default="experiment")
    for action in ("check", "lock"):
        sub.add_parser(action, help="Validate a draft or freeze a new snapshot.").add_argument("plan", type=Path)
    split = sub.add_parser("audit-split", help="Check group overlap without printing identifiers.")
    split.add_argument("csv", type=Path)
    split.add_argument("--group-field", default="group")
    split.add_argument("--split-field", default="split")
    args = parser.parse_args()
    try:
        if args.action == "init":
            init(args.paper, args.id, args.kind)
        elif args.action == "audit-split":
            audit(args.csv, args.group_field, args.split_field)
        else:
            check(args.plan, args.action == "lock")
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
