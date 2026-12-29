---
name: research-integrations
description: "논문 검색, 출판본·DOI 확인, 로컬 PDF 읽기, 서베이 문헌 선별과 근거표 작성, Zotero 조회 및 BibTeX 검증에 사용한다. Use for literature searches, source verification, evidence extraction and bibliography work."
---

# 문헌 조사와 인용 검증

연구 질문과 대상, 기간, 포함·제외 기준을 먼저 확인한다. 사용자가 지정한 범위와 기준을 우선하고, 이미 정한 기준이 있으면 이어 쓴다. 비공개 원고나 데이터의 문장을 외부 검색어로 보내지 않는다.

아래 `$skill`은 이 `SKILL.md`가 있는 디렉터리의 실제 경로다. 프로젝트 루트에서 실행한다. Python 3.10 이상과 표준 라이브러리를 사용한다. PDF 텍스트 추출에만 Poppler의 `pdftotext`가 추가로 필요하다. 다른 저장소나 MCP 등록 없이 실행할 수 있다.

## 1. 후보 찾기

사용자가 PDF를 주면 2단계의 `file:`로 바로 읽는다. 검색이 필요하면 질문에서 공개 가능한 핵심 용어와 동의어를 뽑아 `query`에 넣는다. 원문을 직접 조회하려면 `doi`에 식별자를 넣는다. 분야와 연도는 연구 범위에 맞춘다.

```sh
python3 -B "$skill/scripts/lit_search.py" venues list ml
python3 -B "$skill/scripts/lit_search.py" search "$query" --fields ml --years 2021-2025 --min-tier B --limit 15 --json
python3 -B "$skill/scripts/lit_search.py" resolve "doi:$doi"
```

- `venues list`와 `venues status`는 로컬 조회다. `venues check "학회명"`은 온라인 조회다. `venues refresh`는 OpenAlex와 CORE에 여러 번 요청하므로 목록 갱신이 필요할 때만 명시적으로 실행한다. 갱신 전에는 이름 매칭에 의존할 수 있다.
- 검색은 OpenAlex를 기본으로 사용한다. 필요하면 `--venues ICML,ICLR`, `--sort priority`, `--preprints none` 등으로 좁힌다. 기본 범위는 올해를 포함한 최근 5년, 등급 A·B다. 공개 원문을 찾지 못한 저널 논문은 A만 남는다. 결과 수 제한과 검색 경고를 확인한다. 검색 실패나 미열람을 연구 부재로 해석하지 않는다.
- DOI·arXiv·OpenAlex ID·제목으로 `resolve`해 제목, 저자, 학회·저널, 연도, 철회 여부와 출판 상태를 대조한다. 같은 연구의 사전 공개본과 출판본은 연결하고 중복 집계하지 않는다. 제목 유사도만으로 동일 연구라고 단정하지 않는다.

기본 인용 순서는 A 학회, A 저널, B 학회·저널, 예외적으로 허용한 미출판본, C 저널, C 학회다. A 미만의 출판본에서 `*`는 인용 1,000회 이상을 뜻하며, 주장에 직접 맞으면 순위를 앞당길 수 있다. 등급과 판정 근거(`venue.basis`)는 조사 기록에 남긴다. 해당 연구의 방법과 결과가 주장을 뒷받침하는지 별도로 판단한다.

미출판본은 기본적으로 총 1,000회 이상이면서 연평균 50회 이상 인용된 경우만 별도 후보에 든다. 1~3순위 자료가 주장을 다루지 못할 때만 예외를 밝히고 인용한다. `--preprints all`로 후보를 넓혀도 인용 조건은 별도로 확인한다. 사용자가 기준을 바꾸면 `LIT_PREPRINT_MIN_CITATIONS`와 `LIT_PREPRINT_MIN_CITATIONS_PER_YEAR`에 지정한 수치를 검색 기록에 적는다.

## 2. 원문과 근거 확인

```sh
python3 -B "$skill/scripts/lit_search.py" read "file:/path/to/paper.pdf" --section Methods
python3 -B "$skill/scripts/lit_search.py" read "doi:$doi" --max-chars 10000
python3 -B "$skill/scripts/lit_search.py" read "file:/path/to/paper.pdf" --offset 10000
```

- `file:`은 계정·네트워크 없이 로컬 PDF를 읽는다. 문자 오프셋은 다음 구간을 읽기 위한 값이다. 인용 위치에는 원문 쪽과 절·표·그림 번호를 쓴다. 표의 열, 각주, 수식이 흐트러지거나 스캔본에서 글자를 추출할 수 없으면 원본 페이지를 직접 확인한다.
- 식별자로 읽으면 온라인 서지 조회 후 설정된 Zotero 첨부본이나 접근 가능한 원문을 찾는다. 출력의 `Text source`와 실제 판본을 확인한다. 출판본 대신 사전 공개본을 읽었다면 수치와 절 번호가 같다고 가정하지 않는다.
- 초록·검색 결과만으로 본문 주장을 확정하지 않는다. 합법적으로 열람할 수 없는 논문은 미확인으로 표시하고 사용자가 제공한 파일이나 권한이 있는 첨부본으로 이어 간다. 유료 장벽, 접근 제한, CAPTCHA와 요청 한도를 우회하지 않는다.

## 3. 검토 가능한 기록 남기기

조사 결과를 프로젝트에 남길 때는 `papers/<paper-id>/evidence/`의 기존 형식을 유지한다. CLI는 조회 결과를 출력한다. 아래 파일은 원문을 확인한 뒤 직접 작성하거나 갱신한다.

- `search-log.md`에 검색일, 출처, 실제 검색식·필터·결과 제한, 선정 기준, 검색 경고, 후보 수와 중복 제거·포함·제외 수 및 사유를 남긴다. 후속 인용 추적이나 사용자가 제공한 문헌은 유입 경로를 구분한다.
- `studies.csv`는 하나의 비교와 지표를 한 행에 기록한다. 같은 연구의 여러 행은 같은 `study_id`로 연결한다. 새 표의 기본 머리글은 다음과 같다.

```csv
study_id,title,version,identifier,source_location,population,comparison,metric,value,unit,claim,limitations
```

`identifier`에는 DOI나 공개 식별자, `source_location`에는 판본에서 확인한 위치를 적는다. 표본·데이터 분할, 대조 조건, 수치와 단위, 결과로 뒷받침할 수 있는 주장과 한계를 구분한다. 누락된 값은 0으로 채우지 않는다. 검증을 마치면 주장별 근거, 확인하지 못한 항목과 파일 경로를 보고한다.

## 연구 계획과 결과 해석에 연결하기

- 설계 전에 가장 가까운 연구, 반례와 아직 측정하지 않은 결과를 찾는다. `research-planning`에 질문의 근거가 되는 `study_id`와 미해결 비교를 넘긴다. 문헌 선정 기준이 바뀌면 날짜와 이유를 `search-log.md`에 남긴다.
- 실험 중에는 지표의 정의, 데이터 분할과 평가 대상의 원문 근거를 다시 확인한다. 문헌에서 본 수치를 자체 실험표에 넣지 않는다. 원문을 구현·이식하는 선택은 `paper-reproduction`에서 합의한다.
- 분석과 집필 때에는 `research-analysis`의 `literature.csv`와 원문, `references.bib`를 대조한다. 상충하는 관찰, 조건이 달라 직접 비교하기 어려운 값과 추가 확인이 필요한 출처를 `paper-writing`으로 넘긴다.

## 4. Zotero와 참고문헌

Zotero 연동은 선택 사항이다. 사용자가 허용한 서재와 작업 범위에서만 실행한다.

```sh
python3 -B "$skill/scripts/zotero_mcp.py" search "$query" --limit 10
python3 -B "$skill/scripts/zotero_mcp.py" item ITEMKEY
python3 -B "$skill/scripts/lit_search.py" read "zotero:ATTACHMENTKEY"
python3 -B "$skill/scripts/zotero_mcp.py" bibtex ITEMKEY1,ITEMKEY2
```

상위 항목 키와 PDF 첨부 키를 구분한다. 기존 Zotero 항목은 내보낸 BibTeX를 사용한다. 서재가 없으면 출판사·DOI 메타데이터와 대조해 서지 항목을 만든다. 기존 `references.bib`의 인용 키, 중복과 본문 인용을 확인한 뒤 병합한다.

`lit_search.py resolve "DOI" --zotero`는 저장할 메타데이터를 미리 보여 준다. 사용자가 저장을 요청한 경우에만 `zotero_mcp.py add --id "DOI" --attach none` 또는 `zotero_mcp.py import-bib FILE.bib`를 사용하고, 결과에서 제목과 DOI를 대조한다. 원문 업로드, 항목 삭제, Drive 변경과 원고 발행은 문헌 조사에 포함되지 않는다.

## 저장 위치와 선택 연동

- 캐시와 내려받은 원문은 기본적으로 `~/.local/share/folio-research/` 아래 `cache/`와 `papers/`에 저장한다. 다른 개인 폴더는 `FOLIO_RESEARCH_HOME`으로 지정한다. 사용 권한이 있는 JCR 내보내기 파일은 그 아래 `jcr/*.csv`에서 읽는다.
- API 설정은 프로세스 환경 변수로만 받는다. OpenAlex에는 `OPENALEX_API_KEY`와 `LIT_CONTACT_EMAIL`, Semantic Scholar에는 `S2_API_KEY`, Elsevier에는 `ELSEVIER_API_KEY`를 사용할 수 있다. 서비스별 접근 권한과 한도를 확인한다.
- Zotero 웹 서재는 `ZOTERO_USER_ID` 또는 `ZOTERO_GROUP_ID`와 해당 권한의 `ZOTERO_API_KEY`를 사용한다. 로컬 앱의 API가 켜져 있으면 `ZOTERO_LOCAL=1`로 조회할 수 있다. 연결된 계정 서비스는 각각 독립적이다. Drive·Overleaf나 다른 계정의 연결이 CLI 인증을 대신하지 않는다.
- MCP가 필요한 경우에만 `python3 -B "$skill/scripts/literature_mcp.py"`와 `python3 -B "$skill/scripts/zotero_mcp.py" serve`를 각각 표준 입출력 서버로 사용한다. 키, 인증 파일, 서재의 비공개 메모, 개인 경로, 원문 PDF와 캐시를 공유 기록·저장소에 넣지 않는다.
