---
name: research-analysis
description: "시드별 실행 기록과 선행연구의 보고값을 대조해 실험 논문·사후 분석·서베이의 근거표와 집필 자료를 만든다. Use for experiment analysis, missing runs, matched comparisons, literature synthesis and checking claims before writing."
---

# 연구 결과 분석과 근거 대조

해당 논문의 질문과 근거부터 확인한다. 프로젝트 루트에서 Python 3.10 이상을 사용한다. 아래 `$skill`은 이 파일이 있는 디렉터리다. [자료 형식과 비교 기준](references/evidence.md)을 읽는다.

## 분석 준비

1. `evidence/plans/<HYP-ID>/locked.json`에서 질문, 계획 유형과 분석 기준을 읽는다. 계획 전에 결과를 봤다면 `research-planning`으로 사후 분석임을 표시한다. 새 실험, 재현, 기존 결과와 문헌만 쓰는 서베이를 구분한다.
2. `research-integrations`에서 원문을 확인한 `evidence/studies.csv`와 검색 이력을 대조한다. 선택한 문헌 ID, 중복 판본, 문헌별 비교 조건, 위치와 한계를 확인한다. `study_ids`가 비어 있으면 현재 근거표 전체가 대상이다.
3. 실험은 `research-execution`의 실행 기록이나 기존 결과 CSV에서 시도한 방법과 시드를 모두 확인한다. 실패, 결측, 중복, 예산 차이와 사후 선택을 보고한다. 원문 보고값은 문헌에, 직접 재현한 값은 역할이 `reproduction`인 실행에 연결한다. 결과가 없으면 근거 부족으로 남긴다.

## 보고서 생성과 대조

```sh
plan=papers/my-study/evidence/plans/HYP-001
python3 -B "$skill/scripts/analyze.py" "$plan" --name analysis-1
python3 -B "$skill/scripts/analyze.py" "$plan" --name analysis-1 --verify
```

기존 CSV를 추가할 때는 두 명령 모두에 `--runs evidence-input/runs.csv`를 붙인다. 다른 문헌표가 필요하면 두 명령에 같은 `--studies`를 지정한다. 같은 실행을 두 경로에서 넣지 않는다. `survey`는 문헌 자료만 읽는다.

`reports/analysis-1/report.md`에서 질문과 결과, 문헌, 보류된 항목을 확인한다. `--verify`는 같은 입력으로 파일을 다시 계산해 비교한다. 새 결과를 반영할 때에는 새 이름을 지정하고 이전 판본과 결론이 달라진 이유를 기록한다. 기존 보고서를 덮어쓰지 않는다.

## 집필 전에 할 해석

- 계획한 효과, 반증 조건, 관측값을 각각 적고 지지·반박·판단 보류 중 어떤 판단이 가능한지 근거를 제시한다. 기준 방법과 비교 방법의 차이는 단위와 방향을 함께 쓴다. 불확실성이나 통계 검정을 정당화할 근거가 부족하면 판단 범위를 제한한다.
- 문헌에 나온 비교 대상·평가 시점·데이터와 이번 연구가 일치하는지 점검한다. 직접 비교가 어려우면 조건 차이를 논의한다. 서베이는 저자별 관찰과 이번 종합에서 도출한 분류·가설을 분리한다.
- `review-notes.md`에 원고의 주장별로 분석 경로, `RES-` 또는 `LIT-` ID, 실행 ID나 인용 키와 원문 위치, 대안 설명, 남은 쟁점을 남긴다. `paper-writing`에는 이 대응표와 실제 보고서, 확인한 표·그림만 넘긴다. 원고만 읽는 독립 심사자에게 비공개 로그와 저자 메모를 보내지 않는다.
