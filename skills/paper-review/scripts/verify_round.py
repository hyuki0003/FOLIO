"""Validate a single reviewer's report for review_round.py."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re


DECISIONS = {"Reject": 1, "Marginal reject": 2, "Major revision": 3,
             "Minor revision": 4, "Accept": 5}
SCORES = {"Met": "2", "Partly met": "1", "Not met": "0", "NA": "NA"}
LEVELS = ("Critical", "Major", "Minor")
CHECKLIST = Path(__file__).resolve().parents[1] / "references" / "checklist_items.txt"
ITEMS = dict(line.split("\t") for line in CHECKLIST.read_text(encoding="utf-8").splitlines())


def require(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass
class Report:
    decision: str
    grades: dict[str, str]
    comments: Counter

    @property
    def score(self):
        return DECISIONS[self.decision]

    def total(self, part=""):
        values = [int(v) for k, v in self.grades.items() if k.startswith(part) and v != "NA"]
        return f"{sum(values)}/{2 * len(values)}"


def parse_report(text, reviewer, number):
    def field(label):
        values = re.findall(rf"^{label}:[ \t]*(.*)$", text, re.M)
        require(len(values) == 1, f"{label} 항목은 한 번만 작성하세요")
        return values[0].strip()

    decision = field("Decision")
    require(decision in DECISIONS, f"잘못된 판정 {decision}")
    report = Report(decision, {}, Counter())
    require(field("Overall score") == f"{report.score}/5", "판정과 종합 점수 불일치")
    seen = set()
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [s.strip().strip("*") for s in line.strip().strip("|").split("|")]
        key = cells[0]
        if re.fullmatch(r"[AB]\d+", key):
            require(key in ITEMS and key not in report.grades, f"알 수 없거나 중복된 항목 {key}")
            require(len(cells) >= 5 and cells[1] and cells[4], f"항목 또는 근거 누락 {key}")
            require(SCORES.get(cells[2]) == cells[3], f"상태와 점수 불일치 {key}")
            report.grades[key] = cells[3]
        elif re.match(r"R\d+", key) or (len(cells) > 1 and cells[1] in LEVELS):
            match = re.fullmatch(rf"{reviewer}-(0|[1-9]\d*)-[1-9]\d*", key)
            require(match and key not in seen, f"잘못되거나 중복된 지적 ID {key}")
            seen.add(key)
            if int(match[1]) < number:
                require(len(cells) >= 3 and cells[1] not in LEVELS and all(cells[1:3]),
                        f"이전 지적의 재검토 형식 오류 {key}")
            else:
                require(int(match[1]) == number and len(cells) >= 6 and cells[1] in LEVELS
                        and all(cells[2:6]), f"새 지적의 번호, 등급 또는 내용 오류 {key}")
                report.comments[cells[1]] += 1
    missing = ITEMS.keys() - report.grades.keys()
    require(not missing, f"점검 항목 누락 {sorted(missing)}")
    require(field("Score total") == report.total(), f"점검표 합계는 {report.total()}입니다")
    return report
