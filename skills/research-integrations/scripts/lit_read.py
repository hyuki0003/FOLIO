#!/usr/bin/env python3
"""Full-text reader for the literature tools (stdlib + `pdftotext` from poppler-utils).

Given any identifier (DOI, arXiv id, OpenAlex id, URL, title, `file:path.pdf`, `zotero:KEY`) it
finds a legitimately accessible full text, converts it to sectioned plain text, caches it under
<FOLIO_RESEARCH_HOME>/papers/ and returns one page of it with an outline for reading in chunks.

Full-text sources, in order (published version preferred — it is what gets cited):
  1. a local PDF (file:...)                    4. publisher / venue open-access PDF
  2. a PDF attached in the Zotero library      5. Elsevier full-text API (ELSEVIER_API_KEY, campus IP)
     (e.g. saved with the Zotero Connector)    6. arXiv HTML (ar5iv) -> arXiv PDF
  3. PubMed Central XML (OA subset)            7. other repository copies
No paywall or bot-check is bypassed. When nothing is accessible the reply says how to supply the
PDF via Zotero Connector or a local file.
"""
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lit_core import PAPERS_DIR, best_id, ensure_data_dir, http, norm, parse_id  # noqa: E402

MIN_TEXT = 3000
NAMED_HEAD = re.compile(
    r'^(abstract|introduction|related work|background|preliminar(?:y|ies)|problem (?:setup|formulation)|'
    r'method(?:s|ology)?|approach|proposed (?:method|approach|framework)|model|experiments?|'
    r'experimental (?:setup|results|settings?)|results(?: and discussion)?|evaluation|analysis|'
    r'ablation (?:study|studies)|discussion|limitations?|broader impacts?|conclusions?(?: and future work)?|'
    r'references|bibliography|acknowledg(?:e)?ments?|appendix|appendices|supplementary material)$', re.I)
NUM_HEAD = re.compile(r'^(?:\d{1,2}(?:\.\d{1,2}){0,2}\.?|[IVX]{1,5}\.|[A-H]\.?)\s+([A-Z][^\n]{1,85})$')


# ------------------------------------------------------------------------------- text cleaning

def _is_heading(line):
    s = line.strip()
    if not s or len(s) > 90 or s.endswith(('.', ',', ';', ':')) and not NAMED_HEAD.match(s.rstrip(':')):
        return False
    body = re.sub(r'^(?:\d{1,2}(?:\.\d{1,2}){0,2}\.?|[IVX]{1,5}\.|[A-H]\.)\s+', '', s)
    if NAMED_HEAD.match(body.rstrip(':')):
        return True
    m = NUM_HEAD.match(s)
    return bool(m and len(re.findall(r'[A-Za-z]', m.group(1))) >= 4 and not re.search(r'\d{3,}|[=<>±%]', m.group(1)))


def clean_pdf_text(raw):
    lines = raw.replace('\r', '').replace('\x0c', '\n').split('\n')
    out, para = [], ''
    for line in lines:
        s = line.strip()
        if not s:
            if para:
                out.append(para)
                para = ''
            continue
        if _is_heading(s):
            if para:
                out.append(para)
                para = ''
            out.append('## ' + s)
            continue
        if para.endswith('-') and s[:1].islower():
            para = para[:-1] + s
        else:
            para = f'{para} {s}' if para else s
    if para:
        out.append(para)
    return '\n\n'.join(out)


def pdf_to_text(path):
    try:
        res = subprocess.run(['pdftotext', '-enc', 'UTF-8', '-nopgbrk', os.path.abspath(path), '-'],
                             capture_output=True, timeout=120)
    except FileNotFoundError:
        return None, 'PDF text extraction requires pdftotext from Poppler on PATH'
    except subprocess.TimeoutExpired:
        return None, 'pdftotext timed out'
    if res.returncode != 0:
        return None, 'pdftotext failed: ' + res.stderr.decode('utf-8', 'replace')[:200]
    return clean_pdf_text(res.stdout.decode('utf-8', 'replace')), None


class _LatexmlText(HTMLParser):
    """arXiv/ar5iv LaTeXML HTML -> text with '## ' headings and $math$ from alttext."""
    SKIP = {'script', 'style', 'nav', 'header', 'footer', 'button', 'noscript', 'svg'}
    BLOCK = {'p', 'div', 'li', 'tr', 'figcaption', 'table', 'section', 'blockquote', 'dd', 'dt', 'br'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.math, self.head, self.inside = [], 0, 0, False, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get('class') or ''
        if tag == 'article' or 'ltx_document' in cls:
            self.inside = True
        if tag in self.SKIP or 'ltx_page_footer' in cls or 'ltx_page_header' in cls:
            self.skip += 1
            return
        if tag == 'math':
            self.math += 1
            if self.math == 1 and not self.skip:
                self.out.append(' $' + (a.get('alttext') or '').strip() + '$ ')
            return
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self.out.append('\n\n## ')
            self.head = True
        elif tag in self.BLOCK:
            self.out.append('\n\n' if tag in ('p', 'section', 'table', 'figcaption') else '\n')
        elif tag in ('td', 'th'):
            self.out.append(' | ')

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag == 'math':
            self.math = max(0, self.math - 1)
        elif tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self.out.append('\n\n')
            self.head = False

    def handle_data(self, data):
        if not self.skip and not self.math:
            self.out.append(data.replace('\n', ' ') if self.head else data)

    def text(self):
        t = ''.join(self.out)
        t = re.sub(r'[ \t]+', ' ', t)
        t = re.sub(r' *\n *', '\n', t)
        return re.sub(r'\n{3,}', '\n\n', t).strip()


def latexml_to_text(page):
    i = page.find('<article')
    p = _LatexmlText()
    p.feed(page[i:] if i >= 0 else page)
    return p.text()


def jats_to_text(xml_text):
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return None
    art = root.find('.//article') if root.tag != 'article' else root
    if art is None or art.find('.//body') is None:
        return None

    def txt(el):
        return re.sub(r'\s+', ' ', ''.join(el.itertext())).strip() if el is not None else ''
    out = []
    ab = art.find('.//abstract')
    if ab is not None:
        out += ['## Abstract', txt(ab)]

    def walk(sec, depth):
        title = sec.find('title')
        if title is not None:
            out.append('#' * min(depth + 1, 4) + ' ' + txt(title))
        for child in sec:
            if child.tag == 'p':
                out.append(txt(child))
            elif child.tag == 'sec':
                walk(child, depth + 1)
            elif child.tag in ('fig', 'table-wrap'):
                cap = child.find('.//caption')
                if cap is not None:
                    out.append(f'[{child.tag}] ' + txt(cap))
    for sec in art.find('.//body'):
        if sec.tag == 'sec':
            walk(sec, 1)
        elif sec.tag == 'p':
            out.append(txt(sec))
    refs = art.findall('.//ref-list/ref')
    if refs:
        out.append('## References')
        out += [f'[{i}] ' + txt(r)[:300] for i, r in enumerate(refs, 1)]
    return '\n\n'.join(x for x in out if x)


# ----------------------------------------------------------------------------- full-text sources

def _derived_pdf_urls(rec):
    out = []
    for u in rec.get('urls', []) + [rec.get('landing') or '']:
        if not u:
            continue
        if 'openaccess.thecvf.com' in u and '/html/' in u:
            out.append(u.replace('/html/', '/papers/').replace('_paper.html', '_paper.pdf').replace('.html', '.pdf'))
        m = re.search(r'aclanthology\.org/([\w.\-]+?)/?$', u)
        if m:
            out.append(f'https://aclanthology.org/{m.group(1)}.pdf')
        m = re.search(r'proceedings\.mlr\.press/(v\d+)/([\w\-]+)\.html', u)
        if m:
            out.append(f'https://proceedings.mlr.press/{m.group(1)}/{m.group(2)}/{m.group(2)}.pdf')
        m = re.search(r'(https://(?:proceedings\.neurips\.cc|papers\.nips\.cc|proceedings\.iclr\.cc)/.*?)/hash/'
                      r'([0-9a-f]+)-Abstract(-[\w]+)?\.html', u)
        if m:
            out.append(f'{m.group(1)}/file/{m.group(2)}-Paper{m.group(3) or ""}.pdf')
        m = re.search(r'openreview\.net/forum\?id=([\w\-]+)', u)
        if m:
            out.append(f'https://openreview.net/pdf?id={m.group(1)}')
    if rec.get('openreview'):
        out.append(f"https://openreview.net/pdf?id={rec['openreview']}")
    m = re.match(r'10\.18653/v1/(.+)$', rec.get('doi') or '', re.I)
    if m:
        out.append(f'https://aclanthology.org/{m.group(1)}.pdf')
    return out


def _citation_pdf_url(landing):
    """Highwire <meta name="citation_pdf_url"> on an open landing page (ACL, CVF, PMLR, AAAI, IJCAI...)."""
    body, err, _ = http(landing, retries=0, max_bytes=4_000_000, pdf=True)
    if err or not body:
        return None
    m = re.search(r'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)', body, re.I) or \
        re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']citation_pdf_url', body, re.I)
    return html.unescape(m.group(1)) if m else None


def _fetch_pdf(url, dest):
    data, err, meta = http(url, binary=True, timeout=60, retries=1, pdf=True,
                           headers={'Accept': 'application/pdf,*/*;q=0.8'})
    if err:
        return None, err
    if not data[:1024].lstrip().startswith(b'%PDF'):
        return None, f"not a PDF ({meta.get('type', '?')}) — paywall, login or bot check"
    with open(dest, 'wb') as fh:
        fh.write(data)
    return dest, None


def candidates(rec):
    """Ordered (label, kind, target) list of places to get the full text from."""
    c = []
    if rec.get('pmcid'):
        c.append(('PubMed Central (published version)', 'pmc', rec['pmcid']))
    pub_pdfs = [p['url'] for p in rec.get('pdfs', []) if p['published']] + _derived_pdf_urls(rec)
    if rec.get('oa_url', '').lower().endswith('.pdf'):
        pub_pdfs.append(rec['oa_url'])
    for u in dict.fromkeys(pub_pdfs):
        if 'arxiv.org' not in u:
            c.append(('open-access PDF (publisher/venue)', 'pdf', u))
    if rec.get('is_oa') and rec.get('landing') and 'arxiv.org' not in rec['landing']:
        c.append(('open-access landing page (citation_pdf_url)', 'landing', rec['landing']))
    if os.environ.get('ELSEVIER_API_KEY') and (rec.get('doi') or '').startswith('10.1016/'):
        c.append(('Elsevier full-text API', 'elsevier', rec['doi']))
    if rec.get('arxiv'):
        a = rec['arxiv']
        c.append(('arXiv HTML (preprint version)', 'html', f'https://arxiv.org/html/{a}'))
        c.append(('ar5iv HTML (preprint version)', 'html', f'https://ar5iv.labs.arxiv.org/html/{a}'))
        c.append(('arXiv PDF (preprint version)', 'pdf', f'https://arxiv.org/pdf/{a}'))
    for p in rec.get('pdfs', []):
        if not p['published'] and 'arxiv.org' not in p['url']:
            c.append((f"repository copy ({p['host'][:40]}, {p['version'] or 'version ?'})", 'pdf', p['url']))
    return c


def _zotero_pdf(rec, pdf_path):
    try:
        import zotero_mcp
        key = zotero_mcp.find_pdf_attachment(rec.get('doi'), rec.get('title'))
        if not key:
            return None
        data, err = zotero_mcp.download_file(key)
    except SystemExit:
        return None
    except Exception:  # noqa: BLE001
        return None
    if err or not data or not data[:1024].lstrip().startswith(b'%PDF'):
        return None
    with open(pdf_path, 'wb') as fh:
        fh.write(data)
    return f'Zotero attachment {key}'


def fetch_fulltext(rec, base):
    """-> (text, source_label, tried[])"""
    pdf_path, tried = base + '.pdf', []
    label = _zotero_pdf(rec, pdf_path)
    if label:
        text, err = pdf_to_text(pdf_path)
        if text and len(text) >= MIN_TEXT:
            return text, label, tried
        tried.append(f'{label}: {err or "too little text"}')
    for label, kind, target in candidates(rec):
        text = err = None
        if kind == 'pmc':
            body, err, _ = http('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=' + target)
            text = jats_to_text(body) if body else None
        elif kind == 'elsevier':
            body, err, _ = http(f'https://api.elsevier.com/content/article/doi/{target}?httpAccept=text/plain',
                                headers={'X-ELS-APIKey': os.environ['ELSEVIER_API_KEY']})
            text = clean_pdf_text(body) if body else None
        elif kind == 'html':
            body, err, _ = http(target, timeout=40)
            if body and 'ltx_document' in body:
                text = latexml_to_text(body)
            elif body:
                err = 'no LaTeXML HTML for this paper'
        elif kind in ('pdf', 'landing'):
            url = _citation_pdf_url(target) if kind == 'landing' else target
            if not url:
                tried.append(f'{label}: no citation_pdf_url')
                continue
            ok, err = _fetch_pdf(url, pdf_path)
            if ok:
                text, err = pdf_to_text(pdf_path)
        if text and len(text) >= MIN_TEXT:
            return text, label, tried
        tried.append(f'{label}: {err or "too little text"}')
    return None, None, tried


# -------------------------------------------------------------------------------------- reading

def _slug(rec):
    first = (rec['authors'][0]['name'].split()[-1] if rec.get('authors') and rec['authors'][0]['name'] else 'anon')
    words = '-'.join(norm(rec.get('title', '')).split()[:5])
    h = hashlib.sha1(best_id(rec).encode()).hexdigest()[:6]
    return re.sub(r'[^a-z0-9\-]+', '-', f"{norm(first)}{rec.get('year') or ''}-{words}".lower())[:70] + f'-{h}'


def outline(text):
    return [(m.start(), m.group(1).strip()) for m in re.finditer(r'^#{2,4} (.+)$', text, re.M)]


def _render(header, text, offset, max_chars, section, ident):
    heads = outline(text)
    if section:
        hit = next((o for o, h in heads if section.lower() in h.lower()), None)
        if hit is None:
            header.append(f'(section "{section}" not found — see outline)')
        else:
            offset = hit
    offset = max(0, min(offset, len(text)))
    chunk = text[offset:offset + max_chars]
    end = offset + len(chunk)
    out = header + [f'Length {len(text)} chars. Outline (offset: heading):',
                    '  ' + ' · '.join(f'{o}: {h[:50]}' for o, h in heads[:60]) if heads else '  (no headings detected)',
                    f'--- text [{offset}:{end}] ---', chunk]
    if end < len(text):
        out.append(f'--- more: --offset {end} or --section "<heading>" (MCP: offset={end}) ---')
    return '\n'.join(out)


def read(ident, offset=0, max_chars=20000, section=None, refresh=False):
    max_chars = max(1000, min(int(max_chars or 20000), 60000))
    kind, val = parse_id(ident)
    if kind == 'file':
        if not os.path.exists(val):
            return f'ERROR: no such file: {val}'
        text, err = pdf_to_text(val)
        if err:
            return f'ERROR: {err}'
        return _render([f'# {os.path.basename(val)}', f'local file: {val}'], text, offset, max_chars, section, ident)
    if kind == 'zotero':
        try:
            import zotero_mcp
            data, err = zotero_mcp.download_file(val)
        except SystemExit as e:
            return f'ERROR: {e}'
        if err:
            return f'ERROR: {err} (pass the key of the PDF *attachment*, see zotero_item)'
        ensure_data_dir(PAPERS_DIR)
        with tempfile.TemporaryDirectory(dir=PAPERS_DIR) as folder:
            path = os.path.join(folder, 'attachment.pdf')
            with open(path, 'wb') as tmp:
                tmp.write(data)
            text, err = pdf_to_text(path)
        if err:
            return f'ERROR: {err}'
        return _render([f'# Zotero attachment {val}'], text, offset, max_chars, section, ident)

    import lit_search
    rec, err = lit_search.resolve(ident)
    if err:
        return f'ERROR: {err}'
    ensure_data_dir(PAPERS_DIR)
    base = os.path.join(PAPERS_DIR, _slug(rec))
    meta_path, txt_path = base + '.json', base + '.txt'
    source, tried = None, []
    if not refresh and os.path.exists(txt_path):
        with open(txt_path, encoding='utf-8') as fh:
            text = fh.read()
        try:
            with open(meta_path, encoding='utf-8') as fh:
                source = json.load(fh).get('text_source')
        except (OSError, ValueError):
            source = 'cache'
    else:
        text, source, tried = fetch_fulltext(rec, base)
        if text:
            with open(txt_path, 'w', encoding='utf-8') as fh:
                fh.write(text)
            with open(meta_path, 'w', encoding='utf-8') as fh:
                json.dump({'id': best_id(rec), 'title': rec['title'], 'venue': rec['venue'], 'year': rec.get('year'),
                           'text_source': source}, fh, ensure_ascii=False, indent=1)
    v = rec['venue']
    header = [f"# {rec['title']}",
              f"{lit_search._authors(rec, 6)} — {v['name']}{' (' + v['abbr'] + ')' if v['abbr'] else ''} "
              f"{rec.get('year') or ''} · tier {v['tier']} ({v['basis']}) · status {rec['status']}",
              f"Cite as: {best_id(rec)}" + (f" · notes: {'; '.join(rec['notes'])}" if rec.get('notes') else '')]
    if v['tier'] == 'P':
        header.append('WARNING: preprint with no peer-reviewed version found — '
                      + ('influential, cite only if unavoidable.' if rec.get('influential') else 'low impact, do not use as evidence.'))
    if not text:
        header += ['', 'No legitimately accessible full text found. Tried:'] + [f'  - {t}' for t in tried or ['(no candidates)']]
        header += ['', 'Abstract: ' + (rec.get('abstract') or '(none)'), '',
                   'With authorized access, save the PDF via Zotero Connector or read a local copy:',
                   '  lit_search.py read "file:/absolute/path/paper.pdf"']
        return '\n'.join(header)
    header.append(f"Text source: {source}" + (' — preprint text, may differ from the published version'
                                              if source and 'preprint' in source and rec['status'] != 'preprint' else '')
                  + f" · cached under FOLIO_RESEARCH_HOME: papers/{os.path.basename(txt_path)}")
    return _render(header, text, offset, max_chars, section, ident)
