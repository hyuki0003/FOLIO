# FOLIO 검토실

새 배포본은 등록된 원고 없이 열립니다. 검토실은 `review/catalog.json`에 등록된 원고만 읽고, 원고 폴더를 자동으로 검색하지 않습니다.

## 빈 검토실 열기

[첫 프로젝트 만들기](../README.md#첫-프로젝트-만들기)의 `setup`을 실행하면 논문이 없어도 `review/index.local.html`에서 **Folio Space**를 열 수 있습니다. 직접 다시 빌드할 때는 저장소 루트에서 Python 3.10 이상과 Node.js 24로 다음 명령을 실행합니다.

```sh
python3 -B review/build.py --out review/library.json
node review/assemble.mjs --html review/index.local.html
```

`review/index.local.html`을 브라우저로 열면 첫 등록 안내가 표시됩니다. `review/index.html`은 조립 전 템플릿입니다.

## 첫 원고 등록하기

논문을 시작한 뒤 **본인이 관리하는 개인 작업 저장소**에서 실행하세요. `my-study`를 본인의 논문 ID로 바꾸세요. 배포본의 `.gitignore`는 `papers/`를 보호합니다. 아래 `git add -f`는 선택한 네 파일을 Git에 포함하므로 먼저 저장소와 공개 범위를 확인하세요. 로컬 검토에는 원격 푸시가 필요 없습니다.

```sh
python3 -B .agents/skills/paper-writing/scripts/export.py papers/my-study
git add -f -- papers/my-study/main.tex papers/my-study/references.bib \
  papers/my-study/exports/preview.pdf papers/my-study/exports/source.zip
git diff --cached --stat
```

목록을 확인하고 Git에 커밋하세요. 직접 추가한 절이나 그림은 [원고 출력 방법](../skills/paper-writing/references/writing.md)에 따라 소스 ZIP과 같은 판본에 포함합니다. PDF를 새로 만들 때는 pdfLaTeX가 필요합니다.

[오프라인 검토실 만들기](../skills/README.md#오프라인-검토실-만들기)의 형식으로 작업 폴더에 `review/catalog.json`을 작성합니다. `repository`에는 본인 저장소의 `소유자/저장소` 이름을 쓰고 `papers`에는 함께 열어도 되는 원고만 등록합니다. GitHub 링크는 같은 커밋이 해당 저장소에 있을 때 사용할 수 있습니다. HTML 생성은 로컬에서도 가능합니다.

```sh
python3 -B review/pin.py my-study --ref HEAD --write
python3 -B review/build.py --out review/library.json
node review/assemble.mjs --html review/index.local.html
```

`pin.py`는 커밋에 포함된 원고, 참고문헌, PDF와 ZIP이 현재 파일과 일치하는지 확인합니다. `build.py`는 Poppler로 PDF의 글자 위치와 페이지를 읽습니다. 원고를 개정하면 출력물을 갱신해 함께 커밋하고 위 세 명령을 다시 실행하세요.

## 리뷰 전달

`review/index.local.html`에서 **부분 지시**를 눌러 글자 사이에 지시를 적거나 문단을 드래그해 리뷰를 남깁니다. **지시와 리뷰 → 내보내기**에서 Markdown 또는 JSON으로 저장하세요. 오프라인 의견은 해당 브라우저에 저장됩니다. 원고 작성자에게 내보낸 파일을 전달하고, 개정 내용을 확인한 뒤 반영된 의견을 삭제하세요.

**공유 전에 확인하세요.** 생성한 HTML, `library.json`과 서버 빌드에는 카탈로그에 등록한 모든 원고의 소스, PDF, ZIP과 저장소 정보가 포함됩니다. 공유 대상이 다르면 카탈로그를 구분해 다시 빌드하세요. 내보낸 리뷰에도 원문 인용과 원고 위치가 포함됩니다.

## 서버 동작을 로컬에서 확인하기

전체 배포본에는 서버 코드와 로컬 확인용 어댑터가 포함됩니다. 위에서 만든 `review/library.json`을 사용합니다. 스킬 설치 옵션 `--with-reader`는 오프라인용 파일만 복사합니다.

```sh
cd review
node assemble.mjs
node serve.mjs
```

브라우저에서 `http://127.0.0.1:4126`을 엽니다. 기본 데이터베이스는 메모리에만 유지됩니다. `serve.mjs`는 로컬에서 사용자를 모의하므로 외부에 공개하지 마세요.

호스팅할 때는 인증 계층이 검증한 사용자 ID만 `oai-authenticated-user-id` 헤더로 전달하고, 클라이언트가 보낸 같은 이름의 헤더는 제거해야 합니다. `OWNER_ID`로 접근 범위를 제한하고 `DB` 바인딩과 [데이터베이스 마이그레이션](server/drizzle/)을 구성하세요. 호스팅 설정, 데이터베이스, Overleaf 프로젝트 주소와 계정은 배포본에 포함되지 않습니다.
