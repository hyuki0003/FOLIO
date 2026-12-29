---
name: research-planning
description: "Folio에서 연구 질문과 문헌 근거를 연결하고 사전 실험 설계, 기존 결과의 탐색적 분석 또는 문헌 조사 계획을 검토하고 잠근다. Use for hypothesis design, split overlap checks and locking a research plan before execution or analysis."
---

# 연구 계획 작성과 검토

프로젝트 루트에서 Python 3.10 이상을 사용한다. 아래 `$skill`은 이 파일이 있는 디렉터리다. `research-setup`으로 준비한 논문의 `README.md`와 `evidence/`를 먼저 읽는다. 원문 기반 설계·재현·이식은 `paper-reproduction`을 먼저 적용한다. 원문에 없는 선택, 근거가 불확실하거나 충돌하는 사항, 원문과의 차이는 근거와 영향을 설명하고 사용자와 합의한 범위만 확정한다.

## 1. 연구 유형을 정하고 초안을 만든다

| `--kind` | 선택 기준 | 검토할 내용 |
| --- | --- | --- |
| `experiment` | 결과를 보기 전에 새 비교를 설계한다 | 가설, 예측과 반증 조건, 의미 있는 효과 크기, 자원 한도와 중단 기준 |
| `retrospective` | 이미 얻은 결과를 탐색한다 | `selection`에 확인한 결과의 범위와 시점, 포함·제외한 시도와 이유, 선택 편향을 기록한다 |
| `survey` | 문헌만 조사한다 | 범위, 검색식과 출처, 문헌 선정 기준과 종합 방법 |

기존 계획이 있으면 먼저 `check`로 상태를 확인한다. 새 계획에는 `HYP-` 뒤에 숫자 세 자리 이상을 붙여 논문 안에서 고유한 ID를 쓴다.

```sh
paper=papers/my-study
plan="$paper/evidence/plans/HYP-001"
python3 -B "$skill/scripts/plan.py" init "$paper" --id HYP-001 --kind experiment
```

생성된 `$plan/plan.json`에 질문(`question`), 기존 근거로 답할 수 없는 부분(`gap`), 분석 방법과 판단 기준(`analysis_plan`)을 쓴다. [계획 필드와 검토 절차](references/protocol.md)를 참고한다.

`research-integrations`로 원문과 `evidence/studies.csv`를 대조한다. `study_ids`에는 선택한 행의 `study_id`를 중복 없이 적는다. 해당 값이 없는 행은 `bibtex_key`를 쓴다. **빈 배열은 분석 시점의 근거표 전체를 선택한다.** 대상 문헌을 한정할 때는 ID를 명시한다. 계획을 잠가도 근거표는 변경될 수 있으므로 분석 전에 선택한 행과 판본을 다시 확인한다.

## 2. 설계와 분할을 검토한다

- 실험은 주 지표에서 어떤 관찰이 가설을 지지하거나 반박하는지, 언제 판단을 보류할지 정한다. 기준 방법과 비교 방법에 같은 평가 조건을 적용하고 방법별 예산과 총비용, 중단 조건을 확인한다.
- 사후 분석은 원본 기록에서 확인한 조건을 쓴다. 결과를 본 뒤 고른 방법과 지표를 밝히고 결론은 탐색적으로 해석한다. 새 검증 실험은 별도 ID로 설계한다.
- 두 유형 모두 실제 분할 명세에서 독립 단위를 확인하고 아래 검사를 수행한다. 문헌 조사는 이 검사를 건너뛰고 문헌 중복과 선정 기준을 검토한다.

```sh
python3 -B "$skill/scripts/plan.py" audit-split data/split.csv \
  --group-field group --split-field split
```

출력의 행·그룹·분할 수를 원본과 대조하고 `split_sha256`을 계획에 넣는다. 이 검사는 지정한 그룹 키가 여러 분할에 함께 나타나는지만 확인한다. 내용 중복, 시간 순서, 전처리와 평가 과정의 누출 위험도 [검토 절차](references/protocol.md)에 따라 별도로 확인한다. 중복이나 미해결 문제가 있으면 영향받는 비교와 근거를 보고하고 해당 실행을 보류한다.

## 3. 계획을 잠그고 다음 단계에 전달한다

```sh
python3 -B "$skill/scripts/plan.py" check "$plan"
python3 -B "$skill/scripts/plan.py" lock "$plan"
python3 -B "$skill/scripts/plan.py" check "$plan"
```

첫 `check`의 `draft`는 초안의 형식 검사를 통과했다는 뜻이다. 설계 검토와 필요한 합의를 마친 뒤 한 번만 `lock`한다. 마지막 `check`에서 `locked`와 계획 해시를 확인하고 경로, ID, 검토 결과와 남은 한계를 보고한다. 잠근 뒤 조건을 바꾸려면 새 ID를 만들고 이전 ID와 변경 이유를 남긴다.

계획만 요청받았다면 여기서 마친다. 다음 단계가 요청되면 잠긴 계획 디렉터리를 전달한다.

- `research-execution`에서 사용자가 지정한 로컬 명령은 `run.py start`로 시작하고 저장된 결과는 `run.py import`로 등록한다. `retrospective`는 기존 결과만 가져온다. `survey`는 실행 단계를 건너뛴다.
- `research-analysis`에서 실행 기록이나 선정 문헌을 분석한다. 두 스킬이 함께 설치된 경우 `python3 -B "$skill/../research-analysis/scripts/analyze.py" "$plan" --name analysis-1`을 쓴다.
