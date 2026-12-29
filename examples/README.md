# 저널과 학회 양식 지원

FOLIO에서는 **Codex와 Claude Code 모두** IEEE와 Elsevier를 비롯한 여러 출판사의 LaTeX 양식을 지원합니다. 새 논문은 처음부터 원하는 양식으로 작성하고, 투고처가 바뀌면 기존 원고를 새 템플릿에 맞춰 달라고 요청하세요.

아래에서 같은 원고의 두 버전을 PDF로 비교하거나 **Overleaf 열기**를 눌러 직접 편집해 보세요.

| IEEE · 2단 | Elsevier · 1단 |
|:---:|:---:|
| [**IEEE Transactions on Signal Processing**](https://signalprocessingsociety.org/publications-resources/information-authors) | [**Signal Processing**](https://www.sciencedirect.com/journal/signal-processing/publish/guide-for-authors) |
| [![IEEE 2단 원고 첫 페이지](ieee-tsp/exports/first-page.png)](ieee-tsp/exports/preview.pdf) | [![Elsevier 1단 심사용 원고 첫 페이지](elsevier-sp/exports/first-page.png)](elsevier-sp/exports/preview.pdf) |
| [PDF 1쪽](ieee-tsp/exports/preview.pdf) | [PDF 4쪽](elsevier-sp/exports/preview.pdf) |
| [Overleaf 열기](https://www.overleaf.com/docs?snip_uri=https%3A%2F%2Fraw.githubusercontent.com%2Fhyuki0003%2FFOLIO%2Fmain%2Fexamples%2Fieee-tsp%2Fexports%2Fsource.zip) | [Overleaf 열기](https://www.overleaf.com/docs?snip_uri=https%3A%2F%2Fraw.githubusercontent.com%2Fhyuki0003%2FFOLIO%2Fmain%2Fexamples%2Felsevier-sp%2Fexports%2Fsource.zip) |
| [ZIP](ieee-tsp/exports/source.zip?raw=true) · [main.tex](ieee-tsp/main.tex) | [ZIP](elsevier-sp/exports/source.zip?raw=true) · [main.tex](elsevier-sp/main.tex) |

## 내 원고에 적용하기

[FOLIO 작업 폴더](../README.md#codex로-한-번에-설치하기)에서 원고와 투고처의 템플릿 ZIP, 최신 작성 지침을 첨부하세요. 두 예시 모두 Codex에서는 `$paper-writing`으로, Claude Code에서는 `/paper-writing`으로 시작하면 됩니다.

### Codex에서 IEEE 양식 요청하기

```text
$paper-writing my-study를 첨부한 IEEE Transactions on Signal Processing 양식에 맞춰 줘.
본문과 연구 결과는 유지하고 표와 그림을 2단 지면에 맞게 배치해 줘.
인용과 참고문헌을 확인한 뒤 검토용 PDF와 Overleaf용 소스 ZIP을 만들어 줘.
```

### Claude Code에서 Elsevier 양식 요청하기

```text
/paper-writing my-study의 원본은 보존하고 Elsevier의 Signal Processing 심사용 원고를 만들어 줘.
첨부한 템플릿에 맞춰 1단으로 정리하고 투고 지침에 맞는 하이라이트를 별도 파일로 작성해 줘.
검토용 PDF와 Overleaf용 소스 ZIP도 만들어 줘.
```

[하이라이트 예시](elsevier-sp/highlights.txt)처럼 별도 제출 자료도 함께 요청할 수 있습니다. 다른 저널이나 학회에 투고한다면 이름과 첨부 양식을 바꾸고, 제출 전 해당 논문 유형의 최신 지침을 확인하세요.
