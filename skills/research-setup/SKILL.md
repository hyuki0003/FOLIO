---
name: research-setup
description: "FOLIO 설치, 프로젝트별 논문 검색·Zotero MCP 등록, Folio Space 준비와 논문 작업 시작·재개에 사용한다. Use for local research setup, MCP registration, resuming a paper or coordinating an end-to-end research request."
---

# 연구 환경과 새 논문 준비

프로젝트 루트에서 작업한다. 아래 `$skill`은 이 파일이 있는 `research-setup` 디렉터리의 실제 경로다. 사용자가 원하는 단계에 필요한 도구만 확인한다.

**여러 단계를 요청받았거나 기존 연구를 이어갈 때** [연구 진행과 인수인계](references/workflow.md)를 따른다. 논문별로 현재 자료와 마지막으로 검증한 판본을 확인한 뒤 요청한 범위에서 이어 간다. 각 단계의 해당 스킬을 읽고 실제 산출물을 다음 단계에 전달한다. 단독 문헌 조사, 분석, 집필이나 심사 요청은 해당 스킬로 바로 진행할 수 있다.

## 첫 설치와 MCP 등록

1. 복제한 FOLIO 루트에서 README의 설치 요청을 받으면 현재 앱의 명령만 실행한다. 두 앱을 함께 요청하면 같은 폴더에서 두 명령을 차례로 실행한다. MCP 등록을 요청하지 않았으면 `--with-mcp`를 뺀다.
   - Codex에서는 `python3 -B skills/portable.py setup --client codex --with-mcp`를 실행한다.
   - Claude Code에서는 `python3 -B skills/portable.py setup --client claude --with-mcp`를 실행한다.
2. 스킬 8개와 `papers/`를 확인하고 `review/index.local.html`을 연다. 새 설치라면 원고가 없는 상태가 정상이다. 기존 원고와 카탈로그는 그대로 둔다.
3. MCP를 요청받았다면 `literature`와 `zotero` 각각의 로컬 도구 수, 프로젝트 등록 여부와 앱 연결 상태를 구분한다. Codex는 `.codex/config.toml`, Claude Code는 `.mcp.json`을 사용한다. 기존 Codex 설정 병합이 보류되면 사용 가능한 Python 3.11 이상으로 같은 명령을 실행한다. 동명 서버나 비활성화 설정은 바꾸지 않는다.
4. 현재 앱의 도구 목록을 확인한다. 필요하면 `codex mcp get <이름>` 또는 `claude mcp get <이름>`에서 대상 서버의 상태만 확인한다. 설정 원문과 인증 정보는 출력하지 않는다. 앱에서 확인하지 못했다면 새 세션의 `/mcp` 확인, 프로젝트 신뢰 또는 서버 승인 등 필요한 절차를 안내한다. Zotero 서재 인증은 선택 사항이다. 점검을 위해 문헌을 검색하거나 개인 서재를 열지 않는다.
5. 설치만 요청받았다면 작업 경로, 검토실 링크와 점검 결과를 알려 주고 종료한다. `init`, 논문 생성·등록, 조사·실험·심사, 원격 배포는 수행하지 않는다.

## 이식과 점검

- FOLIO를 복제한 폴더에서는 `.agents/skills`와 `.claude/skills`가 같은 `skills/` 원본을 가리킨다. 두 앱은 `papers/<논문 ID>/`와 `review/`를 공유한다. 다른 앱에서 작업을 이어갈 때도 같은 논문 폴더를 연다.
- `python3 -B "$skill/scripts/project.py" check`로 설치한 스킬과 로컬 명령을 확인한다. 서비스 계정과 네트워크는 별도로 확인한다. Python 3.10 이상을 사용한다.
- 프로젝트에 `skills/portable.py`가 있으면 `python3 -B skills/portable.py install "/대상/프로젝트" --client codex`로 여덟 스킬을 복사할 수 있다. Claude Code에는 `--client claude`를 쓴다. 특정 기능만 설치할 때는 `--only research-analysis`처럼 이름을 지정한다. 같은 이름의 기존 스킬이 다르면 차이를 보고한다. 개인 설정, 비공개 원고와 계정 키를 복사하지 않는다.
- 문헌 조사에는 `research-integrations`의 CLI를 사용할 수 있다. PDF를 읽으려면 Poppler의 `pdftotext`, 기본 원고 빌드에는 pdfLaTeX와 BibTeX, 오프라인 검토실 빌드에는 Git, Poppler와 Node.js가 필요하다. 심사에는 맥락을 분리한 네 심사자나 별도 세션이 필요하다. 각 단계에서 사용할 수 없는 기능과 대안을 설명한다.
- GitHub, Overleaf, Zotero, Drive나 별도 MCP가 필요한지 작업 목적에 따라 판단한다. 기존에 승인된 연결을 확인하고, 사용자가 선택한 서비스만 본인 계정으로 연동한다. 키를 대화에 적도록 요구하거나 값과 인증 파일을 출력하지 않는다. 연결 점검 중 원격 저장소, 권한, 업로드 대상이나 전역 설정을 바꾸지 않는다.

## 새 원고

먼저 `papers/`에서 기존 논문과 사용자 지정 폴더를 확인한다. 이미 있는 원고를 이어 쓰면 해당 소스와 지침을 유지한다. 사용자가 새 논문을 시작해 달라고 요청했을 때만 다음처럼 논문별 고유 ID로 시작한다.

```sh
python3 -B "$skill/scripts/project.py" init my-study
```

`papers/my-study/`에 연구 질문과 심사 이력용 README, 근거표, 검색 기록, 검증 메모, 최소 LaTeX 원고와 빈 BibTeX 파일이 생긴다. 질문과 범위, 비교 대상, 지표, 자료 접근 조건을 먼저 기록한다. 사용자가 제공한 학회 양식이 있으면 양식을 우선한다. 연구 유형에 맞춰 다음 작업을 연결한다.

- 문헌 탐색, 원문 근거 확인, 분석과 집필 중 추가 대조는 `research-integrations`에서 한다.
- `research-planning`에서 연구 질문과 문헌의 빈틈을 연결한다. 새 실험, 과거 결과의 사후 분석, 서베이 중 맞는 계획을 `evidence/plans/HYP-001/`에 작성한다.
- 원문 기반 실험 재현·이식은 `paper-reproduction`에서 출처와 사용자 결정을 확인한다.
- `research-execution`에서 잠긴 계획에 맞춘 시도와 실패를 관리한다. 기존 결과는 가져오며 서베이는 실행을 생략한다.
- `research-analysis`에서 직접 측정한 값, 직접 재현한 값과 문헌에서 인용할 값을 구분하고 원고의 주장별 근거를 대조한다.
- 원고 집필, Folio 수정 지시 반영과 저자 답변은 `paper-writing`에서 진행한다.
- 독립 심사, 심사자별 보고서 검증과 재심은 `paper-review`에서 진행한다.
