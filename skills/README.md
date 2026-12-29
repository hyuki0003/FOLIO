# Folio 연구 스킬 사용 안내

**시작할 때** · [새 프로젝트](#새-프로젝트에서-바로-시작하기) · [기존 프로젝트에 설치](#기존-프로젝트에-설치하기) · [다른 연구자에게 전달하기](#다른-연구자에게-전달하기) · [단계별 사용법](#단계별-사용법) · [오프라인 검토실](#오프라인-검토실-만들기) · [독립 심사](#독립-심사와-재심)

**이 `skills/` 폴더 하나로 연구 준비부터 독립 심사까지 시작할 수 있습니다.** 선행연구로 질문을 좁히고, 새 실험을 수행하거나 이미 얻은 결과를 분석해 한 원고로 연결합니다. 서베이는 실험 없이 문헌만으로 진행할 수 있습니다.

| 할 일 | Codex에서 호출 | Claude Code에서 호출 | 주요 결과 |
|---|---|---|---|
| 연구 환경과 검토실 준비 | [`$research-setup`](research-setup/SKILL.md) | `/research-setup` | 스킬과 MCP 점검, `papers/`, 로컬 Folio Space |
| 문헌 검색과 근거 확인 | [`$research-integrations`](research-integrations/SKILL.md) | `/research-integrations` | 원문 위치, 비교 조건, 한계, BibTeX |
| 연구 설계와 검토 | [`$research-planning`](research-planning/SKILL.md) | `/research-planning` | 연구 질문, 가설·반증 조건, 분할 점검, 분석 계획과 해시 |
| 원문 기반 실험 재현·이식 | [`$paper-reproduction`](paper-reproduction/SKILL.md) | `/paper-reproduction` | 미명시 설정과 결정 기록, 실제 실행 결과의 출처 |
| 실행·상태 확인과 등록 | [`$research-execution`](research-execution/SKILL.md) | `/research-execution` | 실행 ID, 설정 버전, 상태·실패 기록, 시드별 원본 지표 |
| 분석과 근거 검증 | [`$research-analysis`](research-analysis/SKILL.md) | `/research-analysis` | 대응 차이, 비교 보류 사유, 문헌별 근거, 집필용 보고서 |
| 원고 작성·개정과 저자 답변 | [`$paper-writing`](paper-writing/SKILL.md) | `/paper-writing` | LaTeX, PDF, Overleaf용 ZIP, 수정 내용과 답변서 |
| 독립 심사와 재심 | [`$paper-review`](paper-review/SKILL.md) | `/paper-review` | R1~R4 보고서, 점수표, 판본과 수신 일시 |

## 새 프로젝트에서 바로 시작하기

터미널에서 **`skills/` 폴더가 보이는 상위 폴더**를 엽니다. Python 3.10 이상과 Node.js 24를 준비하고 아래 명령을 실행하세요. Claude Code에서는 `--client claude`를 사용합니다.

```sh
python3 -B skills/portable.py setup --client codex --with-mcp
```

스킬 8개의 `OK`, [MCP 등록 결과](#문헌-검색과-zotero-mcp)와 Folio Space의 로컬 주소를 확인하세요. 처음 설치하면 현재 폴더 바로 아래에 빈 `papers/`가 생기고 `review/index.local.html`에서 빈 검토실을 열 수 있습니다. 설정을 다시 실행해도 기존 원고와 등록 목록은 유지됩니다. MCP 등록을 생략하려면 `--with-mcp`를 빼세요. [단계별 준비물](#단계별-준비물)

### 새 논문을 시작할 때

논문 작업을 시작할 때만 같은 폴더에서 새 세션을 열고 다음처럼 요청하세요. `my-study`는 논문 ID입니다. 새 논문은 `papers/<논문 ID>/`에 각각 보관합니다. Claude Code에서는 아래 첫 단어를 `/research-setup`으로 바꿉니다.

```text
$research-setup my-study라는 새 논문을 시작해 줘.
논문 폴더와 검색 기록, 근거표를 준비해 줘.
기존 파일은 유지하고 외부 서비스에는 올리지 마.
```

직접 초기화할 때는 `python3 -B .agents/skills/research-setup/scripts/project.py init my-study`를 한 번 실행합니다. 같은 ID로 만들어 둔 폴더는 그대로 보존합니다. 위 대화에서 이미 만들었다면 바로 연구를 시작하세요.

## 기존 프로젝트에 설치하기

**`skills/` 폴더가 보이는 상위 폴더**에서 다음 중 하나를 실행합니다. `/path/to/project`는 이미 존재하는 대상 폴더입니다. 공백이 있는 경로도 따옴표 안에 넣으면 됩니다.

```sh
python3 -B skills/portable.py install "/path/to/project" --client codex
```

```sh
python3 -B skills/portable.py install "/path/to/project" --client claude
```

- [Codex 프로젝트 경로](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)는 `.agents/skills/`입니다. [Claude Code 프로젝트 경로](https://code.claude.com/docs/en/skills#choose-where-skills-load)는 `.claude/skills/`입니다. 설치 후 대상 프로젝트에서 새 세션을 엽니다.
- `--with-reader`를 추가하면 오프라인 HTML을 만드는 `review/` 파일도 복사합니다. `setup`에는 검토실 준비가 포함됩니다.
- `install`은 선택한 스킬과 검토실 파일만 복사합니다. 이 안내서와 설치 도구는 원래 `skills/` 폴더에 남습니다. 전역 설정, 훅, MCP 권한, 원격 저장소와 원고를 바꾸지 않습니다. 동일한 설치를 반복해도 같은 파일은 건너뜁니다. 다른 버전이나 불완전한 동명 스킬이 있으면 복사 전에 중단하고 충돌 경로를 표시합니다.
- 업데이트할 때에는 새로 받은 폴더의 파일과 프로젝트에 설치된 파일을 비교합니다. 개인 수정본은 보존하고 필요한 변경만 합칩니다. 이미 사용 중인 작업 폴더 전체를 다른 사람에게 전송하지 마세요.

### 기존 환경에 연구 기능 추가하기

이전 버전에서 환경 준비, 문헌 조사, 재현, 집필과 심사를 이미 쓰고 있다면 아래 세 스킬만 추가할 수 있습니다. 설치 경로를 대상 프로젝트에 맞게 바꿉니다. `--only`로 한 기능만 선택할 수도 있습니다.

```sh
for name in research-planning research-execution research-analysis; do
  python3 -B skills/portable.py install "/path/to/project" --client codex --only "$name"
done
```

기존 `research-setup`의 `check`는 이전 목록만 표시할 수 있습니다. 새 세션에서 세 스킬이 보이는지 확인하고, 최신 집필·심사 지침과 기존 사용자 설정은 필요한 부분만 병합하세요. 스킬마다 `SKILL.md`가 있는 폴더 전체를 유지합니다.

### 심사 스킬만 추가하기

집필을 마친 원고를 평가받거나 기존 프로젝트에 심사 기능만 추가하려면 다음 명령을 실행합니다. 다른 스킬의 파일은 그대로 유지됩니다.

```sh
python3 -B skills/portable.py install "/path/to/project" --client codex --only paper-review
```

Claude Code에서는 `--client claude`를 사용합니다. 설치 후 새 세션에서 `$paper-review` 또는 `/paper-review`로 호출합니다. 스킬 폴더를 직접 복사할 때는 [paper-review/](paper-review/) 전체를 프로젝트의 `.agents/skills/` 또는 `.claude/skills/` 아래에 넣으세요.

심사 자료를 준비하는 데에는 집필 스킬이 필요하지 않습니다. 원고 폴더에 `main.tex`, `references.bib`, 같은 판본의 `exports/preview.pdf`를 준비합니다. 별도 절, 그림이나 양식이 있으면 해당 파일과 그 파일을 포함한 `exports/source.zip`도 필요합니다. 저자 답변이나 개정을 함께 요청하려면 `paper-writing`도 사용할 수 있어야 합니다.

## 다른 연구자에게 전달하기

Folio를 복제한 폴더 또는 전달받은 `skills/`의 상위 폴더에서 다음 명령을 실행합니다. 출력할 폴더는 새 경로를 지정하세요. 기존 폴더에 섞어 쓰지 않습니다.

```sh
python3 -B skills/portable.py share ../folio-share/skills
```

생성된 **`../folio-share/skills/` 폴더만 전달**하세요. 받는 사람은 이 폴더의 `README.md`를 열고 [새 프로젝트에서 바로 시작하기](#새-프로젝트에서-바로-시작하기)를 따르면 됩니다. 별도 GitHub 권한이나 원본 저장소가 필요하지 않습니다.

```text
skills/
  README.md                 설치와 연구 진행 안내
  portable.py               설치 및 공유 도구
  research-setup/           환경 점검과 논문 폴더 생성
  research-integrations/    문헌 검색과 자료 관리
  research-planning/        연구 유형별 계획, 가설 검토와 분할 검사
  paper-reproduction/       실험 재현 절차
  research-execution/       로컬 명령 실행, 저장된 결과 등록과 상태 조회
  research-analysis/        시드별 비교, 문헌 대조와 근거 보고서
  paper-writing/            집필, 근거 점검, 개정과 저자 답변
  paper-review/             독립 심사, 점수 검증과 재심
  review/                   오프라인 검토실 생성 도구
```

[복사 목록](portable.py)에 지정된 파일만 들어갑니다. 작업 중 생긴 원고, 메모, 심사 이력, 검토실 원고 목록, 계정 설정은 제외됩니다. 직접 수정한 스킬이나 안내서 안에 개인 정보가 들어 있으면 공유 전에 제거하세요.

## 단계별 준비물

| 단계 | 필요한 환경 | 없어도 진행할 수 있는 일 |
|---|---|---|
| 설정과 기록 | Python 3.10 이상, 대화로 요청할 때는 Codex 또는 Claude Code | Python 도구는 표준 라이브러리만 사용합니다. |
| 설계와 결과 분석 | Python 3.10 이상, 실제 근거표 또는 실행 기록 | 분석 도구는 Python 표준 라이브러리를 사용합니다. |
| 새 실험 | 사용이 허용된 데이터, 연구 코드, 그 코드에 필요한 환경과 자원 | 이미 얻은 결과를 분석하거나 서베이를 작성할 수 있습니다. |
| 원문 확인 | 로컬 PDF는 Poppler의 `pdftotext`, 온라인 검색은 네트워크와 해당 서비스의 접근 권한 | 제공받은 텍스트와 결과 CSV로 근거표를 만들 수 있습니다. |
| 원고 출력 | 기본 양식은 pdfLaTeX와 BibTeX, 다른 양식은 해당 컴파일러 | 검증된 PDF와 소스가 있으면 `export.py --pdf`를 쓸 수 있습니다. |
| 오프라인 HTML 생성 | 로컬 Git 커밋, Poppler의 `pdftotext`와 `pdftocairo`, Node.js 24 | PDF와 심사 기록은 개별 파일로 읽을 수 있습니다. 완성된 HTML은 브라우저에서 엽니다. |
| 독립 심사 | 서로의 대화를 볼 수 없는 네 심사자 또는 세션 | 단독 점검과 심사 자료 준비가 가능합니다. |

## 문헌 검색과 Zotero MCP

`setup --with-mcp`는 선택한 앱의 **현재 프로젝트**에 [논문 검색 MCP](research-integrations/scripts/literature_mcp.py)와 [Zotero MCP](research-integrations/scripts/zotero_mcp.py)를 등록합니다. 각 서버에 도구 목록만 요청하므로 논문 검색이나 서재 접근 없이 `literature` 5개와 `zotero` 6개를 확인할 수 있습니다.

| 앱 | 프로젝트 설정 파일 | 앱에서 연결 확인 |
|---|---|---|
| [Codex](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) | `.codex/config.toml` | 신뢰한 프로젝트에서 `codex mcp list`로 등록을 확인하고 새 세션의 `/mcp`에서 두 서버의 도구를 확인합니다. |
| [Claude Code](https://code.claude.com/docs/en/mcp#project-scope) | `.mcp.json` | `claude mcp list`로 상태를 확인합니다. `Pending approval`이면 프로젝트에서 Claude Code를 열어 서버를 검토하고 승인한 뒤 `/mcp`를 확인합니다. |

**기존 설정이 있으면** 같은 이름의 서버는 유지하고 빠진 항목만 추가합니다. 기존 Codex 설정에 병합할 때는 Python 3.11 이상의 TOML 파서가 필요합니다. Python 3.10에서 등록이 보류되면 기존 파일을 보존한 채 Python 3.11 이상으로 같은 명령을 실행하세요. 전역 설정, 프로젝트 신뢰와 서버 승인 상태는 그대로 유지됩니다.

**앱에서 서버가 보이지 않으면** 프로젝트를 다시 열고 설정 파일에서 실행 경로를 확인하세요. 설치기는 현재 Python과 설치된 스크립트의 절대 경로를 기록합니다. 아래는 저장소 루트에서 실행할 때의 상대 경로입니다.

| 서버 | 표준 입출력 실행 명령 | 기능 |
|---|---|---|
| `literature` | `python3 -E -X utf8 -B skills/research-integrations/scripts/literature_mcp.py` | 논문 검색, 출판본 확인, 원문 읽기, 학회·저널 조회, URL 내용 확인 |
| `zotero` | `python3 -E -X utf8 -B skills/research-integrations/scripts/zotero_mcp.py serve` | 서재 검색, 항목·원문·컬렉션 조회, BibTeX 내보내기, 문헌 추가 |

**Zotero 서재 연결은 선택 사항입니다.** 데스크톱 앱에서 로컬 API를 켜고 `ZOTERO_LOCAL=1`을 설정하거나, 웹 서재의 `ZOTERO_USER_ID` 또는 `ZOTERO_GROUP_ID`와 필요한 권한의 `ZOTERO_API_KEY`를 앱 실행 환경에 설정하세요. 비밀 값은 대화나 저장소에 넣지 마세요.

Codex용 기본 설정은 Zotero 인증 변수를 `zotero` 서버에만 전달합니다. 서재에 색인된 원문은 `zotero_item`으로 첨부 파일 키를 확인한 뒤 `zotero_fulltext`로 읽을 수 있습니다. [문헌 도구 안내](research-integrations/SKILL.md)에 다른 환경 변수와 CLI 사용법이 있습니다. 기본 문헌 저장 경로는 `~/.local/share/folio-research/`입니다. 프로젝트마다 구분하려면 `FOLIO_RESEARCH_HOME`을 별도 개인 경로로 지정하세요.

**오프라인 사용 시 주의** · 문헌·Zotero 명령의 하위 명령 뒤에 `--help`를 붙이면 검색어로 처리될 수 있습니다. 예를 들어 `lit_search.py search --help`는 OpenAlex에 요청을 보냅니다. 사용법은 위 문헌 도구 안내에서 확인하세요. 로컬 점검에는 `project.py check`, `lit_search.py venues list`와 `lit_search.py read "file:/경로/논문.pdf"`를 사용합니다. 환경 점검은 실행 파일의 유무를 표시합니다. 버전은 `node --version` 등으로 확인하세요.

## 단계별 사용법

전체 과정을 한 번에 맡기거나 이전 세션에서 이어 갈 때는 [연구 진행과 인수인계](research-setup/references/workflow.md)를 참고하세요. 설치한 프로젝트의 `research-setup/references/workflow.md`에도 같은 안내와 오프라인 검토실 명령이 들어 있습니다. 아래는 단계별로 나눠 요청하는 예시입니다.

**문헌 조사**에서는 검색 조건과 결과를 분리합니다. 기본 문헌 검색기는 출판처 등급과 프리프린트 기준으로 후보를 거릅니다. 탐색 범위를 넓히거나 프리프린트를 포함하려면 요청에 명시하고 실제 검색 필터와 확인하지 못한 자료도 기록하세요.

```text
$research-integrations my-study에서 정한 연구 질문과 포함 기준에 맞춰 문헌을 선별해 줘.
제공한 PDF부터 읽고, 검색 범위와 제외 이유를 남겨 줘.
각 주장에 근거가 있는 표와 절을 연결하고 연구 간 비교가 어려운 조건을 표시해 줘.
```

`papers/my-study/evidence/search-log.md`에는 검색한 날짜·검색식·필터를, `studies.csv`에는 연구별 주장과 근거를 남깁니다. `references.bib`에는 확인한 서지 정보를 넣습니다. 로컬 PDF 한 편은 다음처럼 읽을 수 있습니다.

```sh
python3 -B .agents/skills/research-integrations/scripts/lit_search.py read "file:/path/to/paper.pdf" --max-chars 4000
```

**실험 재현이 필요한 경우**에는 설계를 확정하기 전에 원문과 공식 코드의 설정을 대조합니다. 서베이는 문헌 선정과 분석으로 이어집니다.

```text
$paper-reproduction my-study에서 첨부한 논문의 표 2를 재현할 계획이야.
논문·부록·공식 코드에서 확인한 설정과 미명시 항목을 구분해 줘.
아직 정하지 않은 조건은 적용하기 전에 근거와 선택지를 알려 줘.
```

설정 결정은 `evidence/decisions.md`에 기록하고, 확인한 원문 위치와 실행 ID를 연결합니다.

### 연구 유형별로 계획 세우기

문헌 조사는 연구 전반에서 사용합니다. 설계 전에 근거와 빈틈을 찾고, 분석 중에는 지표 정의와 조건을 대조하고, 집필 중에는 핵심 인용과 반례를 다시 확인합니다.

| 가진 자료 | `--kind` | 이어지는 단계 |
|---|---|---|
| 새로 검증할 가설 | `experiment` | 가설·예측·반증 조건, 비교 방법과 예산을 정하고 분할을 점검한 뒤 실행합니다. |
| 이미 얻은 결과 | `retrospective` | 이미 본 결과와 선택 기준을 명시하고 실행 기록을 가져오거나 기존 CSV를 분석합니다. |
| 문헌만으로 답할 질문 | `survey` | 범위, 검색과 선정·종합 기준을 정하고 문헌표만 분석합니다. |

```text
$research-planning my-study의 근거표에서 빠진 비교를 확인하고 연구 유형을 정해 줘.
가설과 그 가설이 틀렸다고 판단할 관찰을 구분하고, 미확정 조건을 알려 줘.
결과를 이미 본 경우에는 사후 분석으로 명시해 줘. 아직 실험을 시작하지 마.
```

새 실험을 설계할 때 아래 명령으로 계획 파일을 만듭니다. [계획 필드와 검토 절차](research-planning/references/protocol.md)에 따라 생성된 `plan.json`을 채웁니다. `audit-split`은 한 그룹이 여러 분할에 걸쳐 있는지 확인하고 식별자를 출력하지 않습니다. 원자료의 내용 중복, 미래 정보 사용과 전처리 누출은 별도로 확인합니다.

```sh
kit=.agents/skills
paper=papers/my-study
plan="$paper/evidence/plans/HYP-001"
python3 -B "$kit/research-planning/scripts/plan.py" init "$paper" --id HYP-001 --kind experiment
python3 -B "$kit/research-planning/scripts/plan.py" audit-split data/split.csv
```

질문과 근거, 분할 해시, 실제 평가 범위와 분석 계획을 확인하고 아래 명령을 사용합니다. `locked.json`에는 당시 조건, 해시와 UTC 시각이 남습니다. 이 파일은 로컬 기록입니다. 새 설계는 새 ID로 만들고 바뀐 이유를 남깁니다.

```sh
python3 -B "$kit/research-planning/scripts/plan.py" check "$plan"
python3 -B "$kit/research-planning/scripts/plan.py" lock "$plan"
```

### 실행과 결과 등록

```text
$research-execution my-study의 HYP-001과 제공한 코드·설정을 대조해 줘.
지정한 로컬 명령을 실행하고 실패한 시도를 포함해 상태와 결과를 실행 ID별로 남겨 줘.
기존 연구라면 원본을 유지하고 전달한 기록만 등록해 줘.
```

| 사용 중인 도구 | 연결 방법 |
|---|---|
| 자체 학습·평가 프로그램 | `run.py start` 뒤에 `--`와 실제 명령을 붙입니다. 프로그램에서 `FOLIO_CONFIG`, `FOLIO_METHOD`, `FOLIO_SEED`를 사용하고 `FOLIO_METRICS`에 계획한 지표를 기록합니다. |
| 기존 Codex 실험 추적 | 실행별 `status.json`과 해당 프로그램의 `metrics.json`이 있는 폴더를 `run.py import`로 읽습니다. |
| 시드별 결과 파일 | JSON 파일에서 `PASS`와 시드별 `records`를 확인해 `run.py import`로 읽습니다. |
| 다른 추적 도구의 결과표 | [실행별 CSV 형식](research-analysis/references/evidence.md)에 맞춘 후 `analyze.py --runs`로 직접 읽습니다. |

[실행 명령과 메타데이터](research-execution/SKILL.md)에서 실제 입력 예시를 확인하세요. 가져오기에는 당시의 코드 버전과 설정·분할 해시, 방법과 시드, 평가 조건이 필요합니다. 기록이 없으면 확인할 수 없는 조건을 보고합니다. 실험 추적 시스템이나 원격 실행 환경을 새로 설치하지 않습니다. 원격 제출·재시작은 해당 프로젝트에서 관리합니다.

### 분석에서 원고까지

```text
$research-analysis my-study의 HYP-001을 분석해 줘.
직접 수행한 결과, 재현한 결과, 문헌에 나온 수치를 구분하고 실패와 결측도 확인해 줘.
근거표에서 비교 가능한 범위와 한계를 정리하고 원고에 들어갈 주장별 출처를 남겨 줘.
```

```sh
python3 -B "$kit/research-analysis/scripts/analyze.py" "$plan" --name analysis-1
python3 -B "$kit/research-analysis/scripts/analyze.py" "$plan" --name analysis-1 --verify
```

`--runs` 또는 `--studies`를 사용했다면 생성할 때와 검증할 때 같은 입력을 지정합니다. 검증 명령은 현재 입력에서 산출물을 다시 계산합니다. 이전 보고서는 보존하고 추가 결과에는 `analysis-2`처럼 새 이름을 씁니다.

```text
papers/my-study/
  evidence/
    search-log.md, studies.csv         문헌 선정과 원문 근거
    plans/HYP-001/
      plan.json, locked.json           설계와 확정한 조건
      .runs/EXP-001/                   로컬 전용 실행 기록과 로그
      reports/analysis-1/
        report.md, manifest.json       분석 내용과 검증용 해시
        literature.csv                 문헌별 근거와 해석의 한계
        runs.csv, summary.csv          실행별 관측과 방법별 집계
        paired.csv                     시드별 짝, 차이와 보류 사유
  review-notes.md                      원고의 각 주장과 근거 ID 대조
  main.tex, references.bib             논문과 참고문헌
  exports/                             검토용 PDF와 편집 소스
  review1/round0/                      첫 심사 요청의 최초 판본과 평가
```

서베이에서는 실행 관련 파일을 만들지 않습니다. `.runs/`는 계획 폴더에서 Git 제외 대상으로 설정됩니다. 보고서의 입력값·경로·메타데이터도 공유 전에 확인하세요. [근거표와 비교 기준](research-analysis/references/evidence.md)에서 `RES-`와 `LIT-` 행을 원고에 연결하는 방법을 확인할 수 있습니다.

**집필과 수정**은 검증한 근거표와 결과를 바탕으로 진행합니다.

```text
$paper-writing my-study의 HYP-001, analysis-1과 원문 근거를 바탕으로 영어 원고를 작성해 줘.
서론은 문헌이 남긴 질문을 밝히고, 방법과 결과는 우리가 확인한 범위로 한정해 줘.
논의에서 이번 관찰과 문헌의 일치·차이, 반례와 대안 설명을 다뤄 줘.
원문과 맞지 않는 주장은 제외하고 확인하지 못한 내용은 review-notes.md에 남겨 줘.
표·그림·인용을 확인하고 PDF와 Overleaf용 ZIP을 만들어 줘. 심사는 나중에 요청할게.
```

기본 원고는 다음 명령으로도 검사하고 출력할 수 있습니다. Claude Code에만 설치했다면 `.agents/skills`를 `.claude/skills`로 바꿉니다.

```sh
paper=papers/my-study
skill=.agents/skills/paper-writing
python3 -B "$skill/scripts/lint_tex.py" "$paper/main.tex"
python3 -B "$skill/scripts/export.py" "$paper"
```

[빌드 안내](paper-writing/references/writing.md)에 따라 추가 그림이나 절은 `--include figures/model.pdf`처럼 지정합니다. 기존 출력물을 바꿀 때만 `--replace`를 사용합니다. `exports/preview.pdf`는 검토용 PDF이고 `exports/source.zip`은 Overleaf의 새 프로젝트로 가져올 소스입니다.

## 오프라인 검토실 만들기

브라우저에서 문장에 빨간 부분 지시를 넣고 문단을 드래그해 리뷰할 수 있습니다. 결과를 Markdown 또는 JSON으로 내보내 원고 작성자에게 전달합니다. **초기 설정은 한 번**, 원고 커밋 지정과 빌드는 새 판본을 만들 때마다 진행합니다.

1. `review/`가 있는 프로젝트에서 `my-study`의 원고와 `exports/preview.pdf`, `exports/source.zip`을 로컬 Git에 함께 커밋합니다. GitHub 링크를 사용할 경우 자신의 저장소에 같은 커밋이 있어야 합니다. HTML 생성 자체에는 원격 푸시가 필요하지 않습니다.
2. 첫 논문을 등록할 때 `review/catalog.json`을 다음처럼 채웁니다. `owner/repository`는 자신의 GitHub 저장소 이름으로 바꿉니다. 기존 카탈로그에는 `papers` 배열에 해당 항목만 추가하세요. `outline`에는 페이지별 제목을 적을 수 있습니다.

```json
{
  "repository": "owner/repository",
  "papers": [
    {"id": "my-study", "title": "My study", "name": "My study", "outline": []}
  ]
}
```

3. 다음 명령으로 현재 커밋에 고정하고 로컬 HTML을 만듭니다. 카탈로그에 등록된 원고가 모두 포함되므로 공유 범위가 다른 원고는 별도로 빌드합니다.

```sh
python3 -B review/pin.py my-study --ref HEAD --write
python3 -B review/build.py --out review/library.json
node review/assemble.mjs --html review/index.local.html
```

4. `review/index.local.html`을 열거나 새로고침합니다. **부분 지시**로 삽입점을 고르거나 문단을 드래그해 **리뷰 남기기**를 선택합니다. 저장한 뒤 **지시와 리뷰 → 내보내기**에서 Markdown 또는 JSON을 받습니다. 의견은 이 브라우저에 저장되므로 파일을 넘기기 전에 내보내세요.
5. 내보낸 파일을 대화에 첨부하고 “`$paper-writing my-study의 원문과 버전을 확인하고 첨부한 수정 지시를 반영해 줘. 수정 위치와 보류 사유를 알려 줘.`”라고 요청합니다. 수정본을 확인한 뒤 반영된 의견을 해당 브라우저에서 지웁니다.

## 독립 심사와 재심

```text
$paper-review my-study의 현재 PDF와 소스로 독립 심사만 진행해 줘.
R1부터 R4까지 맥락을 나누고 각 보고서와 점수, R1 수신 일시를 기록해 줘.
본문과 기존 심사 이력은 보존해 줘.
```

**평가만 요청하면 원고를 유지합니다.** R1은 분야 지식, R2는 방법과 근거, R3는 문체와 형식, R4는 기여와 논증을 검토합니다. 첫 평가가 끝난 뒤 개정과 재심을 따로 요청할 수 있습니다.

```text
$paper-writing my-study의 review1/round0 지적을 반영해 원고를 고쳐 줘.
review1/round1에 심사자별 답변과 종합 답변을 준비해 줘. 이번에는 개정까지만 진행해 줘.
```

```text
$paper-review my-study의 개정본과 답변서를 확인하고 review1/round1 재심을 진행해 줘.
각 심사자에게는 본인의 이전 보고서와 해당 답변만 추가로 전달해 줘.
```

- [심사 절차와 명령](paper-review/references/panel.md)에 따라 동일한 PDF와 소스를 나눠 주고 보고서 원본을 검증합니다. 심사 도구가 스스로 네 개의 판정을 생성하지 않습니다.
- `papers/my-study/review1/round0/`에는 최초 심사본과 보고서, 점검표와 수신 기록이 남습니다. 수신 시각은 R1 원본 보고서의 마지막 저장 시각을 한국 시간으로 표시합니다.
- 같은 요청의 재심은 `review1/round1/`에서 이어집니다. 네 명 모두 4점 이상이고 그중 두 명 이상이 5점인 라운드에서 반복 심사를 마칩니다. 이후 새 요청은 `review2/round0/`부터 시작합니다. 내부 검토 결과가 학회나 저널의 판정을 보장하지는 않습니다.

## 유지관리

Folio 저장소에서 스킬을 수정할 때는 이 폴더의 원본을 편집하세요. 저장소 루트의 `.agents/skills`는 이 폴더를 가리키는 심볼릭 링크입니다. 링크가 지원되지 않는 환경에서도 위 설치 명령으로 별도 프로젝트에 일반 파일을 복사할 수 있습니다.

새 리소스를 추가하면 [복사 목록](portable.py)도 갱신합니다. 오프라인 검토실은 저장소 루트의 `review/`에서 목록에 있는 파일만 `skills/review/`로 복사해 관리합니다. 저장소 루트에서 다음 명령으로 설치, 공유 범위, 검토실 파일 일치 여부와 심사 절차를 검사할 수 있습니다.

```sh
python3 -B -m unittest discover -s skills -p "test_*.py"
```
