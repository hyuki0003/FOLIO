"""Check local tools without network calls, or start a new paper in the current project."""

import argparse
from pathlib import Path
import re
import shutil
import sys

SKILLS = Path(__file__).resolve().parents[2]
TOOLS = (
    ("pdftotext", "PDF 텍스트 읽기"),
    ("pdflatex", "기본 LaTeX 원고 컴파일"),
    ("bibtex", "BibTeX 인용 처리"),
    ("git", "심사본 커밋 확인과 검토실 버전 지정"),
    ("pdftocairo", "검토실 페이지 생성"),
    ("node", "검토실 HTML 조립, 권장 버전 24"),
    ("synctex", "검토실 소스 행 연결 개선"),
)

TEX = r"""\documentclass{article}
\title{Working draft}
\author{}
\date{}
\begin{document}
\maketitle
% Replace the working title and organize sections around the research question.
% After adding citations, enable the bibliography or use the venue template.
% \bibliographystyle{plain}
% \bibliography{references}
\end{document}
"""


def check():
    print("Python", sys.version.split()[0])
    for name in ("research-setup", "research-integrations", "research-planning", "paper-reproduction",
                 "research-execution", "research-analysis", "paper-writing", "paper-review"):
        print("OK" if (SKILLS / name / "SKILL.md").is_file() else "미설치", name)
    for program, purpose in TOOLS:
        print("OK" if shutil.which(program) else "미설치", program, "·", purpose)
    print("검토실 빌드 파일", "있음" if Path("review/build.py").is_file() else "없음")
    print("추가 도구는 해당 기능을 사용할 때 필요합니다. 계정과 네트워크는 조회하지 않았습니다.")


def start(slug):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("논문 ID에는 영문 소문자와 숫자를 쓰고 단어는 하이픈으로 구분하세요.")
    root = Path("papers")
    paper = root / slug
    if root.is_symlink() or paper.is_symlink() or paper.exists():
        raise ValueError("이미 있는 논문이나 링크는 그대로 둡니다. 새 ID를 선택하세요.")
    paper.mkdir(parents=True)
    evidence = paper / "evidence"
    evidence.mkdir()
    (paper / "README.md").write_text(
        f"# {slug}\n\n## 연구 질문\n\n## 범위와 비교 조건\n\n"
        "## 연구 계획과 근거\n\n"
        "| 계획 ID와 유형 | 선행연구 ID | 분석 보고서 | 근거 ID와 원고 위치 |\n"
        "|---|---|---|---|\n\n## 확인한 결과와 한계\n\n"
        "## 독립 심사\n\n| 요청 | 최초 R1 수신 일시 (KST) | 심사본과 커밋 | 최초 점수 | 최종 점수 | 재심 횟수 |\n"
        "|---|---|---|---|---|---|\n", encoding="utf-8")
    (evidence / "search-log.md").write_text(
        "# 문헌 검색 기록\n\n## 포함·제외 기준\n\n## 검색 이력\n\n"
        "| 날짜 | 데이터베이스 | 검색식·필터 | 후보 수 | 중복 제거 후 | 선정 수 | 제외 사유 |\n"
        "|---|---|---|---|---|---|---|\n", encoding="utf-8")
    (evidence / "studies.csv").write_text(
        "study_id,title,version,identifier,source_location,population,comparison,metric,value,unit,claim,limitations\n",
        encoding="utf-8")
    (paper / "review-notes.md").write_text(
        "# 근거 대조\n\n## 확인한 항목\n\n"
        "| 원고 절·표·행 | 주장 | 계획·분석·근거 ID | 실행 ID 또는 인용 키와 원문 위치 | 비교 조건과 한계 |\n"
        "|---|---|---|---|---|\n\n## 미확인 항목과 해석의 한계\n\n"
        "## 이어서 할 일\n\n### 마지막으로 검증한 판본\n\n### 다음 단계와 남은 결정\n", encoding="utf-8")
    (paper / "main.tex").write_text(TEX, encoding="utf-8")
    (paper / "references.bib").touch()
    print(paper)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check", help="Report local capabilities without contacting services.")
    sub.add_parser("init", help="Create a new paper without changing any existing paper.").add_argument("paper_id")
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.exit(1, "Python 3.10 이상을 사용하세요.\n")
    try:
        if args.action == "check":
            check()
        else:
            start(args.paper_id)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
