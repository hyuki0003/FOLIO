# 같은 원고, 두 저널 양식

*Choosing a Moving Average to Reject a 50 Hz Tone*은 50 Hz 잡음을 줄이기 위해 몇 개의 표본을 평균해야 하는지 다룹니다. 두 버전의 초록, 본문, 수식, 그래프, 표와 인용 문헌은 같습니다. 수치는 필터의 주파수 응답에서 계산했습니다.

| IEEE · 2단 | Elsevier · 1단 |
|:---:|:---:|
| **IEEE Transactions on Signal Processing** | **Signal Processing** |
| [![IEEE 2단 원고 첫 페이지](ieee-tsp/exports/first-page.png)](ieee-tsp/exports/preview.pdf) | [![Elsevier 1단 심사용 원고 첫 페이지](elsevier-sp/exports/first-page.png)](elsevier-sp/exports/preview.pdf) |
| 10pt · [PDF 1쪽](ieee-tsp/exports/preview.pdf) | 12pt · [PDF 4쪽](elsevier-sp/exports/preview.pdf) |
| [Overleaf에서 열기](https://www.overleaf.com/docs?snip_uri=https%3A%2F%2Fraw.githubusercontent.com%2Fhyuki0003%2FFOLIO%2Fmain%2FExamples%2Fieee-tsp%2Fexports%2Fsource.zip) | [Overleaf에서 열기](https://www.overleaf.com/docs?snip_uri=https%3A%2F%2Fraw.githubusercontent.com%2Fhyuki0003%2FFOLIO%2Fmain%2FExamples%2Felsevier-sp%2Fexports%2Fsource.zip) |
| [소스 ZIP](ieee-tsp/exports/source.zip?raw=true) · [main.tex](ieee-tsp/main.tex) | [소스 ZIP](elsevier-sp/exports/source.zip?raw=true) · [main.tex](elsevier-sp/main.tex) |

**그래프와 표**를 비교하려면 IEEE 1쪽 오른쪽 단과 Elsevier 3쪽을 보세요. 참고문헌은 각각 1쪽과 4쪽에서 확인할 수 있습니다.

## 양식에 따라 달라지는 부분

- **IEEE Transactions on Signal Processing**은 [IEEE Signal Processing Society 투고 지침](https://signalprocessingsociety.org/publications-resources/information-authors)과 [IEEE 저널 템플릿](https://www.overleaf.com/latex/templates/ieee-journal-paper-template/jbbbdkztwxrd)을 참고했습니다. [IEEE 원본](ieee-tsp/)은 `IEEEtran`의 `journal` 옵션, `IEEEkeywords` 환경과 `IEEEtran` 참고문헌 스타일을 씁니다.
- **Signal Processing**은 [Elsevier 투고 지침](https://www.sciencedirect.com/journal/signal-processing/publish/guide-for-authors)과 [Elsevier 템플릿](https://www.overleaf.com/latex/templates/elsevier-article-elsarticle-template/vdzfjgjbckgz)을 참고했습니다. [Elsevier 원본](elsevier-sp/)은 `elsarticle`의 `review` 옵션, `frontmatter` 환경과 `elsarticle-num` 참고문헌 스타일을 씁니다. 별도 제출용 [하이라이트 세 문장](elsevier-sp/highlights.txt)은 원고 ZIP과 분리했습니다.

두 PDF는 조판을 보여 주는 예시입니다. 실제 투고 전에는 논문 유형에 맞춰 최신 지침, 저자 정보, 익명화 조건과 추가 제출 파일을 확인하세요.

## Overleaf에서 편집하기

표의 **Overleaf에서 열기**는 [Overleaf의 가져오기 기능](https://www.overleaf.com/devs)으로 공개 예제 ZIP을 불러옵니다. 직접 가져오려면 원하는 **소스 ZIP**을 내려받아 Overleaf에서 **New Project → Upload Project**를 선택하세요. [프로젝트 업로드 안내](https://docs.overleaf.com/managing-projects-and-files/uploading-a-project)

두 ZIP 모두 루트에 `main.tex`와 `references.bib`가 있고 그래프는 `figures/gain.tex`에서 그립니다. `main.tex`를 주 문서로 지정하고 **pdfLaTeX**로 컴파일하세요. 제목이나 그래프 범례를 바꾼 뒤 **Recompile**을 누르면 변경된 지면을 확인할 수 있습니다.

## 내 원고에 적용하기

[FOLIO 작업 폴더](../README.md#첫-프로젝트-만들기)에서 원고와 저널 템플릿 ZIP, 작성 지침을 첨부하고 다음처럼 요청하세요. Claude Code에서는 `/paper-writing`을 사용합니다.

```text
$paper-writing my-study를 첨부한 저널 템플릿에 맞춰 별도 폴더에 조판해 줘.
본문과 수치, 인용 키는 유지하고 제목, 초록, 표와 그림, 참고문헌의 형식을 맞춰 줘.
열 너비를 넘는 표와 누락된 인용을 확인하고 별도 제출 파일을 알려 줘.
검토용 PDF와 Overleaf에 올릴 소스 ZIP을 만들어 줘.
```

<details>
<summary>로컬에서 예시 PDF와 ZIP 다시 만들기</summary>

Python 3.10 이상, pdfLaTeX, BibTeX와 해당 저널의 클래스 및 참고문헌 스타일이 필요합니다. 예시에는 [IEEEtran](https://ctan.org/pkg/ieeetran)과 [elsarticle](https://ctan.org/pkg/elsarticle), 그래프에는 PGFPlots를 사용했습니다.

`FOLIO/`에서 다음 명령을 실행하면 새 폴더 `papers/my-study/`에 원본을 복사하고 `exports/`에 PDF와 ZIP을 만듭니다. Elsevier 예시를 쓰려면 `src`를 `Examples/elsevier-sp`로 바꾸세요. `paper`에는 아직 없는 폴더를 지정하세요.

```sh
src=Examples/ieee-tsp
paper=papers/my-study
mkdir -p papers
mkdir "$paper" &&
  cp -R "$src/main.tex" "$src/references.bib" "$src/figures" "$paper/" &&
  python3 -B skills/paper-writing/scripts/export.py "$paper" --include figures/gain.tex
```

</details>
