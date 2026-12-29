"""Check prose and references. Run with one or more LaTeX paths.

Set LINT_ABSTRACT_MAX_WORDS and LINT_MAX_REFERENCES only for confirmed venue limits.
"""
import os
import re
import sys
from pathlib import Path


def limit(key: str) -> int | None:
    value = os.environ.get(key, "").strip()
    return int(value) if value.isdigit() else None


BANNED = {  # Folio editorial checklist
    r"delv(?:e|es|ed|ing)": "delve", r"underscor(?:e|es|ed|ing)": "underscore", r"pivotal": "pivotal",
    r"tapestr(?:y|ies)": "tapestry", r"holistic(?:ally)?": "holistic", r"leverag(?:e|es|ed|ing)": "leverage",
    r"foster(?:s|ed|ing)?": "foster", r"realms?": "realm", r"remarkabl[ey]": "remarkably",
    r"dramatic(?:ally)?": "dramatically",
}
STYLE_WARN = [  # same family; allowed only when it is the standard technical term
    "intricate", "meticulous(?:ly)?", "showcas(?:e|es|ed|ing)", "groundbreaking", "cutting-edge", "paramount",
    "multifaceted", "unveil(?:s|ed|ing)?", "harness(?:es|ed|ing)?", "seamless(?:ly)?", "testament",
    "embark(?:s|ed|ing)?", "notably", "crucial(?:ly)?", "landscape", "navigat(?:e|es|ed|ing)", "elevat(?:e|es|ed|ing)",
    "myriad", "plethora", "profound(?:ly)?", "revolutioni[sz](?:e|es|ed|ing)", "game-chang(?:er|ing)",
    "in summary", "it is worth noting", "it is important to note",
]
DEMONSTRATIVE = re.compile(
    r"(?:^|[.!?]\s+|\n\s*)(This|That|These|Those|It)\s+(is|was|are|were|shows?|showed|suggests?|suggested|"
    r"indicates?|indicated|means?|meant|leads?|led|can|could|may|might|will|would|has|have|had|provides?|"
    r"provided|allows?|allowed|enables?|enabled|makes?|made|results?|resulted|implies|implied|demonstrates?|"
    r"demonstrated|reflects?|reflected|highlights?|requires?|required|remains?|remained|explains?|explained|"
    r"motivates?|motivated|yields?|yielded|gives?|gave|becomes?|became)\b")
EMPH = re.compile(r"\\(textbf|emph|textit|underline|textsc|uline)\{")
PLACEHOLDER = re.compile(r"\[TBD\]|DATA_NEEDED")
INFER = re.compile(r"\\inference\{|\(Inference\)")
CITE = re.compile(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]*)\}")
PREPRINT_VENUE = re.compile(r"arxiv|biorxiv|medrxiv|techrxiv|ssrn|preprint|research square", re.I)


def strip_comment(line: str) -> str:
    return re.sub(r"(?<!\\)%.*", "", line)


def body_lines(text: str) -> list[tuple[int, str]]:
    """(line number, text) of the document body with comments, math and verbatim blanked out."""
    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines) if "\\begin{document}" in line), -1)
    out, skip_env = [], None
    for i, raw in enumerate(lines):
        if i <= start:
            continue
        line = strip_comment(raw)
        m = re.search(r"\\begin\{(equation|align|gather|multline|eqnarray|verbatim|lstlisting|tikzpicture|"
                      r"displaymath)\*?\}", line)
        if skip_env:
            if re.search(r"\\end\{" + skip_env + r"\*?\}", line):
                skip_env = None
            continue
        if m:
            if not re.search(r"\\end\{" + m.group(1) + r"\*?\}", line):
                skip_env = m.group(1)
            continue
        line = re.sub(r"\$[^$]*\$|\\\(.*?\\\)|\\\[.*?\\\]", " MATH ", line)
        out.append((i + 1, line))
    return out


def bib_files(tex: Path, text: str) -> list[Path]:
    names = []
    for m in re.finditer(r"\\(?:bibliography|addbibresource)\{([^}]*)\}", "\n".join(map(strip_comment, text.split("\n")))):
        names += [n.strip() for n in m.group(1).split(",") if n.strip()]
    out = []
    for n in names:
        p = (tex.parent / (n if n.endswith(".bib") else n + ".bib"))
        if p.exists():
            out.append(p)
    return out


def bib_entries(paths: list[Path]) -> dict[str, str]:
    entries = {}
    for p in paths:
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n@|\Z)", txt, re.S):
            if m.group(1).lower() not in ("string", "comment", "preamble"):
                entries[m.group(2)] = m.group(3)
    return entries


def words(s: str) -> int:
    s = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", s)
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-.]*", s))


def lint(path: Path) -> list[tuple[str, int, str]]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    body = body_lines(text)
    res: list[tuple[str, int, str]] = []
    for n, line in body:
        prose = CITE.sub(" ", re.sub(r"\\(ref|eqref|label|url|href|includegraphics|input|include)\{[^}]*\}", " ", line))
        for pat, name in BANNED.items():
            for m in re.finditer(r"\b" + pat + r"\b", prose, re.I):
                res.append(("ERROR", n, f"banned word '{m.group(0)}' ({name}); use a plain technical verb or adjective"))
        for pat in STYLE_WARN:
            for m in re.finditer(r"\b" + pat + r"\b", prose, re.I):
                res.append(("WARN", n, f"style check for '{m.group(0)}'; keep only if it is the field's standard term"))
        if re.search(r"(?<!-)---(?!-)", prose) or "\u2014" in prose:
            res.append(("ERROR", n, "em-dash; restructure the sentence (comma, parentheses, or two sentences)"))
        if re.search(r"\S\s+--\s+\S", prose) or "\u2013 " in prose:
            res.append(("WARN", n, "spaced en-dash used as a dash; '--' is for ranges only"))
        for m in DEMONSTRATIVE.finditer(prose):
            res.append(("WARN", n, f"bare demonstrative '{m.group(1)} {m.group(2)}'; name the referent "
                                   f"('{m.group(1)} <noun> {m.group(2)}') unless it is unambiguous"))
        for m in PLACEHOLDER.finditer(line):
            res.append(("INFO", n, f"open placeholder {m.group(0)}"))
    # paragraph-level punctuation and emphasis
    para, para_start = [], None
    paragraphs = []
    for n, line in body + [(0, "")]:
        if line.strip():
            para_start = para_start or n
            para.append(line)
        elif para:
            paragraphs.append((para_start, " ".join(para)))
            para, para_start = [], None
    for n, p in paragraphs:
        prose = CITE.sub(" ", p)
        if prose.count(";") > 2:
            res.append(("WARN", n, f"{prose.count(';')} semicolons in one paragraph; split sentences"))
        colons = len(re.findall(r"(?<![\\\w]):(?!\w)", re.sub(r"\\[a-zA-Z]+\{[^}]*\}", " ", prose)))
        if colons > 2:
            res.append(("WARN", n, f"{colons} colons in one paragraph"))
        eg = len(re.findall(r"\b(?:e\.g\.|i\.e\.)", prose))
        if eg > 2:
            res.append(("WARN", n, f"{eg} 'e.g.'/'i.e.' in one paragraph"))
        k = len(EMPH.findall(p))
        if k > 2:
            res.append(("WARN", n, f"{k} emphasis commands in one paragraph"))
        if "\\underline{" in p or "\\uline{" in p:
            res.append(("WARN", n, "underline in body text"))
    infer = sum(len(INFER.findall(line)) for _, line in body)
    if infer:
        res.append(("INFO", 0, f"{infer} inference marker(s) to check before submission"))
    # abstract length (journal limit from LINT_ABSTRACT_MAX_WORDS)
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", "\n".join(strip_comment(line) for line in text.split("\n")), re.S)
    max_abs = limit("LINT_ABSTRACT_MAX_WORDS")
    if m and m.group(1).strip() and max_abs:
        w = words(CITE.sub(" ", m.group(1)))
        if w > max_abs:
            res.append(("ERROR", 0, f"abstract has {w} words; the journal allows {max_abs}"))
    # citations
    keys = []
    raw_body = "\n".join(strip_comment(line) for line in text.split("\n"))
    for m in CITE.finditer(raw_body):
        keys += [k.strip() for k in m.group(1).split(",") if k.strip()]
    uniq = list(dict.fromkeys(keys))
    bibs = bib_files(path, text)
    if bibs and uniq:
        entries = bib_entries(bibs)
        missing = [k for k in uniq if k not in entries]
        if missing:
            res.append(("ERROR", 0, f"cite keys missing from {', '.join(b.name for b in bibs)}: {', '.join(missing[:15])}"
                                    + (" ..." if len(missing) > 15 else "")))
        pre = []
        for k in uniq:
            e = entries.get(k, "")
            venue = " ".join(re.findall(r"(?:journal|booktitle|publisher|howpublished|eprinttype|archiveprefix)\s*=\s*[{\"]([^}\"]*)", e, re.I))
            if e and (PREPRINT_VENUE.search(venue) or (not venue and re.search(r"arxiv", e, re.I))):
                pre.append(k)
        if pre:
            res.append(("WARN", 0, "check publication status and the project's citation policy "
                                   f"for preprints: {', '.join(pre)}"))
    max_refs = limit("LINT_MAX_REFERENCES")
    if max_refs and len(uniq) > max_refs:
        res.append(("WARN", 0, f"{len(uniq)} cited references; the journal allows up to {max_refs}"))
    return res


def fmt(path: Path, res) -> str:
    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    lines = [f"{lvl} {path.name}:{n}: {msg}" if n else f"{lvl} {path.name}: {msg}"
             for lvl, n, msg in sorted(res, key=lambda r: (order[r[0]], r[1]))]
    return "\n".join(lines)


def main() -> int:
    files = [Path(a) for a in sys.argv[1:] if not a.startswith("-")]
    if not files:
        print(__doc__.strip())
        return 0
    bad = 0
    for f in files:
        res = lint(f)
        print(fmt(f, res) if res else f"OK {f.name}")
        bad += sum(r[0] == "ERROR" for r in res)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
