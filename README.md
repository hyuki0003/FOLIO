<h1 align="center">
  <a href="#한-번에-설치하기"><img src="assets/banner.png" alt="FOLIO — For Our Logical Ideas &amp; Originality" width="100%"></a>
</h1>

<p align="center">
  <strong>Codex와 Claude Code를 위한 논문 작성 도구</strong>
</p>

<p align="center">
  <a href="#한-번에-설치하기">연구 준비</a> →
  <a href="#연구-진행하기">문헌 조사와 설계</a> →
  <a href="#실행과-분석">실행과 분석</a> →
  <a href="#원고-작성과-출력">집필</a> →
  <a href="#검토실에서-수정-요청하기">검토와 수정</a> →
  <a href="#독립-심사와-재심">독립 심사와 재심</a>
</p>

FOLIO는 **연구 스킬 8개, 논문 검색과 Zotero MCP, PDF 검토실**을 제공합니다. 선행연구가 남긴 질문에 내 연구가 어디까지 답하는지 한 편의 논문으로 정리하세요.

1. **Codex 또는 Claude Code**에 질문과 자료를 건네고 문헌 조사, 분석, 집필을 요청합니다.
2. **FOLIO 검토실**에서 내보낸 리뷰를 대화에 첨부해 원고 수정을 요청합니다.
3. **Git**으로 원고와 심사 이력을 관리하고, 최종 프로젝트는 **Overleaf**에서 공유합니다.

**[한 번에 설치](#한-번에-설치하기)** · [직접 설치](#첫-프로젝트-만들기) · [첫 대화](#첫-대화) · [전체 흐름도](#연구부터-심사까지) · [저널·학회 양식](#저널과-학회-양식-지원) · [스킬 가이드](skills/README.md)

## 한 번에 설치하기

**1. 저장소는 직접 복제하세요.** 터미널에서 한 번 실행합니다.

```sh
git clone https://github.com/hyuki0003/FOLIO.git
cd FOLIO
```

**2. 복제한 폴더를 Codex 또는 Claude Code에서 열고 아래 문단을 그대로 붙여 넣으세요.**

```text
README의 ‘첫 프로젝트 만들기’에 따라 지금 사용 중인 앱에 맞게 FOLIO를 설정해 줘.
현재 폴더 바로 아래에 papers/를 만들고 연구 스킬 8개를 설치·점검해 줘.
논문 검색과 Zotero MCP를 이 프로젝트에만 등록해 줘.
두 서버의 연결 상태를 확인하고 내가 해야 할 승인이나 인증 절차를 알려 줘.
논문이 없어도 로컬 Folio Space가 열리는지 확인하고 링크를 알려 줘.
기존 파일과 설정은 보존하고 새 논문을 만들거나 연구를 시작하지 마.
```

**설치는 여기서 끝납니다.** 처음에는 `papers/`가 비어 있고, 안내받은 링크를 열면 **Folio Space**에 등록된 원고가 없다고 표시됩니다. 앱에서 프로젝트 신뢰나 서버 승인을 요청하면 내용을 확인하세요. Zotero 서재는 사용할 때 본인 계정으로 연결하면 됩니다. 논문을 시작할 때만 [첫 대화](#첫-대화)로 넘어가세요.

## 첫 프로젝트 만들기

위 요청으로 설정을 마쳤다면 이 단계는 건너뛰세요. 직접 설치할 때는 Python 3.10 이상과 Node.js 24를 준비하고, 복제한 저장소 루트에서 사용 중인 앱의 명령을 실행하세요. 두 앱을 함께 쓴다면 같은 폴더에서 각 명령을 한 번씩 실행하세요.

### Codex

```sh
python3 -B skills/portable.py setup --client codex --with-mcp
```

### Claude Code

```sh
python3 -B skills/portable.py setup --client claude --with-mcp
```

**두 앱은 `skills/`의 연구 스킬 8개와 `papers/`, Folio Space를 공유합니다.** 예를 들어 Codex에서 문헌 조사를 마친 뒤 Claude Code에서 같은 논문 ID로 집필을 이어갈 수 있습니다. [앱별 호출 방법](skills/README.md)

설치 결과에서 연구 스킬 8개의 `OK`, 논문 검색 도구 5개, Zotero 도구 6개와 Folio Space 주소(`review/index.local.html`)를 확인하세요. 앱에서 서버가 보이지 않으면 [MCP 연결 확인과 계정 설정](skills/README.md#문헌-검색과-zotero-mcp)을 참고하세요.

MCP 등록을 건너뛰려면 `--with-mcp`를 빼세요. [PDF 출력 등에 필요한 도구](skills/README.md#단계별-준비물)는 해당 기능을 쓸 때 준비해도 됩니다.

<details>
<summary><strong>기존 프로젝트에 연구 스킬만 추가하기</strong></summary>

기존 프로젝트의 경로를 지정해 필요한 스킬만 설치할 수 있습니다. 아래에서 사용하는 앱의 명령을 골라 독립 심사 스킬을 추가하세요.

```sh
python3 -B skills/portable.py install /path/to/project --client codex --only paper-review
```

```sh
python3 -B skills/portable.py install /path/to/project --client claude --only paper-review
```

전체 스킬이 필요하면 `--only paper-review`를 빼고, 오프라인 검토실 파일도 필요하면 `--with-reader`를 추가하세요. 설치기는 같은 파일을 건너뛰고 내용이 다른 파일은 덮어쓰지 않습니다. [설치 옵션 보기](skills/README.md#기존-프로젝트에-설치하기)

</details>

## 첫 대화

**새 논문을 시작할 때** 저장소 루트에서 새 세션을 열고 논문 ID와 연구 질문을 알려 주세요. 논문마다 `papers/` 아래에 독립된 하위 폴더가 생깁니다. 예를 들어 `my-study`와 `second-study`는 다음처럼 나뉩니다.

```text
papers/
├── my-study/
└── second-study/
```

ID는 영문 소문자와 숫자를 쓰고 단어를 하이픈으로 구분하세요. 아래 요청문은 두 앱에서 그대로 쓸 수 있습니다. 스킬을 직접 호출하려면 Codex에서는 `$research-setup`, Claude Code에서는 `/research-setup`을 입력하세요. [스킬별 호출 방법](skills/README.md)

```text
research-setup 스킬로 my-study라는 새 논문을 시작해 줘.
총 학습 시간이 같다면 나눠서 공부한 사람이 한 번에 공부한 사람보다
일주일 뒤에 더 많이 기억할까?
첨부한 논문에서 총 학습 시간과 기억력 측정 시점을 대조해 줘.
먼저 어떤 논문을 함께 비교할 수 있는지와 그 근거를 표로 보여 줘.
연구 질문과 표는 논문 폴더에 남기고, 아직 본문은 쓰지 마.
```

**다음 대화에서 이어가기** · 앱을 바꾸더라도 같은 폴더와 ID로 [연구 기록](skills/research-setup/references/workflow.md)을 읽고 이어서 작업할 수 있습니다.

```text
research-setup 스킬로 my-study의 README.md와 review-notes.md를 읽고,
지난번에 비교를 보류한 논문부터 다시 확인해 줘.
```

## 지금 가진 자료로 시작하기

필요한 단계부터 시작하세요. 작업 폴더에서 대화를 열고 **논문 ID, 가진 자료, 어디까지 진행할지**를 적습니다. 아래 예시의 논문 ID는 `my-study`입니다.

| 지금 가진 것 | 대화창에 보낼 요청 예시 |
|---|---|
| [논문 몇 편](#연구-진행하기) | my-study에 첨부한 논문들의 공통 질문과 아직 검증하지 않은 가정을 표로 정리해 줘. |
| [실험 가설](#실행과-분석) | my-study의 가설을 반박할 수 있는 실험을 설계해 줘. 비교군과 평가 기준부터 보여 줘. |
| [결과 CSV](#실행과-분석) | my-study의 기존 결과를 선행연구와 대조해 줘. 직접 비교하기 어려운 값은 구분해 줘. |
| [분석 보고서](#원고-작성과-출력) | my-study의 근거표와 보고서로 영문 초안을 쓰고 첨부한 학회 양식으로 PDF를 만들어 줘. |
| [원고와 투고 템플릿](#저널과-학회-양식-지원) | my-study를 첨부한 저널 양식에 맞춰 줘. 본문과 수치는 유지하고 PDF와 Overleaf용 ZIP을 만들어 줘. |
| [검토할 초안](#검토실에서-수정-요청하기) | my-study의 최신 PDF와 소스로 오프라인 검토실을 만들어 줘. |
| [심사용 원고](#독립-심사와-재심) | my-study의 현재 판본을 네 명이 독립 심사해 줘. 원고는 그대로 두고 보고서만 남겨 줘. |

## 연구 진행하기

먼저 `research-integrations`로 각 주장을 뒷받침하는 원문 절과 표를 찾습니다. `research-planning`으로 [연구 계획](skills/research-planning/references/protocol.md)을 세우고, 연구자가 비교 조건과 분석 방법을 검토한 뒤 확정합니다.

예를 들어 한 연구는 학습 직후, 다른 연구는 일주일 뒤에 기억력을 측정했다면 두 점수를 같은 결과로 묶기 어렵습니다. **측정 시점을 선정 기준에 포함하면** 어떤 연구를 왜 결과표에서 제외했는지 본문에서도 설명할 수 있습니다.

### 연구부터 심사까지

아래는 독립 심사까지 진행하는 예입니다. 서베이는 실험을 건너뛰고, 이미 결과가 있다면 기존 기록을 분석합니다. 검토실에서 원고를 고친 뒤 독립 심사가 필요할 때만 별도로 요청하세요.

```mermaid
flowchart TD
    Q["연구 질문과 선행연구"] --> P["연구 계획 확정"]
    P -->|서베이| S["문헌 선별"]
    P -->|사후 분석| R["기존 결과 등록"]
    P -->|새 실험| E["실험 실행"]
    S --> A["근거 대조와 분석"]
    R --> A
    E --> A
    A --> W["원고 작성과 PDF 출력"]
    W --> V["검토실에서 읽기"]
    V -->|수정 요청| W
    V -->|심사 요청| I["독립 심사"]
    I -->|개정 요청| C["개정본과 저자 답변"]
    C -->|재심 요청| I
    I -->|심사 종료| F["최종 PDF와 소스 ZIP"]
```

### 실행과 분석

| 연구 유형 | 연구자가 정할 내용 | 분석에 넘길 자료 |
|---|---|---|
| 서베이 · `survey` | 검색 범위와 문헌 선정 기준 | 실험을 생략하고 문헌별 주장, 원문 위치와 한계를 정리한 근거표를 사용합니다. |
| 사후 분석 · `retrospective` | 이미 확인한 결과와 선택 기준 | 실험을 다시 돌리지 않고 기존 실행 기록을 가져오거나 [실행별 CSV](skills/research-analysis/references/evidence.md)를 사용합니다. |
| 새 실험 · `experiment` | 가설, 반증 조건, 비교군과 예산 | 확정한 계획에 따라 요청한 명령을 실행하고 성공과 실패를 포함한 실행 기록을 남깁니다. |

`research-execution`은 기존 실행 기록을 가져오거나 새 실험을 수행합니다. 세 유형 모두 `research-analysis`로 근거를 대조합니다. **문헌에서 가져온 값은 원문 표에, 직접 측정한 값은 실행 ID에** 연결합니다. 비교표와 분석 보고서를 확인하면 [원고 작성](#원고-작성과-출력)으로 넘어갑니다.

<details>
<summary><strong>문헌 조사부터 분석까지 단계별 요청문 보기</strong></summary>

**문헌 조사**

```text
research-integrations 스킬로 my-study의 질문에 맞는 문헌을 선별해 줘.
포함한 논문은 주장별로 원문 위치를 적고, 제외한 논문은 이유를 기록해 줘.
```

**논문을 재현할 때**

```text
paper-reproduction 스킬로 원문과 공식 코드의 실험 조건을 대조해 줘.
논문에 없거나 서로 다른 설정은 적용 전에 선택지와 영향을 알려 줘.
```

**계획 수립**

```text
research-planning 스킬로 my-study의 연구 질문과 자료에 맞는 계획을 작성해 줘.
비교 기준과 분석 방법을 정리하고, 내가 검토한 뒤 계획을 확정해 줘.
```

**실험을 실행하거나 기존 기록을 가져올 때**

```text
research-execution 스킬로 확정한 계획과 설정을 대조해 줘.
새 실험은 내가 지정한 명령만 실행하고, 이미 수행한 실험은 원본 기록을 가져와 줘.
실패한 시도도 실행 ID별로 남겨 줘.
```

**결과 분석**

```text
research-analysis 스킬로 my-study의 확정된 계획에 따라 문헌과 자체 결과를 대조해 줘.
조건이 달라 직접 비교할 수 없는 값은 구분하고 각 주장의 근거와 한계를 기록해 줘.
```

</details>

<details>
<summary><strong>단계별로 어떤 파일이 남나요?</strong></summary>

아래 경로는 `papers/my-study/`를 기준으로 합니다. 실행과 심사 기록은 해당 단계를 진행할 때 생깁니다.

| 파일 또는 폴더 | 확인할 내용 |
|---|---|
| `README.md` | 연구 질문, 범위, 계획과 심사 이력 |
| `evidence/search-log.md`, `evidence/studies.csv` | 검색식, 선정 기준, 문헌별 주장과 출처 |
| `evidence/plans/HYP-001/locked.json` | 확정한 분석 조건과 시점 |
| `evidence/plans/HYP-001/.runs/` | 실행 ID별 상태, 설정과 측정값 |
| `evidence/plans/HYP-001/reports/analysis-1/` | 분석 보고서, 비교표, 검증용 해시 |
| `review-notes.md` | 주장별 근거, 보류한 판단과 다음 작업 |
| `main.tex`, `references.bib` | 편집할 원고와 참고문헌 |
| `exports/` | 검토용 PDF와 Overleaf용 소스 |
| `review1/round0/` | 최초 심사 판본과 심사자별 보고서 |

[실험 기록 가져오기](skills/research-execution/SKILL.md) · [결과표와 비교 기준](skills/research-analysis/references/evidence.md) · [분석 보고서 검증](skills/README.md#분석에서-원고까지)

</details>

## 원고 작성과 출력

연구 질문, 문헌 근거표와 분석 보고서를 같은 논문 폴더에 두고 `paper-writing`에 집필을 요청합니다. 투고할 저널이나 학회의 템플릿과 작성 지침이 있으면 함께 첨부하세요.

```text
paper-writing 스킬로 my-study의 근거표와 분석 보고서로 영문 원고를 작성해 줘.
서론에 선행연구가 남긴 질문을 밝히고, 결과에서 그 질문에 답해 줘.
학습 직후와 일주일 뒤의 점수를 나눠 표로 만들고 각 수치에 출처를 달아 줘.
자체 실험이 있으면 문헌값과 구분하고, 근거가 부족한 주장은 review-notes.md에 남겨 줘.
검토용 PDF와 Overleaf용 소스 ZIP도 만들어 줘.
```

출력물은 `papers/my-study/exports/`에 있습니다. **`preview.pdf`**로 페이지와 인용을 확인하고 **`source.zip`**을 Overleaf의 새 프로젝트로 가져올 수 있습니다. GitHub에 커밋해도 기존 Overleaf 프로젝트가 자동으로 갱신되지는 않습니다. [기존 프로젝트에 반영하는 방법](tools/README.md)을 참고하세요.

직접 출력하려면 저장소 루트에서 실행하세요. 기본 빌드에는 pdfLaTeX가 필요하며, 인용 처리에 BibTeX를 사용합니다.

```sh
python3 -B skills/paper-writing/scripts/export.py papers/my-study
```

그림이나 별도 절은 `--include`로 추가합니다. 기존 출력물을 교체할 때는 판본을 확인하고 `--replace`를 붙이세요. [빌드 옵션 보기](skills/paper-writing/references/writing.md)

### 저널과 학회 양식 지원

**Codex 또는 Claude Code**에 저널이나 학회의 LaTeX 템플릿과 작성 지침을 첨부하세요. 원하는 양식으로 새 원고를 쓰거나 기존 원고의 형식을 바꾸고, 검토용 PDF와 Overleaf용 소스 ZIP을 받을 수 있습니다. (~~이것도 AI한테 부탁하면 됩니다.~~)

Folio가 만든 원고를 확인해보세요 (각각 *IEEE Transactions on Signal Processing*과 Elsevier의 *Signal Processing* 양식). 원하는 저널에 제출하지 못하는 경우가 있잖아요?

| IEEE · 2단 | Elsevier · 1단 |
|:---:|:---:|
| [![IEEE Transactions on Signal Processing 예시 첫 페이지](examples/ieee-tsp/exports/first-page.png)](examples/ieee-tsp/exports/preview.pdf) | [![Elsevier Signal Processing 예시 첫 페이지](examples/elsevier-sp/exports/first-page.png)](examples/elsevier-sp/exports/preview.pdf) |
| [PDF 1쪽](examples/ieee-tsp/exports/preview.pdf) · [ZIP](examples/ieee-tsp/exports/source.zip?raw=true) | [PDF 4쪽](examples/elsevier-sp/exports/preview.pdf) · [ZIP](examples/elsevier-sp/exports/source.zip?raw=true) |

[Overleaf에서 예시 열기](examples/) · [도구별 요청문 보기](examples/README.md#내-원고에-적용하기)

## 검토실에서 수정 요청하기

설치할 때 만든 **Folio Space**에서 등록한 원고를 검토합니다. 의견은 **해당 브라우저에만 저장됩니다.** 내보낸 의견을 대화에 첨부해 수정을 요청하세요.

### 검토실 만들기

**첫 원고를 준비한 뒤** “`my-study`를 Folio Space에 등록하고 검토실을 열어 줘”라고 요청하세요. 직접 등록하려면 Git, Poppler, Node.js 24를 준비하세요.

1. [개인 작업 저장소에 원고와 출력물을 함께 커밋](review/README.md#첫-원고-등록하기)합니다. PDF와 ZIP을 이미 만들었다면 출력 단계는 건너뛰세요.
2. `review/catalog.json`에 본인의 저장소와 원고를 등록합니다. 기존 목록이 있으면 `papers`에 새 항목만 추가하세요.

<details>
<summary><strong>첫 원고의 review/catalog.json 예시</strong></summary>

로컬에서만 검토할 때는 `owner/repository`를 그대로 두어도 됩니다. GitHub 링크를 사용하려면 본인의 저장소 이름으로 바꾸고 해당 저장소에 같은 커밋을 올리세요. [목록 작성과 판본 관리](skills/README.md#오프라인-검토실-만들기)

```json
{
  "repository": "owner/repository",
  "papers": [
    {"id": "my-study", "title": "My study", "name": "My study", "outline": []}
  ]
}
```

</details>

저장소 루트에서 다음 세 명령으로 Folio Space를 갱신하세요.

```sh
python3 -B review/pin.py my-study --ref HEAD --write
python3 -B review/build.py --out review/library.json
node review/assemble.mjs --html review/index.local.html
```

### 의견을 표시하고 개정본 받기

브라우저에서 `review/index.local.html`을 열거나 기존 탭을 새로고침하세요. 수정 범위에 맞춰 의견을 남기세요.

| 수정 범위 | 검토실에서 할 일 | 예시 |
|---|---|---|
| 단어·인용·표 | **부분 지시** 또는 `[` 키를 누르고 글자 사이를 선택합니다. 빨간 대괄호는 자동으로 붙습니다. | `[일주일 뒤 점수의 출처 추가]` |
| 문단·논리 흐름 | 문단을 드래그하고 **리뷰 남기기**를 누릅니다. | “측정 시점이 다른 두 연구를 한 문단에서 직접 비교한 이유를 설명해 줘.” |
| 그림의 특정 지점 | **위치 지정**을 누르고 그림 위의 지점을 선택합니다. | “세로축에 단위를 표시해 줘.” |

각 항목에서 **로컬 저장**을 누르세요. **지시와 리뷰 → 내보내기**에서 Markdown 또는 JSON을 저장해 대화에 첨부하세요. **내용 복사**로 요청을 바로 붙여 넣어도 됩니다.

```text
paper-writing 스킬로 첨부한 리뷰의 원고 버전과 인용문을 my-study의 현재 원문과 대조해 줘.
위치를 확인한 요청만 반영하고, 바뀐 문장과 보류한 이유를 정리해 줘.
PDF와 소스 ZIP을 다시 만들고 개정본을 검토할 수 있게 해 줘.
```

원고와 새 PDF·ZIP을 함께 커밋하고 [검토실 만들기](#검토실-만들기)의 세 명령을 다시 실행합니다. 새 HTML을 열어 수정본을 확인한 뒤, 의견을 남긴 브라우저에서 반영된 항목만 삭제하세요.

## 독립 심사와 재심

**`paper-review`는 평가를, `paper-writing`은 개정과 저자 답변을 담당합니다.** 심사만 요청하면 원고를 유지합니다. 검토실에서 직접 남긴 의견과 독립 심사 기록은 따로 관리합니다.

같은 판본의 [PDF와 원고 소스](skills/README.md#심사-스킬만-추가하기)를 준비하세요. 심사에는 서로의 대화를 볼 수 없는 네 명의 심사자 또는 네 개의 독립 세션이 필요합니다. R1은 분야 지식, R2는 연구 방법과 근거, R3는 문체와 형식, R4는 기여와 논증을 검토합니다.

```text
paper-review 스킬로 my-study의 현재 PDF와 소스로 독립 심사 1회를 진행해 줘.
원고는 그대로 두고 R1부터 R4까지의 보고서와 최초 R1 수신 시각을 기록해 줘.
```

| 진행할 일 | 사용할 스킬 | 기록 위치 |
|---|---|---|
| 최초 심사 | `paper-review` | `review1/round0/` |
| 개정 원고와 답변서 준비 | `paper-writing` | `review1/round1/`에 답변 준비 |
| 개정본 재심 | `paper-review` | `review1/round1/`에 재심 기록 |
| 다음 독립 심사 요청 | `paper-review` | `review2/round0/` |

수신 시각은 각 라운드에서 R1 원본 보고서의 마지막 저장 시각을 한국 시간으로 기록합니다. 지적을 확인한 뒤 다음과 같이 **같은 심사의 재심**을 요청할 수 있습니다.

```text
paper-writing 스킬로 my-study의 review1/round0 의견을 검토하고 개정본과 심사자별 답변을 준비해 줘.
변경한 위치와 근거, 반영하지 못한 이유를 알려 줘.
```

```text
paper-review 스킬로 확인한 개정본과 답변서로 review1/round1 재심을 진행해 줘.
각 심사자가 자신의 이전 지적과 답변을 대조하고 남은 쟁점을 기록해 줘.
```

개정을 마치면 최종 PDF, 소스 ZIP과 저자 답변서가 같은 판본을 가리키는지 확인하세요. [심사 절차와 판정 기준](skills/paper-review/references/panel.md) · [개정과 재심 요청문](skills/README.md#독립-심사와-재심)

## 라이선스

FOLIO는 [MIT 라이선스](LICENSE)로 배포합니다.
