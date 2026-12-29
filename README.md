<p align="center">
  <a href="#첫-프로젝트-만들기"><img src="assets/banner.png" alt="FOLIO" width="100%"></a>
</p>

<h1 align="center">FOLIO</h1>

<p align="center">
  <strong>For Our Logical Ideas &amp; Originality</strong><br>
  Codex와 Claude Code를 위한 논문 작성 도구
</p>

<p align="center">
  <a href="#첫-프로젝트-만들기">빠른 시작</a> ·
  <a href="#연구-진행하기">연구</a> ·
  <a href="#원고-작성과-출력">집필</a> ·
  <a href="#검토실에서-수정-요청하기">검토실</a> ·
  <a href="#독립-심사와-재심">심사</a> ·
  <a href="skills/README.md">가이드</a>
</p>

**문헌 조사부터 집필과 독립 심사까지** 필요한 스킬을 골라 쓰세요. FOLIO는 인용한 수치를 원문 표에, 직접 측정한 값을 실험 기록에 연결합니다. 브라우저에서 수정할 문장을 짚어 작성자에게 전달할 수도 있습니다.

## 첫 프로젝트 만들기

**Git과 Python 3.10 이상**을 준비하세요. Codex와 Claude Code 중 하나를 골라 터미널에서 실행합니다. `my-study`는 원하는 논문 ID로 바꿔도 됩니다.

### Codex

```sh
git clone https://github.com/hyuki0003/FOLIO.git
mkdir my-research
python3 -B FOLIO/skills/portable.py install my-research --client codex --with-reader
cd my-research
python3 -B .agents/skills/research-setup/scripts/project.py check
python3 -B .agents/skills/research-setup/scripts/project.py init my-study
```

<details>
<summary><strong>Claude Code로 시작하기</strong></summary>

```sh
git clone https://github.com/hyuki0003/FOLIO.git
mkdir my-research
python3 -B FOLIO/skills/portable.py install my-research --client claude --with-reader
cd my-research
python3 -B .claude/skills/research-setup/scripts/project.py check
python3 -B .claude/skills/research-setup/scripts/project.py init my-study
```

이후 터미널 명령의 `.agents/skills`는 `.claude/skills`로, 대화에서 `$research-setup`처럼 표시한 스킬은 `/research-setup`으로 바꿔 사용하세요.

</details>

<details>
<summary><strong>기존 프로젝트에 추가하거나 심사 기능만 설치하기</strong></summary>

이미 복제한 `FOLIO/`의 상위 폴더에서 실행하세요. `my-research`는 기존 프로젝트 경로로 바꿉니다. 아래 명령은 Codex에 심사 스킬만 추가합니다.

```sh
python3 -B FOLIO/skills/portable.py install my-research --client codex --only paper-review
```

전체 스킬이 필요하면 `--only paper-review`를 빼고, 오프라인 검토실도 필요하면 `--with-reader`를 추가하세요. 설치기는 같은 파일을 건너뛰고, 내용이 다른 파일이 있으면 복사 전에 해당 경로를 알려 줍니다. [설치 옵션 보기](skills/README.md#기존-프로젝트에-설치하기)

</details>

전체 설치가 끝나면 `check`에서 스킬 8개에 `OK`가 표시됩니다. `FOLIO/`에는 배포 도구가, 그 옆 `my-research/papers/my-study/`에는 빈 근거표와 기본 LaTeX 원고가 생깁니다. PDF 출력과 검토실에 쓰는 [추가 도구](skills/README.md#단계별-준비물)는 해당 단계에서 준비해도 됩니다.

### 첫 대화

`my-research/`에서 Codex 또는 Claude Code의 새 세션을 여세요. `papers/my-study/README.md`에 연구 질문을 한 문장으로 적고 아래 요청을 **채팅창**에 붙여 넣으세요. 논문이나 결과표가 있다면 사용 중인 서비스에 공유해도 되는 자료만 첨부하세요.

```text
$research-setup my-study의 연구 질문과 첨부 자료를 읽어 줘.
선행연구에서 확인된 내용, 내가 얻은 결과, 아직 근거가 없는 주장을 구분해 줘.
지금 답할 수 있는 질문과 추가로 확인할 자료를 논문 폴더에 정리해 줘.
```

두 번째 논문은 새 ID로 `init`을 한 번 더 실행하세요. 이미 만든 논문은 같은 폴더에서 [이전 작업을 이어갈 수 있습니다](skills/research-setup/references/workflow.md).

## 연구 진행하기

`research-integrations`로 선행연구를 확인한 뒤, `research-planning`에서 질문에 맞는 [연구 계획](skills/research-planning/references/protocol.md)을 세웁니다. 세 유형 모두 계획을 확정한 뒤 `research-analysis`로 근거를 대조합니다.

| 연구 유형 | 계획에서 정할 내용 | 분석에 사용할 자료 |
|---|---|---|
| 서베이 · `survey` | 검색 범위와 문헌 선정 기준 | 문헌별 주장, 원문 위치와 한계 |
| 사후 분석 · `retrospective` | 이미 확인한 결과와 선택 기준 | 기존 실행 기록 또는 결과 CSV |
| 새 실험 · `experiment` | 가설, 반증 조건, 비교군과 예산 | 계획에 따라 새로 실행한 결과 |

<details>
<summary><strong>문헌 조사부터 분석까지 단계별 요청문 보기</strong></summary>

**문헌 조사**

```text
$research-integrations my-study의 질문에 맞는 문헌을 선별해 줘.
포함한 논문은 주장별로 원문 위치를 적고, 제외한 논문은 이유를 기록해 줘.
```

**논문을 재현할 때**

```text
$paper-reproduction 원문과 공식 코드의 실험 조건을 대조해 줘.
논문에 없거나 서로 다른 설정은 적용 전에 선택지와 영향을 알려 줘.
```

**계획 수립**

```text
$research-planning my-study의 연구 질문과 자료에 맞는 계획을 작성해 줘.
비교 기준과 분석 방법을 정리하고, 내가 검토한 뒤 계획을 확정해 줘.
```

**실험을 실행하거나 기존 기록을 가져올 때**

```text
$research-execution 확정한 계획과 설정을 대조해 줘.
새 실험은 내가 지정한 명령만 실행하고, 이미 수행한 실험은 원본 기록을 가져와 줘.
실패한 시도도 실행 ID별로 남겨 줘.
```

**결과 분석**

```text
$research-analysis my-study의 확정된 계획에 따라 문헌과 자체 결과를 대조해 줘.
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

문헌표와 분석 결과를 확인한 뒤 `paper-writing`에 집필을 요청합니다. 투고할 학회의 양식이 있으면 함께 첨부하세요.

```text
$paper-writing my-study의 근거표와 분석 보고서로 영문 원고를 작성해 줘.
서론에서 선행연구가 남긴 질문을 밝히고, 결과에서 문헌값과 자체 측정값을 구분해 줘.
각 수치의 출처를 대조하고, 근거가 부족한 문장은 review-notes.md에 남겨 줘.
```

기본 원고를 직접 출력하려면 `my-research/`에서 실행하세요. 기본 빌드에는 pdfLaTeX가 필요하며, 인용 처리에 BibTeX를 사용합니다.

```sh
python3 -B .agents/skills/paper-writing/scripts/export.py papers/my-study
```

- `papers/my-study/exports/preview.pdf`를 열어 페이지와 인용을 확인하세요.
- `papers/my-study/exports/source.zip`을 Overleaf의 새 프로젝트로 가져오세요. 기존 프로젝트로 전송하려면 [Overleaf 연동 안내](tools/README.md)를 참고하세요.
- 그림이나 별도 절은 `--include`로 추가합니다. 기존 출력물을 교체할 때는 판본을 확인하고 `--replace`를 붙이세요. [빌드 옵션 보기](skills/paper-writing/references/writing.md)

## 검토실에서 수정 요청하기

Git, Poppler, Node.js 24가 필요합니다. `my-research/`에서 [원고와 출력물을 함께 커밋](review/README.md#첫-원고-등록하기)하세요. 위에서 PDF와 ZIP을 만들었다면 등록 안내의 출력 단계는 건너뛰세요.

[카탈로그 작성 형식](skills/README.md#오프라인-검토실-만들기)에 맞춰 `review/catalog.json`에 본인의 저장소와 원고를 등록하고 아래 명령을 실행하세요.

```sh
python3 -B review/pin.py my-study --ref HEAD --write
python3 -B review/build.py --out review/library.json
node review/assemble.mjs --html papers/my-study/exports/review.html
```

1. 브라우저에서 `papers/my-study/exports/review.html`을 엽니다.
2. **부분 지시**를 누르고 글자 사이를 선택하면 빨간 대괄호에 요청을 쓸 수 있습니다. 문단 흐름을 고치려면 범위를 드래그한 뒤 **리뷰 남기기**를 선택하세요.
3. **지시와 리뷰 → 내보내기**에서 Markdown 또는 JSON을 저장하고 채팅에 첨부하세요.

```text
$paper-writing 첨부한 리뷰의 원고 버전과 인용문을 my-study의 현재 원문과 대조해 줘.
위치를 확인한 요청만 반영하고, 바뀐 문장과 보류한 이유를 정리해 줘.
```

오프라인 의견은 해당 브라우저에 저장됩니다. 수정본을 확인한 뒤 반영된 의견을 삭제하세요. 새 판본을 검토하려면 PDF와 ZIP을 갱신하고 함께 커밋한 뒤 위 세 명령을 다시 실행합니다.

## 독립 심사와 재심

심사에는 서로의 대화를 볼 수 없는 네 명의 심사자 또는 네 개의 독립 세션이 필요합니다. R1은 분야 지식, R2는 연구 방법과 근거, R3는 문체와 형식, R4는 기여와 논증을 검토합니다.

```text
$paper-review my-study의 현재 PDF와 소스로 독립 심사 1회를 진행해 줘.
원고는 그대로 두고 R1부터 R4까지의 보고서와 최초 R1 수신 시각을 기록해 줘.
```

| 진행할 일 | 사용할 스킬 | 기록 위치 |
|---|---|---|
| 최초 심사 | `paper-review` | `review1/round0/` |
| 개정 원고와 답변서 준비 | `paper-writing` | `review1/round1/`에 답변 준비 |
| 개정본 재심 | `paper-review` | `review1/round1/`에 재심 기록 |
| 다음 독립 심사 요청 | `paper-review` | `review2/round0/` |

수신 시각은 R1 원본 보고서의 마지막 저장 시각을 한국 시간으로 기록합니다. [심사 절차와 판정 기준](skills/paper-review/references/panel.md) · [개정과 재심 요청문](skills/README.md#독립-심사와-재심)

## 공유와 개인정보

공동 연구자에게는 이 저장소 주소를 보내거나 `FOLIO/`에서 아래 명령으로 스킬과 오프라인 검토 도구만 복사하세요.

```sh
python3 -B skills/portable.py share ../folio-share/skills
```

생성된 `folio-share/skills/` 폴더를 그대로 전달합니다. 실제 원고와 심사 기록은 별도 작업 폴더에서 관리하고 계정과 API 키는 각자 설정하세요.

**검토 HTML에는 카탈로그에 등록한 모든 원고의 PDF와 소스가 포함됩니다.** 공유 대상이 다르면 카탈로그를 나눠 빌드하세요. 내보낸 리뷰에도 원문과 저장소 링크가 포함될 수 있습니다.

<details>
<summary><strong>배포본 테스트 실행하기</strong></summary>

`FOLIO/`에서 실행하세요. Python 3.10 이상, Git, Node.js 24, Poppler가 필요합니다. pdfLaTeX와 BibTeX를 준비하면 문서 출력도 확인할 수 있습니다. 테스트는 임시 폴더를 사용하며 외부 계정이 필요하지 않습니다.

```sh
python3 -B -m unittest discover -s skills -p 'test_*.py'
python3 -B review/test_build.py
node --test review/server/*.test.mjs review/test_*.mjs
python3 -B tools/test_overleaf.py
```

</details>
