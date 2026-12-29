#!/usr/bin/env python3
"""Venue registry and tiering for the literature tools (stdlib only).

Tiers: A = flagship / top-tier, B = strong peer-reviewed, C = other peer-reviewed, P = preprint.

Where a venue's tier comes from, first match wins:
  1. lit_venues.json — curated, YEAR-AGNOSTIC (regexes over normalized names, never a year), so
     every new edition (CVPR 2027, ICLR 2028, ...) is recognized with no edits.
  2. Journals: JCR exports in <FOLIO_RESEARCH_HOME>/jcr/*.csv (JIF percentile/quartile + SCIE/SSCI
     edition). Re-export once a year when Clarivate releases the new JCR (June).
  3. Journals without JCR data: expert-panel ranking lists that OpenAlex attaches to every source
     and keeps current — CCF (A/B), Finnish JUFO (3/2) and Norwegian register (level 2). These are
     field-normalized and refreshed yearly by their panels, so no maintenance is needed here.
     (A raw citation-rate proxy was tried and rejected: it inflates small/MDPI-type journals.)
     Conferences outside the registry: OpenAlex h-index + 2-year mean citedness.
  4. venues_auto.json (cache, regenerated only by an explicit venue refresh):
     OpenAlex source IDs for every curated venue, and the newest CORE conference ranking — new
     A*/A conferences in relevant fields are picked up automatically.
"""
import concurrent.futures as cf
import csv
import datetime as dt
import glob
import io
import json
import os
import re
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lit_core import (CACHE_DIR, HERE, JCR_DIR, JsonCache, ensure_data_dir,  # noqa: E402
                      http, norm, openalex, short_oa)

REGISTRY_PATH = os.path.join(HERE, 'lit_venues.json')
AUTO_PATH = os.path.join(CACHE_DIR, 'venues_auto.json')
TIER_RANK = {'A': 3, 'B': 2, 'C': 1, 'P': 0}
EXCLUDE = re.compile(r'\b(workshops?|findings|companion|adjunct|extended abstracts?|doctoral|demos?|'
                     r'demonstrations?|posters?|tutorials?|student research|shared tasks?|'
                     r'satellite|late breaking|work in progress)\b')
SRC_CACHE = JsonCache('sources', 60)


def tier_max(a, b):
    return a if TIER_RANK.get(a, 0) >= TIER_RANK.get(b, 0) else b


def _issn(x):
    x = (x or '').strip().upper().replace(' ', '')
    if re.fullmatch(r'\d{7}[\dX]', x):
        x = x[:4] + '-' + x[4:]
    return x if re.fullmatch(r'\d{4}-\d{3}[\dX]', x) else ''


# --------------------------------------------------------------------------------------- registry

def _load_auto():
    try:
        with open(AUTO_PATH, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


class Registry:
    def __init__(self):
        with open(REGISTRY_PATH, encoding='utf-8') as fh:
            raw = json.load(fh)
        self.policy = dict(raw['policy'])
        for key, name in (('LIT_PREPRINT_MIN_CITATIONS', 'preprint_min_citations'),
                          ('LIT_PREPRINT_MIN_CITATIONS_PER_YEAR', 'preprint_min_citations_per_year')):
            value = os.environ.get(key, '').strip()
            if value.isdecimal():
                self.policy[name] = int(value)
        self.fields = raw['fields']
        self.auto = _load_auto()
        ids = self.auto.get('source_ids', {})
        issns = self.auto.get('issn', {})
        self.venues = []
        for v in raw['venues']:
            self.venues.append(dict(v, basis='curated', source_ids=ids.get(v['abbr'], []),
                                    issn=[_issn(i) for i in v.get('issn', []) + issns.get(v['abbr'], [])]))
        for v in self.auto.get('core', {}).get('venues', []):
            self.venues.append(dict(v, source_ids=ids.get(v['abbr'], []), issn=[]))
        for v in self.venues:
            v['_re'] = [re.compile(p) for p in v['match']]
        self.by_id, self.by_issn, self.by_abbr = {}, {}, {}
        for v in self.venues:  # curated entries come first and win collisions
            for sid in v['source_ids']:
                self.by_id.setdefault(sid, v)
            for i in v['issn']:
                if i:
                    self.by_issn.setdefault(i, v)
            self.by_abbr.setdefault(v['abbr'].lower(), v)

    def match_names(self, names):
        """Best registry venue for any of the given venue-name strings (longest pattern hit)."""
        best = None
        for raw in names:
            n = norm(raw)
            if not n:
                continue
            excluded = set(EXCLUDE.findall(n))
            for v in self.venues:
                for rx in v['_re']:
                    m = rx.search(n)
                    if not m or any(term not in rx.pattern for term in excluded):
                        continue
                    if not best or len(m.group(0)) > best[0]:
                        best = (len(m.group(0)), v)
        return best[1] if best else None

    def match_short(self, venue_str):
        """'ICLR 2025 Poster' / 'NeurIPS 2024 oral' (OpenReview, Semantic Scholar) -> venue."""
        m = re.match(r'\s*([A-Za-z][A-Za-z\-\.]*)', venue_str or '')
        return self.by_abbr.get(m.group(1).lower()) if m else None

    def venues_for(self, fields=None, min_tier='B'):
        out = []
        for v in self.venues:
            if TIER_RANK[v['tier']] < TIER_RANK[min_tier]:
                continue
            if fields and not set(fields) & set(v['fields']):
                continue
            out.append(v)
        return out


_REG = {'sig': None, 'reg': None}
_REG_LOCK = threading.Lock()


def registry():
    sig = tuple(os.path.getmtime(p) if os.path.exists(p) else 0 for p in (REGISTRY_PATH, AUTO_PATH))
    with _REG_LOCK:
        if _REG['sig'] != sig:
            _REG['reg'], _REG['sig'] = Registry(), sig
        return _REG['reg']


# -------------------------------------------------------------------------------------------- JCR

_JCR = {'sig': None, 'index': {}, 'files': []}


def _jcr_columns(fieldnames):
    cols = {}
    for c in fieldnames or []:
        lc = (c or '').strip().lower()
        if not lc:
            continue
        if 'eissn' in lc or 'e-issn' in lc or 'electronic' in lc:
            cols.setdefault('eissn', c)
        elif 'issn' in lc:
            cols.setdefault('issn', c)
        elif 'quartile' in lc:
            cols.setdefault('quartile', c)
        elif 'percentile' in lc:
            cols.setdefault('percentile', c)
        elif 'rank' in lc and 'jci' not in lc:
            cols.setdefault('rank', c)
        elif 'categor' in lc:
            cols.setdefault('category', c)
        elif 'edition' in lc or lc in ('index', 'citation index'):
            cols.setdefault('edition', c)
        elif ('jif' in lc or 'impact factor' in lc) and not re.search(r'5[- ]?y|five|without|jci', lc):
            cols.setdefault('jif', c)
        elif ('journal' in lc and ('name' in lc or 'title' in lc)) or lc in ('journal', 'title'):
            cols.setdefault('name', c)
    return cols


def load_jcr():
    files = sorted(set(glob.glob(os.path.join(JCR_DIR, '*.csv')) + glob.glob(os.path.join(JCR_DIR, '*.CSV'))))
    sig = tuple((f, os.path.getmtime(f)) for f in files)
    if _JCR['sig'] == sig:
        return _JCR['index']
    index = {}
    for f in files:
        try:
            with open(f, encoding='utf-8-sig', errors='replace') as fh:
                lines = fh.read().splitlines()
        except OSError:
            continue
        head = next((i for i, line in enumerate(lines[:40]) if 'issn' in line.lower()), None)
        if head is None:
            continue
        reader = csv.DictReader(io.StringIO('\n'.join(lines[head:])))
        cols = _jcr_columns(reader.fieldnames)
        jif_col = cols.get('jif', '')
        year = (re.search(r'(19|20)\d{2}', jif_col) or re.search(r'(19|20)\d{2}', os.path.basename(f)))
        entries = []
        for row in reader:
            def g(k):
                return (row.get(cols[k]) or '').strip() if k in cols else ''
            issns = [i for i in (_issn(g('issn')), _issn(g('eissn'))) if i]
            if not issns:
                continue
            pct = None
            try:
                pct = float(g('percentile'))
            except ValueError:
                m = re.fullmatch(r'(\d+)\s*/\s*(\d+)', g('rank'))
                if m:
                    r_, n_ = int(m.group(1)), int(m.group(2))
                    pct = 100.0 * (n_ - r_ + 0.5) / n_
            try:
                jif = float(g('jif').replace(',', ''))
            except ValueError:
                jif = None
            entries.append({'journal': g('name'), 'category': g('category'), 'edition': g('edition'),
                            'jif': g('jif'), '_jif': jif, 'quartile': g('quartile').upper(), 'percentile': pct,
                            'estimated': False, 'year': year.group(0) if year else '',
                            'file': os.path.basename(f), '_issns': issns})
        # No percentile/rank column (JCR "Default" indicator export): estimate it from the JIF order
        # inside each category x quartile — each quartile spans 25 percentile points.
        groups = {}
        for e in entries:
            if e['percentile'] is None and e['quartile'] in ('Q1', 'Q2', 'Q3', 'Q4') and e['_jif'] is not None:
                groups.setdefault((e['category'], e['quartile']), []).append(e)
        for (_, q), grp in groups.items():
            grp.sort(key=lambda e: -e['_jif'])
            base = {'Q1': 75, 'Q2': 50, 'Q3': 25, 'Q4': 0}[q]
            for rank, e in enumerate(grp, 1):
                e['percentile'] = round(base + 25.0 * (len(grp) - rank + 0.5) / len(grp), 1)
                e['estimated'] = True
        for e in entries:
            issns = e.pop('_issns')
            e.pop('_jif')
            for i in issns:
                old = index.get(i)
                if not old or (e.get('percentile') or 0) > (old.get('percentile') or 0):
                    index[i] = e
    _JCR.update(sig=sig, index=index, files=[os.path.basename(f) for f in files])
    return index


def lookup_jcr(issns):
    idx = load_jcr()
    hits = [idx[i] for i in (_issn(x) for x in issns) if i in idx]
    return max(hits, key=lambda e: e.get('percentile') or 0) if hits else None


# ---------------------------------------------------------------------- OpenAlex source metadata

def _primary_subfield(topics):
    acc = {}
    for t in topics or []:
        sf = t.get('subfield') or {}
        if sf.get('id'):
            key = sf['id'].rsplit('/', 1)[-1]
            acc.setdefault(key, [sf.get('display_name', ''), 0])[1] += t.get('count', 0)
    if not acc:
        return None
    sid, (name, _) = max(acc.items(), key=lambda kv: kv[1][1])
    return {'id': sid, 'name': name}


def _fetch_source(sid):
    """Singleton GETs are free in OpenAlex's credit model (list/search calls are not)."""
    s, err = openalex(f'sources/{sid}', {'select': 'id,display_name,type,issn,listed_in,summary_stats,'
                                                   'topics,is_oa,is_in_doaj,works_count'})
    if err or not s:
        return sid, None
    st = s.get('summary_stats') or {}
    return sid, {'name': s.get('display_name'), 'type': s.get('type'), 'issn': s.get('issn') or [],
                 'listed_in': s.get('listed_in') or [], 'h': st.get('h_index'),
                 'c2': st.get('2yr_mean_citedness'), 'is_oa': s.get('is_oa'), 'doaj': s.get('is_in_doaj'),
                 'works': s.get('works_count'), 'subfield': _primary_subfield(s.get('topics'))}


def source_meta(ids):
    out, missing = {}, []
    for i in {x for x in ids if x}:
        hit = SRC_CACHE.get(i)
        if hit:
            out[i] = hit
        else:
            missing.append(i)
    if missing:
        with cf.ThreadPoolExecutor(5) as ex:
            for sid, meta in ex.map(_fetch_source, missing):
                if meta:
                    SRC_CACHE.put(sid, meta)
                    out[sid] = meta
        SRC_CACHE.save()
    return out


# --------------------------------------------------------------------------------- classification

def _static_venue(rec, reg):
    s = rec['source']
    if rec.get('venue_hint_kind') in ('openreview', 's2'):
        v = reg.match_short(rec['venue_hint']) or reg.match_names([rec['venue_hint']])
        if v:
            return v
    v = reg.by_id.get(s.get('id'))
    if not v:
        v = next((reg.by_issn[i] for i in map(_issn, s.get('issn') or []) if i in reg.by_issn), None)
    if not v:
        names = [rec.get('venue_hint'), s.get('name'), rec.get('raw_source_name')]
        names += (rec.get('parent') or '').split('; ')
        v = reg.match_names(names)
    return v


def prefetch(records):
    """Batch-load what classify() needs: OpenAlex metrics for conferences outside the registry.
    (Journal tiers come from JCR or the ranking lists already embedded in each work's location.)"""
    reg = registry()
    venues_needing = {r['source']['id'] for r in records
                      if r['source'].get('id') and r['source'].get('type') == 'conference'
                      and r['status'] != 'preprint' and not _static_venue(r, reg)}
    metas = source_meta(venues_needing) if venues_needing else {}
    for r in records:
        r['_meta'] = metas.get(r['source'].get('id')) or {}


def classify(rec):
    """-> {'tier','abbr','name','type','fields','basis'} for a record from lit_core.work_to_record."""
    reg = registry()
    pol = reg.policy
    s = rec['source']
    if rec['status'] == 'preprint' and not rec.get('venue_hint'):
        return {'tier': 'P', 'abbr': 'preprint', 'name': s.get('name') or 'preprint', 'type': 'preprint',
                'fields': [], 'basis': 'preprint server, no peer-reviewed version found'}
    v = _static_venue(rec, reg)
    if v:
        return {'tier': v['tier'], 'abbr': v['abbr'], 'name': v['name'], 'type': v['type'],
                'fields': v['fields'], 'basis': v.get('basis', 'curated')}
    names = [rec.get('venue_hint'), s.get('name'), rec.get('raw_source_name')] + (rec.get('parent') or '').split('; ')
    display = s.get('name') or rec.get('venue_hint') or rec.get('raw_source_name') or ''
    base = {'abbr': '', 'name': display, 'type': s.get('type') or '', 'fields': []}
    if any(EXCLUDE.search(norm(n)) for n in names if n):
        return dict(base, tier='C', basis='workshop / companion / non-archival track')
    meta = rec.get('_meta') or {}
    stype = s.get('type') or meta.get('type')
    if stype == 'journal':
        return dict(base, type='journal', **_journal_tier(rec, meta, pol))
    if stype == 'conference':
        th = pol['conference_metrics_B']
        h, c2 = meta.get('h') or 0, meta.get('c2') or 0
        if h >= th['h_index'] and c2 >= th['2yr_mean_citedness']:
            return dict(base, tier='B', basis=f'conference metrics h={h}, 2yr citedness={c2:.1f} (OpenAlex)')
        return dict(base, tier='C', basis=f'unranked conference (h={h}, 2yr citedness={c2:.1f})')
    return dict(base, tier='C', basis=f'unranked {stype or "venue"}')


def _journal_tier(rec, meta, pol):
    issns = (rec['source'].get('issn') or []) + (meta.get('issn') or [])
    jcr = lookup_jcr(issns)
    if jcr:
        jp = pol['journal_jcr']
        pct, ed = jcr.get('percentile'), jcr.get('edition') or ''
        ok_edition = not ed or any(e in ed.upper() for e in jp['require_editions'])
        tier = 'C'
        if ok_edition:
            if pct is not None and pct >= jp['A_min_percentile']:
                tier = 'A'
            elif jcr.get('quartile') in jp.get('B_quartiles', ['Q1']) or (pct is not None and pct >= jp['B_min_percentile']):
                tier = 'B'
        pct_txt = (f", ~top {100 - pct:.0f}% of category{' (est.)' if jcr.get('estimated') else ''}"
                   if pct is not None else '')
        basis = (f"JCR {jcr['year']} {jcr.get('category') or ''}: {jcr.get('quartile') or '?'} "
                 f"(JIF {jcr.get('jif') or '?'}{pct_txt}) [{ed or 'edition n/a'}]").replace('  ', ' ')
        return {'tier': tier, 'basis': basis}
    lists = set(rec['source'].get('listed_in') or meta.get('listed_in') or [])
    tier, why = 'C', []
    if lists & set(pol['journal_lists']['A']):
        tier = 'A'
    elif lists & set(pol['journal_lists']['B']):
        tier = 'B'
    shown = sorted(x for x in lists if re.match(r'(ccf|jufo|norway)-', x))
    if shown:
        why.append('lists: ' + ','.join(shown))
    why.append('no JCR data — tier from JUFO/Norway/CCF lists' if why else 'not on JUFO/Norway/CCF lists, no JCR data')
    return {'tier': tier, 'basis': '; '.join(why)}


# ------------------------------------------------------------------------------- manual refresh

def _match_entry(v, name_norm):
    excluded = set(EXCLUDE.findall(name_norm))
    for p in v['match']:
        if re.search(p, name_norm) and all(t in p for t in excluded):
            return True
    return False


def _fetch_core(pol, errors):
    page, err, _ = http('https://portal.core.edu.au/conf-ranks/')
    if err:
        errors.append(f'CORE: {err}')
        return None, []
    editions = re.findall(r'value="((?:I?CORE|ERA)(\d{4}))"', page)
    if not editions:
        errors.append('CORE: edition list not found (page format changed?)')
        return None, []
    edition = max(editions, key=lambda e: int(e[1]))[0]
    text, err, _ = http('https://portal.core.edu.au/conf-ranks/?search=&by=all&source='
                        f'{edition}&sort=arank&page=1&do=Export')
    if err:
        errors.append(f'CORE export: {err}')
        return edition, []
    rows = []
    for r in csv.reader(io.StringIO(text)):
        if len(r) >= 7 and r[4] in pol['core_ranks']:
            fors = [x for x in r[6:9] if x]
            fields = sorted({pol['core_fields'][f] for f in fors if f in pol['core_fields']})
            if fields:
                rows.append({'title': r[1], 'acronym': r[2], 'rank': r[4], 'fields': fields})
    return edition, rows


def refresh(verbose=False, full=False):
    """Map venues to OpenAlex source IDs + pull the newest CORE ranking. Returns a text report.

    Incremental by default: venues already mapped keep their IDs (name searches cost OpenAlex
    credits); a full rediscovery runs when forced or when the last one is >180 days old."""
    ensure_data_dir(CACHE_DIR)
    with open(REGISTRY_PATH, encoding='utf-8') as fh:
        raw = json.load(fh)
    pol, curated = raw['policy'], raw['venues']
    old = _load_auto()
    errors, report = [], []

    edition, core_rows = _fetch_core(pol, errors)
    core_venues, disagreements = [], []
    for row in core_rows:
        ntitle, nacr = norm(row['title']), norm(row['acronym'])
        hit = next((v for v in curated if norm(v['abbr']) == nacr or _match_entry(v, ntitle)), None)
        mapped = pol['core_ranks'][row['rank']]
        if hit:
            if hit['tier'] != mapped:
                disagreements.append(f"{hit['abbr']}: curated {hit['tier']} vs {edition} {row['rank']}")
            continue
        core_venues.append({'abbr': row['acronym'], 'name': row['title'], 'type': 'conference',
                            'tier': mapped, 'fields': row['fields'],
                            'match': [r'\b' + re.escape(ntitle) + r'\b'],
                            'basis': f"{edition} {row['rank']}"})
    if not core_rows and old.get('core'):
        core_venues, edition = old['core'].get('venues', []), old['core'].get('edition')

    last_full = old.get('last_full_refresh', '')
    try:
        full = full or (dt.datetime.now() - dt.datetime.fromisoformat(last_full)).days > 180
    except ValueError:
        full = True

    def discover(v):
        if not full and old.get('source_ids', {}).get(v['abbr']):
            return (v['abbr'], dict(zip(old['source_ids'][v['abbr']], old.get('source_names', {}).get(v['abbr'], []))),
                    old.get('issn', {}).get(v['abbr'], []))
        found, issns = {}, set()
        queries = [v.get('search') or v['name']]
        if v['abbr'].isalpha() and len(v['abbr']) >= 4 and v['type'] == 'conference':
            queries.append(v['abbr'])
        for q in queries:
            if found and q == v['abbr']:
                break  # the full-name search already found it; save the credits
            data, err = openalex('sources', {'search': q, 'per-page': 50,
                                             'select': 'id,display_name,type,issn,works_count'})
            if err:
                errors.append(f"{v['abbr']}: {err}")
                continue
            for s in data.get('results', []):
                if (s.get('works_count') or 0) < 20 or s.get('type') not in ('journal', 'conference'):
                    continue
                if v['type'] == 'journal' and s.get('type') != 'journal':
                    continue
                if _match_entry(v, norm(s.get('display_name'))):
                    found[short_oa(s['id'])] = s.get('display_name')
                    if v['type'] == 'journal':
                        issns.update(_issn(i) for i in s.get('issn') or [])
        return v['abbr'], found, sorted(i for i in issns if i)

    with cf.ThreadPoolExecutor(4) as ex:
        results = list(ex.map(discover, curated + core_venues))
    now = dt.datetime.now().isoformat(timespec='seconds')
    auto = {'refreshed_at': now, 'last_full_refresh': now if full else last_full,
            'source_ids': {}, 'source_names': {}, 'issn': {},
            'core': {'edition': edition, 'venues': core_venues, 'curated_rank_disagreements': disagreements},
            'errors': errors[:50]}
    for abbr, found, issns in results:
        if found:
            auto['source_ids'][abbr] = sorted(found)
            auto['source_names'][abbr] = sorted(set(found.values()))
        if issns:
            auto['issn'][abbr] = issns
    tmp = AUTO_PATH + f'.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(auto, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, AUTO_PATH)

    missing = [v['abbr'] for v in curated if v['abbr'] not in auto['source_ids'] and v.get('host') != 'lncs']
    old_core = {v['abbr'] for v in old.get('core', {}).get('venues', [])}
    new_core = {v['abbr'] for v in core_venues}
    report.append(f"refreshed {auto['refreshed_at']}: {len(auto['source_ids'])} venues mapped to "
                  f"{sum(len(x) for x in auto['source_ids'].values())} OpenAlex sources")
    report.append(f'CORE edition: {edition or "unavailable"}; {len(core_venues)} extra A*/A conferences '
                  'in relevant fields (beyond the curated list)')
    if old_core and (new_core - old_core or old_core - new_core):
        report.append(f'  CORE changes: +{sorted(new_core - old_core)} -{sorted(old_core - new_core)}')
    if disagreements:
        report.append('  curated tier vs CORE (curated kept): ' + '; '.join(disagreements))
    if missing:
        report.append('  curated venues without an OpenAlex source (matched by name only): ' + ', '.join(missing))
    if errors:
        report.append(f'  {len(errors)} errors, first: {errors[0]}')
    if verbose:
        for abbr, names in sorted(auto['source_names'].items()):
            report.append(f'  {abbr}: ' + ' | '.join(names)[:200])
    return '\n'.join(report)


def auto_age_days():
    auto = _load_auto()
    try:
        ts = dt.datetime.fromisoformat(auto['refreshed_at'])
    except (KeyError, ValueError):
        return None
    return (dt.datetime.now() - ts).total_seconds() / 86400


# ----------------------------------------------------------------------------------- reporting

def list_venues(field=None):
    reg = registry()
    rows = [v for v in reg.venues if not field or field in v['fields']]
    lines = [f"Venue registry — curated {sum(v['basis'] == 'curated' for v in reg.venues)}, "
             f"CORE {sum(v['basis'] != 'curated' for v in reg.venues)} "
             f"(cached data {('%.0f days old' % auto_age_days()) if auto_age_days() is not None else 'missing'}; "
             f"JCR files: {', '.join(load_jcr() and _JCR['files'] or []) or 'none'})",
             '| tier | abbr | type | fields | name | basis | OpenAlex ids |', '|:--|:--|:--|:--|:--|:--|:--|']
    for v in sorted(rows, key=lambda v: (-TIER_RANK[v['tier']], v['basis'] != 'curated', v['fields'][0], v['abbr'])):
        lines.append(f"| {v['tier']} | {v['abbr']} | {v['type']} | {','.join(v['fields'])} | {v['name'][:60]} "
                     f"| {v['basis']} | {len(v['source_ids'])} |")
    return '\n'.join(lines)


def check_venue(name):
    """Explain how a venue name / ISSN would be tiered right now."""
    reg = registry()
    issn = _issn(name)
    data, err = openalex('sources', {'filter': f'issn:{issn}'} if issn else {'search': name, 'per-page': 5})
    out = []
    v = reg.match_names([name]) or reg.match_short(name) or (reg.by_issn.get(issn) if issn else None)
    if v:
        out.append(f"registry: {v['abbr']} — {v['name']} → tier {v['tier']} ({v['basis']}; fields {','.join(v['fields'])})")
    for s in (data or {}).get('results', [])[:5]:
        rec = {'status': 'published', 'source': {'id': short_oa(s['id']), 'name': s['display_name'],
               'type': s.get('type'), 'issn': s.get('issn') or [], 'listed_in': s.get('listed_in') or []},
               'raw_source_name': '', 'parent': '', 'venue_hint': ''}
        prefetch([rec])
        c = classify(rec)
        out.append(f"OpenAlex {short_oa(s['id'])} {s['display_name']} [{s.get('type')}] → tier {c['tier']} ({c['basis']})")
    if err:
        out.append(f'OpenAlex lookup failed: {err}')
    return '\n'.join(out) or 'no match'
