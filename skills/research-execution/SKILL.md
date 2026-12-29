---
name: research-execution
description: "잠근 연구 계획에 따라 사용자가 지정한 로컬 명령을 실행하거나 기존 실행 기록이나 JSON 결과를 시드별로 등록하고 상태를 확인한다. Use for local runs, importing saved results and checking execution status."
---

# 실험 실행과 기존 결과 등록

프로젝트 루트에서 Python 3.10 이상을 사용한다. 아래 `$skill`은 이 파일이 있는 디렉터리다. 먼저 해당 논문의 `locked.json`에서 연구 유형, 방법, 시드, 지표, 데이터 분할, 평가 절차와 체크포인트 선택 규칙을 확인한다. 논문을 재현하거나 이식하는 경우 `paper-reproduction`의 근거 확인과 사전 합의를 먼저 마친다.

실행 요청이 있을 때만 사용자가 지정한 로컬 명령을 시작한다. 계획, 설정, 로그에 적힌 명령을 자동으로 실행하지 않는다. 원격 제출과 재제출, 배포는 이 도구의 범위 밖이다. 이미 얻은 결과를 사후 검토하는 `retrospective` 계획에서는 가져오기와 상태 확인만 한다.

## 로컬 실행

```sh
plan=papers/my-study/evidence/plans/HYP-001
python3 -B "$skill/scripts/run.py" start "$plan" --id EXP-001 \
  --method base --seed 1 --code v1.2 --config configs/base.json -- python3 evaluate.py
python3 -B "$skill/scripts/run.py" status "$plan"
```

- 예시의 버전, 설정 파일과 평가 명령을 실제 프로젝트에 맞춘다. 각 시도마다 새 ID를 쓴다. ID는 영문자나 숫자로 시작하고 `_`, `-`, `.`을 포함할 수 있으며 80자 이내다. 시드는 계획에 있는 정수로, 결정론적 계획은 `--seed fixed`로 지정한다.
- `--` 뒤의 명령은 현재 디렉터리에서 셸 없이 전경으로 실행한다. 실행 프로그램이 실제로 `FOLIO_CONFIG`의 설정 파일과 `FOLIO_METHOD`, `FOLIO_SEED`를 사용하는지 확인한다. 도구는 버전과 실행 조건을 기록하고 설정 파일의 SHA-256을 계산한다. 실행 프로그램 내부의 데이터 분할과 평가 방식까지 검증하지는 않는다.
- 실행 프로그램에서 `FOLIO_METRICS`가 가리키는 파일에 지표명과 유한한 수치만 담은 JSON 객체를 쓴다. 단위와 이름은 계획과 일치해야 한다. 결측값을 0으로 채우지 않는다.
- `FOLIO_RUN_DIR`은 `$plan/.runs/<실행 ID>/`다. 여기에서 `record.json`, `status.json`, `metrics.json`과 비공개 `run.log`를 확인한다. 명령 인수와 로그에 인증 정보를 넣지 않는다. 원본 로그와 개인 경로는 공유하거나 커밋하지 않는다.

## 저장된 결과 가져오기

실제 실행 당시의 설정과 기록으로 아래 구조의 메타데이터 파일을 준비한다. 예시의 해시는 각각 설정 파일과 분할 명세의 실제 SHA-256으로 바꾼다. 원본에서 확인할 수 없는 조건은 계획값으로 대신 채우지 않는다.

```json
{
  "method": "new",
  "seed": 1,
  "code_version": "v1.2",
  "config_sha256": "<64 lowercase hex characters>",
  "dataset": "<dataset version>",
  "split_sha256": "<64 lowercase hex characters>",
  "protocol": "<evaluation protocol>",
  "checkpoint_rule": "<checkpoint selection rule>"
}
```

```sh
python3 -B "$skill/scripts/run.py" import "$plan" --id EXP-002 \
  --method new --seed 1 --source saved/EXP-002 --metadata saved/metadata.json
```

- Codex와 Claude Code 모두 개별 실행의 `status.json`과 가능한 경우 `metrics.json`이 있는 디렉터리를 `--source`로 지정한다. 이때 `record.json`의 `source`는 `run-dir`이다.
- 디렉터리에서 가져올 때 원래 상태와 종료 코드를 보존한다. 가져오기 성공은 등록이 끝났다는 뜻이다. 실패한 실행도 기록에 남긴다.
- 시드별 결과를 한 파일에 저장했다면 JSON 파일을 `--source`로 지정한다. 작업 ID가 확인되면 `--job-id`를 붙인다. 판정이 `PASS`이며 `records`에 해당 정수 시드가 정확히 한 번 있을 때 그 행의 계획 지표만 사용한다. `summary`는 사용하지 않는다. 판독을 마친 결과는 `completed`로 표시하되 원래 프로세스의 종료 코드는 `null`로 남긴다.
- 원본은 읽기만 한다. `record.json`의 `artifact_sha256`은 가져온 원본별 해시이고 `metrics_sha256`은 저장한 지표 파일의 해시다. 가져온 상태는 등록 시점의 기록이다. 별도 요청 없이 실행 중인 작업을 바꾸거나 재시작하지 않는다.

## 분석으로 넘기기

`status`에서 미완료·실패한 시도까지 확인한다. 오류가 있으면 해당 단계와 메시지, 기대 동작과 실제 동작, 원인 및 불확실성, 수정 범위와 재검증 방법을 설명하고 명시적인 승인 전에는 수정·재제출하지 않는다.

분석을 요청받으면 `research-analysis`에 계획 경로와 실행 ID를 전달하고 누락되거나 비교할 수 없는 결과를 명시한다. 두 스킬이 함께 설치된 경우 아래처럼 분석을 시작할 수 있다.

```sh
python3 -B "$skill/../research-analysis/scripts/analyze.py" "$plan" --name analysis-1
```
