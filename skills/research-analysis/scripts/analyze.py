"""Build or verify a Folio evidence report from a locked plan and original observations."""

import argparse
from collections import defaultdict
import csv
import html
import io
import json
from pathlib import Path
import statistics

from sources import (ID, LIT_FIELDS, RUN_FIELDS, digest, literature, lock_plan, observations,
                     require, safe)

SUMMARY = ("evidence_id", "method", "role", "metric", "unit", "direction", "primary",
           "planned", "valid", "mean", "sd", "baseline", "delta_mean", "delta_sd", "comparison", "run_ids")
PAIRED = ("evidence_id", "metric", "method", "baseline", "seed", "candidate_id", "baseline_id",
          "candidate_value", "baseline_value", "delta", "unit", "flag")


def csv_bytes(fields, rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def describe(values):
    return statistics.mean(values), statistics.stdev(values) if len(values) > 1 else ""


def select(rows):
    # A failed attempt followed by one success is auditable. Multiple completed
    # attempts would require a selection rule that this tool cannot infer.
    complete = [r for r in rows if r["state"] == "completed"]
    if len(complete) > 1:
        for r in complete:
            if r["flag"] == "ok":
                r["flag"] = "duplicate_completed"
        return None, "duplicate_completed"
    if not complete:
        return None, "no_completion" if rows else "missing_run"
    row = complete[0]
    return (row, "ok") if row["flag"] == "ok" else (None, row["flag"])


def aggregate(plan, rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["method"], row["metric"], row["seed"]].append(row)
    selected = {key: select(batch) for key, batch in groups.items()}
    baseline = next(k for k, v in plan["methods"].items() if v == "baseline")
    summary, paired = [], []
    seeds = [str(s) for s in plan["seeds"]]
    for metric, spec in plan["metrics"].items():
        for method, role in plan["methods"].items():
            key = f"RES-{len(summary) + 1:03d}"
            values, ids, pairs = [], [], []
            for seed in seeds:
                row, reason = selected.get((method, metric, seed), (None, "missing_run"))
                ref, ref_reason = selected.get((baseline, metric, seed), (None, "missing_run"))
                if row:
                    values.append(float(row["value"]))
                    ids.append(row["run_id"])
                if method == baseline:
                    continue
                pair = {"evidence_id": key, "metric": metric, "method": method, "baseline": baseline,
                        "seed": seed, "unit": spec["unit"], "flag": reason if not row else ref_reason}
                if row:
                    pair.update(candidate_id=row["run_id"], candidate_value=row["value"])
                if ref:
                    pair.update(baseline_id=ref["run_id"], baseline_value=ref["value"])
                if row and ref:
                    if str(row["test_size"]) != str(ref["test_size"]):
                        pair.update(flag="mismatch_test_size")
                    else:
                        pair["delta"] = float(row["value"]) - float(ref["value"])
                pairs.append(pair)
            result = {"evidence_id": key, "method": method, "role": role, "metric": metric,
                      "unit": spec["unit"], "direction": spec["direction"], "primary": metric == plan["primary_metric"],
                      "planned": len(seeds), "valid": len(values), "baseline": baseline, "run_ids": " ".join(ids),
                      "comparison": "reference" if method == baseline else "withheld"}
            if len(values) == len(seeds):
                result["mean"], result["sd"] = describe(values)
            if pairs and all(pair["flag"] == "ok" for pair in pairs):
                result["delta_mean"], result["delta_sd"] = describe([p["delta"] for p in pairs])
                result["comparison"] = "paired"
            else:
                for pair in pairs:
                    pair.pop("delta", None)
                    if pair["flag"] == "ok":
                        pair["flag"] = "incomplete_set"
            paired.extend(pairs)
            summary.append(result)
    return summary, paired


def md(value):
    text = html.escape(" ".join(str(value).split()), quote=False)
    for char in "\\`*_{}[]()#!|~":
        text = text.replace(char, f"&#{ord(char)};")
    return text or "—"


def number(item, field):
    value = item.get(field, "")
    return format(value, ".8g") if value != "" else "—"


def report(plan, fingerprint, rows, summary, studies):
    labels = {"survey": "문헌 서베이", "experiment": "실험 계획", "retrospective": "기존 결과의 사후 분석"}
    lines = [
        f"# {plan['id']} · {labels[plan['kind']]}",
        "", f"**연구 질문**　{md(plan['question'])}", "", f"**선행연구에서 남은 질문**　{md(plan['gap'])}",
        "", f"**분석 계획**　{md(plan['analysis_plan'])}", "",
        f"[계획 원본](../../locked.json) · SHA-256 `{fingerprint}` · [파일 대조표](manifest.json)", "",
    ]
    if plan["kind"] == "survey":
        lines += [f"**범위**　{md(plan['scope'])}", "", f"**검색**　{md(plan['search_strategy'])}",
                  "", f"**선정 기준**　{md(plan['eligibility'])}", ""]
    else:
        if plan["kind"] == "retrospective":
            lines += [f"**결과 선택 기준**　{md(plan['selection'])}", "",
                      "결과를 얻은 뒤 정한 분석이다. 결과를 보기 전에 확정한 가설로 서술하지 않는다.", ""]
        else:
            lines += [f"**가설**　{md(plan['hypothesis'])}", "", f"**예측**　{md(plan['prediction'])}", "",
                      f"**반증 조건**　{md(plan['falsifier'])}", "",
                      f"**의미 있는 차이**　{md(plan['meaningful_effect'])}", ""]
        lines += [
            "## 자체 실행과 재현 결과", "",
            f"데이터 {md(plan['dataset'])} · 분할 단위 {md(plan['split_unit'])} · 주 지표 {md(plan['primary_metric'])}",
            "", f"평가 절차 {md(plan['protocol'])} · 체크포인트 {md(plan['checkpoint_rule'])}", "",
            "| 근거 | 방법 | 역할 | 지표 | 단위 | 방향 | 유효/계획 | 평균 | 표본 SD | Δ 평균 | Δ 표본 SD | 판정 |",
            "|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|",
        ]
        for item in summary:
            fields = [item[k] for k in ("evidence_id", "method", "role", "metric", "unit", "direction")]
            fields += [f"{item['valid']}/{item['planned']}", *[number(item, k) for k in
                       ("mean", "sd", "delta_mean", "delta_sd")], item["comparison"]]
            lines.append("| " + " | ".join(map(md, fields)) + " |")
        lines += [
            "", "Δ는 같은 시드의 비교 방법 값에서 기준 방법 값을 뺀 차이다. lower 지표에서는 음수가 감소를 뜻한다.",
            "계획한 시드가 모두 갖춰진 경우에만 평균을 표시한다. 반복이 한 번이면 표본 SD는 비워 둔다.",
            "withheld는 비교 보류다. 실패한 시도와 시드별 보류 사유를 먼저 확인한다.", "",
            "[전체 실행과 제외 사유](runs.csv) · [방법별 요약](summary.csv) · [시드별 짝과 차이](paired.csv)", "",
        ]
        issues = [(r["run_id"], r["metric"], r["flag"]) for r in rows if r["flag"] != "ok"]
        if issues:
            lines += ["### 제외되거나 끝나지 않은 관측", ""]
            lines.extend(f"- {md(run)} · {md(metric)} · {md(flag)}" for run, metric, flag in issues)
            lines.append("")
        lines += ["시드별 차이는 기술 통계다. 표본 독립성, 실제 코드의 평가 조건과 단위, 누수 가능성, "
                  "불확실성과 대안 설명을 원자료에서 확인한다.", ""]
    lines += ["## 선행연구의 보고 내용", "",
              "[문헌별 근거와 출처 행](literature.csv)에서 판본, 지표, 원문 위치와 해석의 한계를 확인한다. "
              "문헌 보고값은 자체 실행 통계에 포함하지 않는다.", ""]
    if not studies:
        lines += ["연결된 문헌이 없다. 검색 기록과 선별 상태를 확인한다.", ""]
    for study in studies:
        lines += [f"### {study['evidence_id']} · {md(study['study_id'])} · {md(study.get('title', ''))}", "",
                  f"- 원문 {md(study.get('source_location', ''))} · {md(study['flag'])}",
                  f"- 비교 {md(study.get('comparison', ''))} · 관찰 {md(study.get('claim', ''))}",
                  "- 보고값 " + " ".join(md(study.get(k, "")) for k in ("metric", "value", "unit")),
                  f"- 한계 {md(study.get('limitations', ''))}", ""]
    lines += ["## 원고로 옮기기", "",
              "서론에서 선행연구와 남은 질문을 연결한다. 방법에 선정·평가 기준을 적고 결과에 관측값을 제시한다. "
              "논의에서 조건 차이, 반례와 해석의 한계를 설명한다.",
              "각 주장에 이 보고서의 경로와 근거 ID를 연결하고, 확인한 원문과 실행 기록을 review-notes.md에 남긴다. "
              "누락된 근거와 확인되지 않은 해석은 결론에서 제외한다.", ""]
    return "\n".join(lines).encode()


def build(args):
    folder = safe(args.plan)
    hashes = {}
    plan, fingerprint = lock_plan(folder, hashes)
    studies = literature(args.studies or folder.parents[1] / "studies.csv", plan["study_ids"], hashes,
                         args.studies is not None)
    files = {"literature.csv": csv_bytes(LIT_FIELDS, studies)}
    rows, summary = [], []
    if plan["kind"] == "survey":
        require(not args.runs, "A survey report cannot include experiment rows.")
    else:
        rows = observations(folder, plan, fingerprint, args.runs, hashes)
        summary, paired = aggregate(plan, rows)
        files.update({"runs.csv": csv_bytes(RUN_FIELDS, rows), "paired.csv": csv_bytes(PAIRED, paired),
                      "summary.csv": csv_bytes(SUMMARY, summary)})
    files["report.md"] = report(plan, fingerprint, rows, summary, studies)
    manifest = {"schema": 1, "plan_sha256": fingerprint, "inputs": hashes,
                "outputs": {name: digest(data) for name, data in files.items()}}
    files["manifest.json"] = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="Path to the plan directory containing locked.json.")
    parser.add_argument("--name", default="analysis-1", help="New report ID within this plan.")
    parser.add_argument("--runs", type=Path, help="Additional long-form CSV with one row per run and metric.")
    parser.add_argument("--studies", type=Path, help="Override the paper's evidence/studies.csv.")
    parser.add_argument("--verify", action="store_true", help="Recompute and compare every report file, read-only.")
    args = parser.parse_args()
    try:
        require(ID.fullmatch(args.name), "Invalid report name.")
        target = safe(args.plan / "reports" / args.name)
        if not args.verify:
            require(not target.exists(), "Report already exists. Use --verify or a fresh --name.")
        files = build(args)
        if args.verify:
            for name, data in files.items():
                path = safe(target / name)
                require(path.is_file() and path.read_bytes() == data, f"Inputs or report changed. Check {name}.")
            print("verified", target / "report.md")
        else:
            target.mkdir(parents=True)
            for name, data in files.items():
                with (target / name).open("xb") as out:
                    out.write(data)
            print(target / "report.md")
    except (OSError, ValueError, csv.Error, OverflowError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
