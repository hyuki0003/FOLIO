# Overleaf로 원고 보내기

편집 소스만 전달하려면 [원고 출력 도구](../skills/paper-writing/references/writing.md)가 만드는 `exports/source.zip`을 Overleaf에서 가져올 수 있습니다. 아래 Git 도구는 기존 Overleaf 프로젝트에 변경 사항을 보낼 때 선택해 사용합니다.

## 개인 프로젝트에서 준비하기

1. Overleaf Git 연동을 사용할 수 있는 계정과 해당 프로젝트의 편집 권한을 확인하세요. [Git 인증 안내](https://docs.overleaf.com/integrations-and-add-ons/git-integration-and-github-synchronization/git-integration/git-integration-authentication-tokens)를 참고하세요.
2. 배포본의 `tools/overleaf.py`를 개인 프로젝트 루트 아래 `tools/overleaf.py`로 복사하세요. 이 도구는 스크립트가 있는 폴더의 상위 경로에서 `papers/`를 찾습니다.
3. `OVERLEAF_GIT_TOKEN`은 환경 변수 또는 저장소 밖의 개인 설정 파일에 보관하세요. `PAPER_ID`는 본인 논문 폴더 이름, `OVERLEAF_PROJECT`는 해당 프로젝트 주소 또는 ID로 설정합니다. 도구에 계정이나 프로젝트 주소가 미리 지정되어 있지 않습니다.

## 변경 사항 미리보기

개인 프로젝트 루트에서 실행합니다. 로컬의 커밋하지 않은 변경도 읽습니다. 미리보기는 Overleaf 원격 상태를 조회하며 변경 사항을 전송하지 않습니다.

```sh
python3 -B tools/overleaf.py "$PAPER_ID" --project "$OVERLEAF_PROJECT"
```

설정 파일을 사용하려면 `--config`로 경로를 지정하세요. `OVERLEAF_PROJECTS`에 논문 ID와 프로젝트 ID의 대응표를 넣으면 `--project`를 생략할 수 있습니다. 설정 파일 경로를 생략하면 현재 폴더의 `.research_integrations/config.local.json`과 `config.local.json`을 순서대로 확인합니다. 미리보기 출력에는 프로젝트 주소가 표시되므로 공유 전 확인하세요.

## 확인한 판본에 반영하기

웹 편집 내용을 먼저 로컬 원고에 병합하세요. 미리보기에서 확인한 원격 커밋 전체 값을 `OVERLEAF_HEAD`로 지정하고, 변경 목록을 검토한 후에만 실행합니다.

```sh
python3 -B tools/overleaf.py "$PAPER_ID" --project "$OVERLEAF_PROJECT" \
  --publish --expect-head "$OVERLEAF_HEAD"
```

한 번에 한 논문만 처리합니다. `main.tex`, `references.bib`과 `sections/`, `figures/`, `tables/`, `styles/` 아래 지원 파일을 보냅니다. 목록에 없는 원격 파일은 유지됩니다. 원격 커밋이 변경되면 전송을 중단합니다. 전송 후 원격 커밋을 확인하고 웹 편집기에서 다시 컴파일하세요.

배포본에서 `python3 -B tools/test_overleaf.py`로 로컬 Git 전송만 사용하는 테스트를 실행할 수 있습니다.
