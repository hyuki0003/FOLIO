#!/usr/bin/env python3
"""Shared plumbing for the literature tools (stdlib only).

HTTP with polite per-host pacing and retries, a small on-disk JSON cache, text normalization,
identifier parsing, and the OpenAlex work -> record conversion used by lit_search, lit_read and
lit_zotero.
"""
import datetime as dt
import difflib
import gzip
import json
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RESEARCH_HOME = os.path.abspath(os.path.expanduser(
    os.environ.get('FOLIO_RESEARCH_HOME') or '~/.local/share/folio-research'))
CACHE_DIR = os.path.join(RESEARCH_HOME, 'cache')
PAPERS_DIR = os.path.join(RESEARCH_HOME, 'papers')
JCR_DIR = os.path.join(RESEARCH_HOME, 'jcr')
UA = 'FOLIO (academic literature tool; python-urllib)'
TIMEOUT = 25


def ensure_data_dir(path):
    """Create private storage on first write, leaving existing permissions untouched."""
    os.makedirs(RESEARCH_HOME, mode=0o700, exist_ok=True)
    os.makedirs(path, mode=0o700, exist_ok=True)

# ------------------------------------------------------------------------------------------- HTTP

_MIN_GAP = {'export.arxiv.org': 3.0, 'arxiv.org': 1.0, 'api.semanticscholar.org': 1.1,
            'api2.openreview.net': 0.5, 'eutils.ncbi.nlm.nih.gov': 0.4, 'api.crossref.org': 0.1,
            'portal.core.edu.au': 1.0, 'api.openalex.org': 0.3, 'api.openalex.org#singleton': 0.1}
_PUBLISHER_GAP = 3.0  # any other host serving PDFs: at most one request per 3 s (on-demand reading)
_gap_lock = threading.Lock()
_next_slot = {}


def _pace(url, pdf=False):
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ''
    if host == 'api.openalex.org' and not re.search(r'(^|&)(search|filter)=', parts.query):
        host = 'api.openalex.org#singleton'  # free lookups: separate, faster lane
    gap = _MIN_GAP.get(host, _PUBLISHER_GAP if pdf else 0.0)
    if not gap:
        return
    with _gap_lock:
        now = time.monotonic()
        slot = max(now, _next_slot.get(host, 0.0))
        _next_slot[host] = slot + gap
    if slot > now:
        time.sleep(slot - now)


def http(url, headers=None, data=None, method=None, timeout=TIMEOUT, binary=False, retries=3,
         max_bytes=80_000_000, pdf=False):
    """Fetch a URL. Returns (body, error, meta); body is str, or bytes when binary=True."""
    hdrs = {'User-Agent': UA, 'Accept-Encoding': 'gzip', **(headers or {})}
    if isinstance(data, str):
        data = data.encode()
    for attempt in range(retries + 1):
        _pace(url, pdf)
        req = urllib.request.Request(url, data=data, method=method)
        for key, value in hdrs.items():
            if key.lower() in ('x-api-key', 'x-els-apikey', 'authorization'):
                req.add_unredirected_header(key, value)
            else:
                req.add_header(key, value)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(max_bytes + 1)
                if len(raw) > max_bytes:
                    return None, f'response exceeds {max_bytes // 1_000_000} MB', {}
                if resp.headers.get('Content-Encoding') == 'gzip':
                    raw = gzip.decompress(raw)
                meta = {'url': resp.geturl(), 'type': resp.headers.get('Content-Type', ''),
                        'status': resp.status}
                if binary:
                    return raw, None, meta
                return raw.decode(resp.headers.get_content_charset() or 'utf-8', 'replace'), None, meta
        except urllib.error.HTTPError as err:
            after = err.headers.get('Retry-After') or ''
            long_wait = after.isdigit() and int(after) > 60  # daily budget exhausted: retrying is futile
            if err.code in (429, 500, 502, 503, 504) and attempt < retries and not long_wait:
                time.sleep(min(float(after) if after.isdigit() else 3.0 * (attempt + 1), 15))
                continue
            msg = f'HTTP {err.code} from {urllib.parse.urlsplit(url).netloc}'
            if err.code == 429 and 'openalex' in url:
                try:
                    detail = json.loads(err.read().decode('utf-8', 'replace')).get('message', '')
                except Exception:  # noqa: BLE001
                    detail = ''
                if long_wait or 'budget' in detail.lower():
                    msg += (' — OpenAlex daily budget exhausted' + ('' if os.environ.get('OPENALEX_API_KEY') else
                            ' (keyless use shares one small budget per network IP; set OPENALEX_API_KEY)'))
                else:
                    msg += ' — rate limited, retry shortly'
            return None, msg, {'status': err.code}
        except Exception as err:  # noqa: BLE001 — report, never crash the caller
            if attempt < retries:
                time.sleep(1.0)
                continue
            # Exception messages may contain query strings or API headers.
            return None, f'{type(err).__name__} fetching {urllib.parse.urlsplit(url).hostname}', {}
    return None, 'unreachable', {}


def get_json(url, headers=None, **kw):
    body, err, _ = http(url, headers={'Accept': 'application/json', **(headers or {})}, **kw)
    if err:
        return None, err
    try:
        return json.loads(body), None
    except ValueError:
        return None, f'non-JSON response from {urllib.parse.urlsplit(url).netloc} (bot check or outage?)'


def openalex(path, params=None):
    """GET https://api.openalex.org/<path>. Optional OPENALEX_API_KEY / LIT_CONTACT_EMAIL."""
    p = dict(params or {})
    if os.environ.get('OPENALEX_API_KEY'):
        p['api_key'] = os.environ['OPENALEX_API_KEY']
    if os.environ.get('LIT_CONTACT_EMAIL'):
        p['mailto'] = os.environ['LIT_CONTACT_EMAIL']
    url = f'https://api.openalex.org/{path}'
    if p:
        url += '?' + urllib.parse.urlencode(p, safe=':|,>!<')
    return get_json(url)


# ------------------------------------------------------------------------------------------ cache

class JsonCache:
    """Tiny thread-safe JSON key/value cache with per-entry timestamps."""

    def __init__(self, name, ttl_days):
        self.path = os.path.join(CACHE_DIR, f'{name}.json')
        self.ttl = ttl_days * 86400
        self.lock = threading.Lock()
        self.data = None

    def _load(self):
        if self.data is None:
            try:
                with open(self.path, encoding='utf-8') as fh:
                    self.data = json.load(fh)
            except (OSError, ValueError):
                self.data = {}

    def get(self, key):
        with self.lock:
            self._load()
            hit = self.data.get(key)
        if hit and time.time() - hit.get('t', 0) < self.ttl:
            return hit.get('v')
        return None

    def put(self, key, value):
        with self.lock:
            self._load()
            self.data[key] = {'t': time.time(), 'v': value}

    def save(self):
        with self.lock:
            if self.data is None:
                return
            ensure_data_dir(CACHE_DIR)
            tmp = self.path + f'.{os.getpid()}.tmp'
            with open(tmp, 'w', encoding='utf-8') as fh:
                json.dump(self.data, fh, ensure_ascii=False)
            os.replace(tmp, self.path)


# -------------------------------------------------------------------------------------- text utils

def norm(text):
    """Lowercase ASCII-folded text with punctuation collapsed to single spaces; & -> and."""
    text = unicodedata.normalize('NFKD', str(text or ''))
    text = ''.join(c for c in text if not unicodedata.combining(c)).lower().replace('&', ' and ')
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


def strip_tags(text):
    return re.sub(r'<[^>]+>', '', text or '')


def title_sim(a, b):
    a, b = norm(strip_tags(a)), norm(strip_tags(b))
    if not a or not b:
        return 0.0
    return 1.0 if a == b else difflib.SequenceMatcher(None, a, b).ratio()


def today():
    return dt.date.today()


def years_since(date_str, year=None):
    try:
        d = dt.date.fromisoformat((date_str or '')[:10])
    except ValueError:
        d = dt.date(int(year), 7, 1) if year else today()
    return max(0.5, (today() - d).days / 365.25)


def parse_years(spec, back=4):
    """'2021-2025' | '2023' | '2022-' | None (-> last `back` years incl. this one)."""
    this = today().year
    if not spec:
        return this - back, this
    m = re.fullmatch(r'\s*(\d{4})?\s*(-)?\s*(\d{4})?\s*', str(spec))
    if not m or not (m.group(1) or m.group(3)):
        return this - back, this
    lo = int(m.group(1) or 1900)
    hi = int(m.group(3) or (this if m.group(2) else lo))
    return min(lo, hi), max(lo, hi)


# ------------------------------------------------------------------------------------ identifiers

def parse_id(text):
    """Classify a user-supplied identifier -> (kind, value)."""
    s = (text or '').strip()
    low = s.lower()
    if low.startswith('zotero:'):
        return 'zotero', s.split(':', 1)[1].strip()
    if low.startswith('file:'):
        return 'file', os.path.expanduser(s[5:].strip())
    if low.endswith('.pdf') and os.path.exists(os.path.expanduser(s)):
        return 'file', os.path.expanduser(s)
    m = re.search(r'(?:arxiv\.org/(?:abs|pdf|html)/|10\.48550/arxiv\.|^arxiv:\s*)'
                  r'([a-z\-]+(?:\.[a-z]{2})?/\d{7}|\d{4}\.\d{4,5})', low)
    if m:
        return 'arxiv', m.group(1)
    if re.fullmatch(r'\d{4}\.\d{4,5}(v\d+)?', low):
        return 'arxiv', low.split('v')[0]
    m = re.search(r'10\.\d{4,9}/[^\s"<>]+', s)
    if m:
        return 'doi', m.group(0).rstrip('.,;)]')
    m = re.fullmatch(r'(?:https?://openalex\.org/|openalex:)?(w\d{4,})', low)
    if m:
        return 'openalex', m.group(1).upper()
    m = (re.search(r'openreview\.net/(?:forum|pdf)\?id=([\w\-]+)', s)
         or re.fullmatch(r'openreview:([\w\-]+)', s, re.I))
    if m:
        return 'openreview', m.group(1)
    m = re.fullmatch(r'pmid:\s*(\d+)', low)
    if m:
        return 'pmid', m.group(1)
    m = re.fullmatch(r'(?:pmcid:\s*)?(pmc\d+)', low)
    if m:
        return 'pmcid', m.group(1).upper()
    if low.startswith('http'):
        return 'url', s
    return 'title', s


def arxiv_from_url(url):
    m = re.search(r'arxiv\.org/(?:abs|pdf|html)/([a-z\-]+(?:\.[A-Z]{2})?/\d{7}|\d{4}\.\d{4,5})',
                  url or '', re.I)
    return m.group(1) if m else ''


# --------------------------------------------------------------------------- OpenAlex -> record

OA_FIELDS = ('id,doi,title,publication_year,publication_date,type,primary_location,locations,'
             'authorships,cited_by_count,fwci,citation_normalized_percentile,ids,open_access,'
             'best_oa_location,abstract_inverted_index,biblio,parent_works,is_retracted')
PUBLISHED_TYPES = {'journal', 'conference', 'book series', 'ebook platform', 'book'}
PREPRINT_HOSTS = re.compile(r'\b(arxiv|biorxiv|medrxiv|chemrxiv|ssrn|research square|techrxiv|'
                            r'preprints org|psyarxiv|engrxiv|authorea|socarxiv|eartharxiv|'
                            r'osf preprints|openreview)\b')


def _src(loc):
    return (loc or {}).get('source') or {}


def short_oa(oa_id):
    return (oa_id or '').rsplit('/', 1)[-1]


def strip_doi(doi):
    return re.sub(r'^https?://(dx\.)?doi\.org/', '', doi or '', flags=re.I)


def work_to_record(w):
    """Normalize one OpenAlex work into the dict every literature tool passes around."""
    locs = [loc for loc in (w.get('locations') or []) if loc]
    primary = w.get('primary_location') or {}
    venue_loc = None
    for loc in [primary] + locs:
        s = _src(loc)
        if s.get('type') in PUBLISHED_TYPES and not PREPRINT_HOSTS.search(norm(s.get('display_name'))):
            venue_loc = loc
            break
    urls = [loc.get('landing_page_url') for loc in locs if loc.get('landing_page_url')]
    pdfs = []
    for loc in locs:
        if loc.get('pdf_url'):
            pdfs.append({'url': loc['pdf_url'], 'host': _src(loc).get('display_name', ''),
                         'published': _src(loc).get('type') in PUBLISHED_TYPES,
                         'version': loc.get('version') or ''})
    doi = strip_doi(w.get('doi'))
    arxiv = ''
    if doi.lower().startswith('10.48550/arxiv.'):
        arxiv, doi = doi[len('10.48550/arxiv.'):], ''
    for u in urls + [p['url'] for p in pdfs]:
        arxiv = arxiv or arxiv_from_url(u)
    if not doi and venue_loc:
        cand = strip_doi(venue_loc.get('landing_page_url') or '')
        if cand.startswith('10.') and not cand.lower().startswith('10.48550/'):
            doi = cand
    ids = w.get('ids') or {}
    pmcid = (ids.get('pmcid') or '').rstrip('/').rsplit('/', 1)[-1]
    if pmcid and not pmcid.upper().startswith('PMC'):
        pmcid = 'PMC' + pmcid
    inv = w.get('abstract_inverted_index') or {}
    words = sorted((p, t) for t, ps in inv.items() for p in ps)
    if venue_loc:
        status = 'published'
    elif w.get('type') == 'preprint' or any(PREPRINT_HOSTS.search(norm(_src(l).get('display_name')))
                                             for l in locs + [primary]):
        status = 'preprint'
    else:
        status = 'other'
    src = _src(venue_loc) if venue_loc else _src(primary)
    oa = w.get('open_access') or {}
    pct = (w.get('citation_normalized_percentile') or {}).get('value')
    return {
        'openalex': short_oa(w.get('id')),
        'title': strip_tags(w.get('title') or w.get('display_name') or '').strip(),
        'authors': [{'name': (a.get('author') or {}).get('display_name') or a.get('raw_author_name', ''),
                     'orcid': ((a.get('author') or {}).get('orcid') or '').rsplit('/', 1)[-1]}
                    for a in w.get('authorships') or []],
        'year': w.get('publication_year'),
        'date': w.get('publication_date') or '',
        'oa_type': w.get('type') or '',
        'doi': doi,
        'arxiv': arxiv,
        'pmid': (ids.get('pmid') or '').rstrip('/').rsplit('/', 1)[-1],
        'pmcid': pmcid,
        'status': status,
        'source': {'id': short_oa(src.get('id')), 'name': src.get('display_name') or '',
                   'type': src.get('type') or '', 'issn': src.get('issn') or [],
                   'issn_l': src.get('issn_l') or '', 'listed_in': src.get('listed_in') or [],
                   'is_oa': bool(src.get('is_oa')), 'is_in_doaj': bool(src.get('is_in_doaj')),
                   'publisher': src.get('host_organization_name') or ''},
        'raw_source_name': (venue_loc or {}).get('raw_source_name') or '',
        'parent': '; '.join(p.get('display_name', '') for p in (w.get('parent_works') or [])),
        'landing': (venue_loc or primary).get('landing_page_url') or '',
        'version': (venue_loc or primary).get('version') or '',
        'urls': urls,
        'pdfs': pdfs,
        'is_oa': bool(oa.get('is_oa')),
        'oa_status': oa.get('oa_status') or '',
        'oa_url': oa.get('oa_url') or '',
        'abstract': ' '.join(t for _, t in words),
        'citations': w.get('cited_by_count') or 0,
        'fwci': w.get('fwci'),
        'percentile': pct,
        'biblio': w.get('biblio') or {},
        'relevance': w.get('relevance_score'),
        'retracted': bool(w.get('is_retracted')),
        'venue_hint': '',
        'notes': [],
    }


def first_author_last(rec):
    if not rec.get('authors'):
        return ''
    return rec['authors'][0]['name'].split()[-1] if rec['authors'][0]['name'] else ''


def best_id(rec):
    """Stable identifier that lit_read / lit_resolve / zotero_add all accept."""
    if rec.get('doi'):
        return f"doi:{rec['doi']}"
    if rec.get('openalex'):
        return f"openalex:{rec['openalex']}"
    if rec.get('arxiv'):
        return f"arxiv:{rec['arxiv']}"
    return rec.get('title', '')
