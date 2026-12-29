#!/usr/bin/env python3
"""Top-tier-first literature search — CLI and library behind the `literature` MCP server.

Engine: OpenAlex (venue, citations, OA locations, abstracts). Semantic Scholar (only if
S2_API_KEY is set) adds relevance-ranked candidates; Semantic Scholar + OpenReview are used to
resolve preprints to their published / accepted versions. Stdlib only.

Policy (tunable in lit_venues.json "policy"):
  * Results come from flagship venues (tier A) and strong venues (tier B) by default; tier C
    (other peer-reviewed) only with min_tier=C. Venues are recognized year-agnostically.
  * arXiv / bioRxiv / ... papers are replaced by their published version whenever one exists
    (OpenAlex title match, Semantic Scholar venue, OpenReview acceptance). Unpublished preprints
    are dropped unless highly cited (>= preprint_min_citations total and
    >= preprint_min_citations_per_year); those few are listed separately and flagged.
  * Adoption priority (prio column): 1 top-tier conference, 2 top-tier journal, 3 mid/upper-tier conference or
    journal, 4 unpublished preprint >= 1,000 citations, 5 lower-tier journal, 6 lower-tier conference. A
    published paper below top tier with >= promote_min_citations (1,000) is marked * and may be adopted ahead
    of its rank when it fits the claim. sort=relevance weights relevance by priority; sort=priority orders by
    priority first (promoted papers with rank 1), then by that score.
  * Readable papers (OA at the publisher, PMC, or a free arXiv copy) rank higher. Journal
    papers with no free full text are kept only when the journal is tier A.

CLI:
  lit_search.py search "query" [--fields ml,cv] [--years 2022-2026] [--venues CVPR,ICCV]
        [--min-tier A|B|C] [--preprints none|influential|all]
        [--sort relevance|priority|recent|citations|impact] [--limit N] [--json]
  lit_search.py resolve <doi|arXiv id|OpenAlex id|URL|title> [--zotero]
  lit_search.py read <id|file:path.pdf|zotero:KEY> [--offset N] [--max-chars N] [--section NAME]
  lit_search.py venues list [field] | check "<name or ISSN>" | refresh | status
"""
import concurrent.futures as cf
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lit_venues as venues  # noqa: E402
from lit_core import (OA_FIELDS, best_id, get_json, http, norm, openalex, parse_id,  # noqa: E402
                      parse_years, short_oa, title_sim, work_to_record, years_since)

# Adoption priority (1 = first choice). A non-top-tier published paper with >= policy.promote_min_citations is
# 'promoted': it may be adopted ahead of its rank when it fits the claim, so it gets the rank-1 weight.
PRIORITY = {1: 'top-tier conference', 2: 'top-tier journal', 3: 'mid/upper-tier conference or journal',
            4: 'unpublished preprint (check citation thresholds)', 5: 'lower-tier journal', 6: 'lower-tier conference'}
PRIORITY_W = {1: 1.0, 2: 0.9, 3: 0.7, 4: 0.55, 5: 0.45, 6: 0.4}
TYPES = 'article|conference-paper|review|book-chapter|preprint'
LNCS = 'S106296714'


# ----------------------------------------------------------------------------------- retrieval

def _oa_search(query, filt, per_page=50):
    params = {'search': query, 'filter': filt, 'per-page': per_page,
              'select': OA_FIELDS + ',relevance_score'}
    data, err = openalex('works', params)
    if err:
        return [], err
    return [work_to_record(w) for w in data.get('results', [])], None


def _oa_by_dois(dois):
    """Singleton DOI lookups (free in OpenAlex's credit model), in parallel."""
    dois = [d for d in dict.fromkeys(dois) if d][:40]

    def one(doi):
        data, err = openalex(f'works/doi:{doi}', {'select': OA_FIELDS})
        return work_to_record(data) if not err and data else None
    with cf.ThreadPoolExecutor(5) as ex:
        return [r for r in ex.map(one, dois) if r]


def _s2_headers():
    key = os.environ.get('S2_API_KEY')
    return {'x-api-key': key} if key else {}


def _s2_candidates(query, years):
    """Relevance-ranked DOIs from Semantic Scholar (only when S2_API_KEY is set)."""
    if not os.environ.get('S2_API_KEY'):
        return []
    params = {'query': query, 'limit': 50, 'year': f'{years[0]}-{years[1]}',
              'fields': 'externalIds,title,venue,year'}
    data, err = get_json('https://api.semanticscholar.org/graph/v1/paper/search?'
                         + urllib.parse.urlencode(params), _s2_headers(), retries=1)
    if err:
        return []
    dois = []
    for p in data.get('data', []):
        ext = p.get('externalIds') or {}
        if ext.get('DOI'):
            dois.append(ext['DOI'])
        elif ext.get('ArXiv'):
            dois.append(f"10.48550/arxiv.{ext['ArXiv']}")
    return dois


def _openreview_lookup(title):
    """Accepted at an OpenReview venue (ICLR/NeurIPS/ICML/COLM/TMLR...)? -> (venue str, forum id)."""
    url = ('https://api2.openreview.net/notes/search?' + urllib.parse.urlencode(
        {'term': title[:200], 'type': 'terms', 'content': 'all', 'source': 'forum', 'limit': 5}))
    data, err = get_json(url, retries=1)
    if err:
        return None
    for note in data.get('notes', []):
        content = note.get('content') or {}
        t = (content.get('title') or {}).get('value', '')
        v = (content.get('venue') or {}).get('value', '')
        if title_sim(t, title) >= 0.93 and re.search(r'poster|oral|spotlight|accept|notable|top|tmlr', v, re.I) \
                and not re.search(r'submi|withdraw|reject|desk', v, re.I):
            return v, note.get('forum') or note.get('id')
    return None


def _s2_batch(arxiv_ids):
    if not arxiv_ids or not os.environ.get('S2_API_KEY'):
        return {}  # keyless Semantic Scholar is almost always rate-limited; OpenReview/OpenAlex cover it
    data, err = get_json('https://api.semanticscholar.org/graph/v1/paper/batch?fields='
                         'venue,publicationVenue,externalIds,year,publicationTypes',
                         {**_s2_headers(), 'Content-Type': 'application/json'},
                         data=json.dumps({'ids': [f'ARXIV:{a}' for a in arxiv_ids]}), retries=1)
    if err or not isinstance(data, list):
        return {}
    return {a: p for a, p in zip(arxiv_ids, data) if p}


def _find_published(p, s2info):
    """Look for the peer-reviewed / accepted version of preprint record p. -> record or None."""
    clean = re.sub(r'[^\w\s\-]', ' ', p['title'])[:250]
    data, err = openalex('works', {'filter': f'title.search:{clean},type:!preprint', 'per-page': 8,
                                   'select': OA_FIELDS})
    if not err:
        for w in data.get('results', []):
            r = work_to_record(w)
            if r['status'] == 'published' and title_sim(r['title'], p['title']) >= 0.92:
                return r
    info = s2info.get(p.get('arxiv')) or {}
    venue = (info.get('publicationVenue') or {}).get('name') or info.get('venue') or ''
    if venue and not re.search(r'arxiv|biorxiv|medrxiv|ssrn', venue, re.I):
        doi = (info.get('externalIds') or {}).get('DOI')
        if doi and not doi.lower().startswith('10.48550'):
            hits = _oa_by_dois([doi])
            if hits and hits[0]['status'] == 'published':
                return hits[0]
        reg = venues.registry()
        if reg.match_names([venue]) or reg.match_short(venue):
            q = dict(p, status='published', venue_hint=venue, venue_hint_kind='s2')
            q['notes'] = p['notes'] + [f'published at {venue} (Semantic Scholar); OpenAlex has only the preprint']
            return q
    orv = _openreview_lookup(p['title'])
    if orv:
        q = dict(p, status='accepted', venue_hint=orv[0], venue_hint_kind='openreview',
                 landing=f'https://openreview.net/forum?id={orv[1]}', openreview=orv[1])
        q['notes'] = p['notes'] + [f'accepted: {orv[0]} (OpenReview)']
        return q
    return None


def _merge_into(pub, pre):
    pub['arxiv'] = pub.get('arxiv') or pre.get('arxiv')
    pub['pdfs'] = pub['pdfs'] + [x for x in pre['pdfs'] if x not in pub['pdfs']]
    pub['urls'] = pub['urls'] + [u for u in pre['urls'] if u not in pub['urls']]
    pub['is_oa'] = pub['is_oa'] or pre['is_oa']
    if pre.get('arxiv'):
        pub['notes'].append(f"preprint arXiv:{pre['arxiv']} resolved to this published version")
    return pub


def resolve_preprints(records, max_remote=10):
    """Replace preprints by published versions; returns (records, unresolved_preprints)."""
    published = {norm(r['title']): r for r in records if r['status'] != 'preprint'}
    keep, pending = [r for r in records if r['status'] != 'preprint'], []
    for p in (r for r in records if r['status'] == 'preprint'):
        twin = published.get(norm(p['title']))
        if twin:
            _merge_into(twin, p)
        else:
            pending.append(p)
    pending.sort(key=lambda r: -(r.get('relevance') or 0))
    remote, rest = pending[:max_remote], pending[max_remote:]
    s2info = _s2_batch([p['arxiv'] for p in remote if p.get('arxiv')])
    with cf.ThreadPoolExecutor(5) as ex:
        found = list(ex.map(lambda p: _find_published(p, s2info), remote))
    unresolved = rest
    seen = {norm(r['title']) for r in keep}
    for p, pub in zip(remote, found):
        if pub is None:
            unresolved.append(p)
            continue
        if pub is not p and pub.get('openalex') != p.get('openalex'):
            pub = _merge_into(pub, p)
            pub['relevance'] = p.get('relevance')
        if norm(pub['title']) not in seen:
            keep.append(pub)
            seen.add(norm(pub['title']))
    return keep, unresolved


def influential(rec, pol):
    cpy = rec['citations'] / years_since(rec.get('date'), rec.get('year'))
    return (rec['citations'] >= pol['preprint_min_citations']
            and cpy >= pol['preprint_min_citations_per_year']), cpy


def priority(rec, pol):
    """-> (rank 1-6, promoted) of a classified record; see PRIORITY."""
    v = rec['venue']
    tier, journal = v['tier'], v.get('type') == 'journal'
    rank = {'A': 2 if journal else 1, 'B': 3, 'P': 4}.get(tier, 5 if journal else 6)
    promoted = rank in (3, 5, 6) and rec.get('citations', 0) >= pol.get('promote_min_citations', 1000)
    rec['priority'], rec['promoted'] = rank, promoted
    return rank, promoted


def priority_cell(rec):
    return f"{rec['priority']}{'*' if rec.get('promoted') else ''}"


def readable(rec):
    return bool(rec.get('is_oa') or rec.get('arxiv') or rec.get('pmcid')
                or rec.get('venue_hint_kind') == 'openreview')


# --------------------------------------------------------------------------------------- search

def search(query, fields=None, years=None, venue_list=None, min_tier=None, preprints='influential',
           sort='relevance', limit=10):
    reg = venues.registry()
    pol = reg.policy
    min_tier = (min_tier or pol['default_min_tier']).upper()
    lo, hi = parse_years(years, pol['default_years_back'])
    fields = [f.strip().lower() for f in (fields or []) if f.strip()]
    base = f'publication_year:{lo}-{hi},type:{TYPES},is_retracted:false'
    warnings = []

    if venue_list:
        wanted = {v.strip().lower() for v in venue_list if v.strip()}
        sel = [v for v in reg.venues if v['abbr'].lower() in wanted or norm(v['name']) in wanted]
        unknown = wanted - {v['abbr'].lower() for v in sel} - {norm(v['name']) for v in sel}
        if unknown:
            warnings.append(f'unknown venue(s) {sorted(unknown)} — see lit_venues list')
    else:
        sel = reg.venues_for(fields, min_tier if min_tier != 'C' else 'B')
    ids = sorted({sid for v in sel for sid in v['source_ids']})
    tasks = [(f'{base},locations.source.id:' + '|'.join(ids[k:k + 60]), 50 if len(ids) <= 60 else 40)
             for k in range(0, len(ids), 60)]
    if any(v.get('host') == 'lncs' for v in sel):
        tasks.append((f'{base},locations.source.id:{LNCS}', 30))
    if not venue_list:
        tasks.append((base, 50))
    if not ids and venue_list:
        warnings.append('selected venues have no cached OpenAlex source ids (see venues refresh) — '
                        'falling back to an open search filtered by name')
        tasks.append((base, 50))

    with cf.ThreadPoolExecutor(6) as ex:
        futs = [ex.submit(_oa_search, query, f, n) for f, n in tasks]
        s2fut = ex.submit(_s2_candidates, query, (lo, hi))
        pool = []
        for fut in futs:
            recs, err = fut.result()
            pool += recs
            if err:
                warnings.append(f'OpenAlex: {err}')
        s2dois = s2fut.result()
    if s2dois:
        have = {r['doi'].lower() for r in pool if r['doi']}
        extra = _oa_by_dois([d for d in s2dois if d.lower() not in have])
        rank = {d.lower(): i for i, d in enumerate(s2dois)}
        top_rel = max([r['relevance'] or 0 for r in pool] + [1])
        for r in extra:
            key = (r['doi'] or f"10.48550/arxiv.{r['arxiv']}").lower()
            r['relevance'] = top_rel * (0.9 - 0.4 * rank.get(key, len(s2dois)) / max(1, len(s2dois)))
        pool += extra

    uniq = {}
    for r in pool:
        k = r['openalex'] or norm(r['title'])
        if k not in uniq or (r.get('relevance') or 0) > (uniq[k].get('relevance') or 0):
            uniq[k] = r
    records = [r for r in uniq.values() if not r['retracted'] and r['title']]
    records, unresolved = resolve_preprints(records)

    venues.prefetch(records + unresolved)
    excluded = {'unpublished/low-impact preprints': 0, f'below tier {min_tier}': 0,
                'closed-access journal below tier A': 0, 'outside selected venues/fields': 0}
    oa_pol = pol.get('open_access', {})
    closed_min = oa_pol.get('closed_journal_min_tier', 'A')
    results, flagged = [], []
    for r in records:
        r['venue'] = venues.classify(r)
        r['readable'] = readable(r)
        v = r['venue']
        if venue_list and v['abbr'] not in {s['abbr'] for s in sel}:
            excluded['outside selected venues/fields'] += 1
            continue
        if fields and v['fields'] and not set(fields) & set(v['fields']):
            excluded['outside selected venues/fields'] += 1
            continue
        if venues.TIER_RANK[v['tier']] < venues.TIER_RANK[min_tier]:
            excluded[f'below tier {min_tier}'] += 1
            continue
        if v['type'] == 'journal' and not r['readable'] and \
                venues.TIER_RANK[v['tier']] < venues.TIER_RANK[closed_min]:
            excluded['closed-access journal below tier A'] += 1
            continue
        results.append(r)
    for p in unresolved:
        p['venue'] = venues.classify(p)
        p['readable'] = readable(p)
        ok, cpy = influential(p, pol)
        p['cites_per_year'] = round(cpy)
        if preprints == 'all' or (preprints == 'influential' and ok):
            flagged.append(p)
        else:
            excluded['unpublished/low-impact preprints'] += 1

    top_rel = max([r.get('relevance') or 0 for r in results + flagged] + [1e-9])
    boost = oa_pol.get('rank_boost', 1.15)
    for r in results + flagged:
        rel = ((r.get('relevance') or 0) / top_rel) ** 0.5  # compress: exact-title hits shouldn't swamp tier
        rank, promoted = priority(r, pol)
        r['score'] = rel * PRIORITY_W[1 if promoted else rank] * (boost if r['readable'] else 1.0)
    keyf = {'relevance': lambda r: -r['score'], 'recent': lambda r: r.get('date') or '',
            'citations': lambda r: -r['citations'], 'impact': lambda r: -(r.get('fwci') or 0),
            'priority': lambda r: (1 if r.get('promoted') else r['priority'], -r['score'])}
    rev = sort == 'recent'
    results.sort(key=keyf.get(sort, keyf['relevance']), reverse=rev)
    flagged.sort(key=lambda r: -r['citations'])
    return {'query': query, 'years': f'{lo}-{hi}', 'fields': fields or ['all'], 'min_tier': min_tier,
            'preprints': preprints, 'sort': sort, 'results': results[:limit],
            'preprint_exceptions': flagged[:5], 'excluded': {k: v for k, v in excluded.items() if v},
            'candidates': len(records) + len(unresolved), 'warnings': warnings}


# -------------------------------------------------------------------------------------- resolve

def _url_to_ident(url):
    body, err, meta = http(url, retries=1, max_bytes=3_000_000)
    if err:
        return None
    for name in ('citation_doi', 'dc.identifier', 'prism.doi'):
        m = re.search(rf'<meta[^>]+name="{name}"[^>]+content="([^"]+)"', body, re.I)
        if m and '10.' in m.group(1):
            return 'doi:' + m.group(1)[m.group(1).index('10.'):]
    m = re.search(r'<meta[^>]+name="citation_title"[^>]+content="([^"]+)"', body, re.I)
    return m.group(1) if m else None


def lookup(ident):
    """Identifier -> raw record (no classification)."""
    kind, val = parse_id(ident)
    if kind == 'doi':
        data, err = openalex(f'works/doi:{val}', {'select': OA_FIELDS})
        return (work_to_record(data), None) if not err else (None, f'DOI not found in OpenAlex ({err})')
    if kind == 'arxiv':
        data, err = openalex(f'works/doi:10.48550/arxiv.{val}', {'select': OA_FIELDS})
        if not err:
            return work_to_record(data), None
        body, err2, _ = http(f'https://export.arxiv.org/api/query?id_list={val}')
        m = re.search(r'<entry>.*?<title>(.*?)</title>', body or '', re.S)
        return lookup(re.sub(r'\s+', ' ', m.group(1))) if m else (None, f'arXiv {val}: {err2 or err}')
    if kind == 'openalex':
        data, err = openalex(f'works/{val}', {'select': OA_FIELDS})
        return (work_to_record(data), None) if not err else (None, err)
    if kind in ('pmid', 'pmcid'):
        data, err = openalex(f'works/{kind}:{val}', {'select': OA_FIELDS})
        return (work_to_record(data), None) if not err else (None, err)
    if kind == 'openreview':
        data, err = get_json(f'https://api2.openreview.net/notes?id={val}')
        notes = (data or {}).get('notes') or []
        if not notes:
            return None, f'OpenReview {val}: {err or "not found"}'
        return lookup((notes[0]['content'].get('title') or {}).get('value', ''))
    if kind == 'url':
        alt = _url_to_ident(val)
        return lookup(alt) if alt else (None, 'no DOI/title metadata on that page')
    if kind in ('file', 'zotero'):
        return None, f'{kind}: identifiers are only valid for lit_read'
    clean = re.sub(r'[^\w\s\-]', ' ', val)[:250]
    data, err = openalex('works', {'search': clean, 'per-page': 10, 'select': OA_FIELDS})
    if err:
        return None, err
    cands = [work_to_record(w) for w in data.get('results', [])]
    cands = [c for c in cands if title_sim(c['title'], val) >= 0.85] or cands[:1]
    if not cands:
        return None, 'no match'
    cands.sort(key=lambda c: (title_sim(c['title'], val) < 0.97, c['status'] == 'preprint', -c['citations']))
    return cands[0], None


def resolve(ident):
    """Identifier -> classified record, upgraded to the published version when possible."""
    rec, err = lookup(ident)
    if err:
        return None, err
    pol = venues.registry().policy
    if rec['status'] == 'preprint':
        recs, unresolved = resolve_preprints([rec], max_remote=1)
        rec = recs[0] if recs else unresolved[0]
    venues.prefetch([rec])
    rec['venue'] = venues.classify(rec)
    rec['readable'] = readable(rec)
    priority(rec, pol)
    if rec['venue']['tier'] == 'P':
        ok, cpy = influential(rec, pol)
        rec['influential'], rec['cites_per_year'] = ok, round(cpy)
    return rec, None


# ----------------------------------------------------------------------------------- formatting

def _venue_cell(r):
    v = r['venue']
    label = v['abbr'] or v['name'][:38]
    if r.get('status') == 'accepted':
        label += ' (accepted)'
    return f"{label} {r.get('year') or ''}".strip()


def _authors(r, n=2):
    names = [a['name'] for a in r['authors'] if a.get('name')]
    return ', '.join(names[:n]) + (' et al.' if len(names) > n else '')


def to_markdown(res):
    out = [f"**{res['query']}** · years {res['years']} · fields {','.join(res['fields'])} · "
           f"min tier {res['min_tier']} · preprints {res['preprints']} · sort {res['sort']} "
           f"· {res['candidates']} candidates screened"]
    rows = res['results']
    if rows:
        out += ['', '| # | prio | tier | venue | title | authors | cites | OA | id |',
                '|:-|:-|:-|:-|:-|:-|-:|:-|:-|']
        for i, r in enumerate(rows, 1):
            out.append(f"| {i} | {priority_cell(r)} | {r['venue']['tier']} | {_venue_cell(r)} | {r['title'][:95]} | {_authors(r)} "
                       f"| {r['citations']} | {'yes' if r['readable'] else 'no'} | {best_id(r)} |")
        out.append('')
        for i, r in enumerate(rows, 1):
            notes = f" _({'; '.join(r['notes'])})_" if r['notes'] else ''
            out.append(f"[{i}] {r['venue']['basis']}.{notes} {r['abstract'][:300]}")
    else:
        out.append('\nNo peer-reviewed results passed the filters.')
    if res['preprint_exceptions']:
        out += ['', '**Preprint exceptions** — no peer-reviewed version found; cite only if unavoidable:',
                '| # | title | authors | year | cites (/yr) | id |', '|:-|:-|:-|:-|-:|:-|']
        for i, p in enumerate(res['preprint_exceptions'], 1):
            out.append(f"| P{i} | {p['title'][:95]} | {_authors(p)} | {p.get('year')} | "
                       f"{p['citations']} ({p.get('cites_per_year')}) | {best_id(p)} |")
    out.append('\nprio (adoption order): ' + ', '.join(f'{k} {v}' for k, v in PRIORITY.items())
               + '. * = >= 1,000 citations below top tier: may be adopted ahead of its rank when it fits the claim.')
    if res['excluded']:
        out.append('\nExcluded: ' + '; '.join(f'{v} {k}' for k, v in res['excluded'].items()))
    for w in res['warnings']:
        out.append(f'WARNING: {w}')
    out.append('\nNext: read the full text with `lit_search.py read "<id>"` or the lit_read tool. '
               'Abstract snippets are not evidence.')
    return '\n'.join(out)


def record_markdown(rec, zotero_json=False):
    v = rec['venue']
    lines = [f"# {rec['title']}",
             f"{_authors(rec, 6)} — {v['name']}{' (' + v['abbr'] + ')' if v['abbr'] else ''} {rec.get('year') or ''}",
             f"tier {v['tier']} ({v['basis']}) · priority {priority_cell(rec)} ({PRIORITY[rec['priority']]}"
             + (', promoted by citations' if rec.get('promoted') else '') + f") · status {rec['status']} · cites {rec['citations']}"
             + (f" · FWCI {rec['fwci']:.1f}" if rec.get('fwci') else '')
             + f" · readable {'yes' if rec['readable'] else 'no'}",
             'ids: ' + ' '.join(f'{k}:{rec[k]}' for k in ('doi', 'arxiv', 'openalex', 'pmid', 'pmcid') if rec.get(k)),
             f"landing: {rec.get('landing') or '-'}"]
    if rec.get('notes'):
        lines.append('notes: ' + '; '.join(rec['notes']))
    if v['tier'] == 'P':
        lines.append(('INFLUENTIAL preprint' if rec.get('influential') else 'LOW-IMPACT preprint — do not cite')
                     + f" ({rec['citations']} cites, ~{rec.get('cites_per_year')}/yr); no peer-reviewed version found.")
    if rec.get('abstract'):
        lines.append('\n' + rec['abstract'][:1500])
    if zotero_json:
        import lit_zotero
        lines.append('\nZotero item:\n```json\n' + json.dumps(lit_zotero.to_zotero(rec), ensure_ascii=False, indent=1) + '\n```')
    return '\n'.join(lines)


# -------------------------------------------------------------------------------------------- CLI

def _opts(args, spec):
    out, rest = {}, []
    while args:
        a = args.pop(0)
        if a.startswith('--') and a[2:] in spec:
            out[a[2:]] = True if spec[a[2:]] is bool else args.pop(0)
        else:
            rest.append(a)
    return out, rest


def main(argv):
    if len(argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 64
    cmd, args = argv[1], argv[2:]
    if cmd == 'search':
        o, rest = _opts(args, {'fields': str, 'years': str, 'venues': str, 'min-tier': str, 'preprints': str,
                               'sort': str, 'limit': str, 'json': bool})
        res = search(' '.join(rest), (o.get('fields') or '').split(',') if o.get('fields') else None,
                     o.get('years'), o['venues'].split(',') if o.get('venues') else None, o.get('min-tier'),
                     o.get('preprints', 'influential'), o.get('sort', 'relevance'), int(o.get('limit', 10)))
        if o.get('json'):
            print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
        else:
            print(to_markdown(res))
    elif cmd == 'resolve':
        o, rest = _opts(args, {'zotero': bool})
        rec, err = resolve(' '.join(rest))
        print(f'ERROR: {err}' if err else record_markdown(rec, bool(o.get('zotero'))))
    elif cmd == 'read':
        import lit_read
        o, rest = _opts(args, {'offset': str, 'max-chars': str, 'section': str, 'refresh': bool})
        print(lit_read.read(' '.join(rest), int(o.get('offset', 0)), int(o.get('max-chars', 20000)),
                            o.get('section'), bool(o.get('refresh'))))
    elif cmd == 'venues':
        sub = args[0] if args else 'list'
        if sub == 'list':
            print(venues.list_venues(args[1] if len(args) > 1 else None))
        elif sub == 'check':
            print(venues.check_venue(' '.join(args[1:])))
        elif sub == 'refresh':
            print(venues.refresh(verbose='-v' in args))
        else:
            age = venues.auto_age_days()
            print(f"cached data age: {'%.1f days' % age if age is not None else 'missing'}; JCR entries: {len(venues.load_jcr())}")
    else:
        print(__doc__.strip(), file=sys.stderr)
        return 64
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
