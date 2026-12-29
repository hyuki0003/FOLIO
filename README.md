# FOLIO

**For Our Logical Ideas & Originality**

FOLIO는 문헌 조사와 실험 결과를 한 편의 논문으로 정리하고, LaTeX 원고에 수정 지시를 남기고, 독립 심사와 재심을 진행하는 도구입니다. 이 배포본은 **원고 0편, 연결된 계정 0개**로 시작합니다.

[스킬 사용법](skills/README.md) · [검토실 설정](review/README.md) · [Overleaf 연동](tools/README.md)

## 첫 프로젝트 만들기

Python 3.10 이상을 준비하고 이 파일이 있는 폴더에서 실행하세요. 아래의 `my-research`는 새 작업 폴더 이름이고 `my-study`는 원하는 논문 ID로 바꾸면 됩니다.

```sh
mkdir ../my-research
python3 -B skills/portable.py install ../my-research --client codex --with-reader
cd ../my-research
python3 -B .agents/skills/research-setup/scripts/project.py check
python3 -B .agents/skills/research-setup/scripts/project.py init my-study
```

`papers/my-study/` 아래에 빈 근거표와 검색 기록, 기본 LaTeX 파일, 심사 기록 양식이 생깁니다. 실제 연구는 이 작업 폴더에서 진행하세요. 논문마다 새 ID로 `init`을 실행하면 한 프로젝트에서 여러 편을 관리할 수 있습니다. 같은 ID로 다시 실행해도 기존 파일은 보존됩니다.

- **Codex**에서는 작업 폴더를 새 세션으로 열고 `$research-setup`으로 시작합니다.
- **Claude Code**에서는 설치할 때 `--client claude`를 선택하고 위 두 경로의 `.agents`를 `.claude`로 바꿉니다. 새 세션에서 `/research-setup`을 호출합니다.
- **기존 프로젝트**에 추가하거나 스킬 하나만 설치할 때는 [설치 옵션](skills/README.md#기존-프로젝트에-설치하기)을 확인하세요.

## 연구에서 심사까지

| 단계 | 스킬 | 남기는 기록 |
|---|---|---|
| 준비 | `research-setup` | 연구 질문, 논문별 작업 폴더, 필요한 도구 |
| 문헌 조사 | `research-integrations` | 출처, 원문 위치, 선정 근거, 참고문헌 |
| 설계 | `research-planning` | 검토 범위 또는 가설, 비교 기준과 분석 계획 |
| 재현 | `paper-reproduction` | 원문 설정, 미확인 조건과 변경 결정 |
| 실행 | `research-execution` | 지정한 명령의 실행 기록 또는 가져온 결과 |
| 분석 | `research-analysis` | 문헌과 자체 결과의 대조표, 해석의 한계 |
| 작성 | `paper-writing` | 원고, PDF, Overleaf용 소스와 개정 답변 |
| 독립 심사 | `paper-review` | 심사자별 보고서, 최초 수신 일시, 판본별 재심 기록 |

서베이는 문헌과 선정 기록을 분석 단계로 넘깁니다. 이미 수행한 실험은 원본 결과와 당시 조건을 가져와 사후 분석합니다. 새 실험은 계획을 확정하고 실행 명령을 지정한 뒤 진행합니다. [단계별 사용법](skills/README.md#단계별-사용법)과 [이전 작업 이어가기](skills/research-setup/references/workflow.md)를 참고하세요.

## 원고 검토하기

기본 원고는 pdfLaTeX와 BibTeX로 출력합니다. 검토실은 Git, Poppler와 Node.js 24를 사용합니다. [검토실 안내](review/README.md)에 따라 개인 작업 폴더에서 판본을 지정하면 브라우저에서 열 수 있는 HTML이 만들어집니다.

- **부분 지시**는 문장 사이에 빨간 대괄호로 남깁니다. 문단을 드래그하면 선택한 범위에 리뷰를 쓸 수 있습니다.
- Markdown 또는 JSON으로 내보낸 의견을 `paper-writing`에 전달합니다. 수정본을 확인한 뒤 반영된 의견을 삭제합니다.
- [독립 심사와 재심](skills/README.md#독립-심사와-재심)은 별도로 요청합니다. 최초 심사는 `review1/round0/`, 같은 요청의 재심은 `review1/round1/`, 다음 요청은 `review2/round0/`에 기록합니다.

## 배포본과 연구 자료 분리하기

이 저장소에는 연구 도구와 사용법만 둡니다. 원고를 버전 관리할 때는 앞에서 만든 **별도 작업 폴더**에서 Git을 초기화하고 공유 범위에 맞는 비공개 저장소를 사용하세요. 배포본의 `.gitignore`는 원고, 카탈로그, 출력물과 로컬 설정을 기본 제외합니다. 이 규칙은 이미 커밋한 파일이나 과거 이력을 지우지 않습니다.

다른 연구자에게 스킬과 오프라인 검토 도구만 전달할 때는 배포본 루트에서 아래 명령을 실행하세요. 설치에 필요한 파일만 새 폴더에 복사합니다.

```sh
python3 -B skills/portable.py share ../folio-share/skills
```

`../folio-share/skills/`를 그대로 전달합니다. 계정 설정, 개인 원고, 생성한 검토실과 데이터베이스는 전달하지 마세요. 전체 도구를 공유할 때는 이 배포용 저장소를 사용하세요.

## 설치 상태 검증

Python 3.10 이상, Git, Node.js 24, Poppler가 필요합니다. 기본 PDF 빌드까지 확인하려면 pdfLaTeX와 BibTeX도 설치하세요. 테스트는 임시 폴더에서 동작하며 실제 논문이나 연결 계정이 필요하지 않습니다.

```sh
python3 -B -m unittest discover -s skills -p 'test_*.py'
python3 -B review/test_build.py
node --test review/server/*.test.mjs review/test_*.mjs
python3 -B tools/test_overleaf.py
```
