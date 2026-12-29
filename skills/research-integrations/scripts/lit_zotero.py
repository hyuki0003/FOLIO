#!/usr/bin/env python3
"""Record -> Zotero item JSON (Zotero Web API v3 schema), stdlib only.

Picks the right item type (conferencePaper / journalArticle / preprint), fills the venue fields
citation styles need (proceedingsTitle + conferenceName, publicationTitle + volume/issue/pages,
repository + archiveID) and splits author names. Crossref metadata is used when the paper has a
publisher DOI (authoritative given/family names, container titles, pages, ISSN/ISBN, event).
arXiv DOIs are never used as the DOI of a published item.
"""
import datetime as dt
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lit_core import JsonCache, get_json, strip_tags  # noqa: E402

_XREF = JsonCache('crossref', 90)
PARTICLES = {'van', 'von', 'der', 'den', 'de', 'del', 'della', 'di', 'da', 'du', 'la', 'le', 'dos', 'das', 'ter', 'bin', 'al'}


def crossref(doi):
    if not doi or doi.lower().startswith('10.48550/'):
        return None
    hit = _XREF.get(doi.lower())
    if hit is not None:
        return hit or None
    data, err = get_json('https://api.crossref.org/works/' + urllib.parse.quote(doi), retries=1)
    msg = (data or {}).get('message') if not err else None
    _XREF.put(doi.lower(), msg or {})
    _XREF.save()
    return msg


def split_name(full):
    parts = (full or '').replace(',', ' ').split()
    if len(parts) < 2:
        return {'creatorType': 'author', 'name': full or ''}
    i = len(parts) - 1
    while i > 1 and parts[i - 1].lower() in PARTICLES:
        i -= 1
    return {'creatorType': 'author', 'firstName': ' '.join(parts[:i]), 'lastName': ' '.join(parts[i:])}


def arxiv_authors(arxiv_id):
    """Author names exactly as printed on the paper (OpenAlex sometimes flips East-Asian names)."""
    hit = _XREF.get('arxiv:' + arxiv_id)
    if hit is not None:
        return hit
    from lit_core import http
    body, err, _ = http(f'https://export.arxiv.org/api/query?id_list={arxiv_id}', retries=1)
    names = re.findall(r'<author>\s*<name>([^<]+)</name>', body or '')
    _XREF.put('arxiv:' + arxiv_id, names)
    _XREF.save()
    return names


def _creators(rec, xr):
    if not (xr and xr.get('author')) and rec.get('arxiv'):
        names = arxiv_authors(rec['arxiv'])
        if names:
            return [split_name(n) for n in names]
    if xr and xr.get('author'):
        out = []
        for a in xr['author']:
            if a.get('family'):
                out.append({'creatorType': 'author', 'firstName': a.get('given', ''), 'lastName': a['family']})
            elif a.get('name'):
                out.append({'creatorType': 'author', 'name': a['name']})
        if out:
            return out
    return [split_name(a['name']) for a in rec.get('authors', []) if a.get('name')]


def _pages(rec, xr):
    if xr and xr.get('page'):
        return xr['page'].replace('--', '-')
    b = rec.get('biblio') or {}
    if b.get('first_page'):
        return b['first_page'] + (f"-{b['last_page']}" if b.get('last_page') and b['last_page'] != b['first_page'] else '')
    return ''


def _first(xs):
    return (xs or [''])[0] if isinstance(xs, list) else (xs or '')


def item_type(rec, xr=None):
    v = rec.get('venue') or {}
    if v.get('tier') == 'P' or rec.get('status') == 'preprint' and not rec.get('venue_hint'):
        return 'preprint'
    xt = (xr or {}).get('type', '')
    if v.get('type') == 'conference' or xt == 'proceedings-article' or rec.get('status') == 'accepted':
        return 'conferencePaper'
    if rec['source'].get('type') == 'book series' and re.search(r'conference|proceedings|symposium|workshop',
                                                                  rec.get('parent', ''), re.I):
        return 'conferencePaper'
    if v.get('type') == 'journal' or rec['source'].get('type') == 'journal' or xt == 'journal-article':
        return 'journalArticle'
    return 'conferencePaper' if rec['source'].get('type') == 'conference' else 'journalArticle'


def to_zotero(rec, tags=None, collections=None):
    """Build a Zotero item dict from a classified record (lit_search.resolve output)."""
    xr = crossref(rec.get('doi'))
    v = rec.get('venue') or {}
    typ = item_type(rec, xr)
    year = rec.get('year') or ''
    url = (f"https://doi.org/{rec['doi']}" if rec.get('doi')
           else rec.get('landing') or (f"https://arxiv.org/abs/{rec['arxiv']}" if rec.get('arxiv') else ''))
    abstract = strip_tags((xr or {}).get('abstract') or '') or rec.get('abstract', '')
    extra = []  # stays empty: Zotero exports `extra` as BibTeX `note`, which styles print
    item = {'itemType': typ, 'title': rec['title'], 'creators': _creators(rec, xr),
            'abstractNote': abstract[:10000], 'date': rec.get('date') or str(year), 'url': url,
            'libraryCatalog': 'OpenAlex' + (' / Crossref' if xr else ''), 'extra': '\n'.join(extra),
            'tags': [{'tag': t} for t in dict.fromkeys(
                ([f"tier:{v['tier']}"] if v.get('tier') else [])
                + ([f"venue:{v['abbr']}"] if v.get('abbr') else [])
                + (['preprint:influential'] if v.get('tier') == 'P' else [])
                + list(tags or []))]}
    if collections:
        item['collections'] = list(collections)
    if typ == 'preprint':
        item.update({'repository': 'arXiv' if rec.get('arxiv') else rec['source'].get('name', ''),
                     'archiveID': f"arXiv:{rec['arxiv']}" if rec.get('arxiv') else '',
                     'DOI': f"10.48550/arXiv.{rec['arxiv']}" if rec.get('arxiv') else rec.get('doi', '')})
        return item
    item['DOI'] = rec.get('doi', '')
    if typ == 'conferencePaper':
        container = [c for c in (xr or {}).get('container-title', []) if c]
        lncs = any('lecture notes' in c.lower() for c in container) or 'lecture notes' in rec['source'].get('name', '').lower()
        proceedings = next((c for c in container if 'lecture notes' not in c.lower()), '') \
            or (rec.get('parent') or '').split('; ')[0] or v.get('name') or rec['source'].get('name', '')
        event = (xr or {}).get('event') or {}
        conf_name = event.get('name') or (f"{v['name']} ({v['abbr']} {year})" if v.get('abbr') else v.get('name', ''))
        if rec.get('status') == 'accepted' and rec.get('venue_hint'):
            conf_name = f"{v.get('name') or ''} ({rec['venue_hint']})".strip()
        item.update({'proceedingsTitle': proceedings, 'conferenceName': conf_name,
                     'place': event.get('location', ''), 'publisher': (xr or {}).get('publisher') or rec['source'].get('publisher', ''),
                     'pages': _pages(rec, xr), 'series': 'Lecture Notes in Computer Science' if lncs else '',
                     'volume': (xr or {}).get('volume', '') if lncs else '', 'ISBN': _first((xr or {}).get('ISBN'))})
    else:
        item.update({'publicationTitle': _first((xr or {}).get('container-title')) or v.get('name') or rec['source'].get('name', ''),
                     'journalAbbreviation': _first((xr or {}).get('short-container-title')) or v.get('abbr', ''),
                     'volume': (xr or {}).get('volume') or (rec.get('biblio') or {}).get('volume') or '',
                     'issue': (xr or {}).get('issue') or (rec.get('biblio') or {}).get('issue') or '',
                     'pages': _pages(rec, xr), 'ISSN': rec['source'].get('issn_l') or _first((xr or {}).get('ISSN'))})
    return {k: val for k, val in item.items() if val not in (None, '') or k in ('title', 'itemType')}


def provenance_note(rec):
    """HTML child note with ids, venue tier and citation snapshot (kept out of the bibliography)."""
    v = rec.get('venue') or {}
    rows = [('Venue tier', f"{v.get('tier')} — {v.get('abbr') or v.get('name')} ({v.get('basis')})"),
            ('Status', rec.get('status', '')),
            ('Citations', f"{rec.get('citations', 0)} (OpenAlex, {dt.date.today().isoformat()})"
                          + (f", FWCI {rec['fwci']:.1f}" if rec.get('fwci') else '')),
            ('OpenAlex', rec.get('openalex', '')), ('arXiv', rec.get('arxiv', '')),
            ('PMID', rec.get('pmid', '')), ('PMCID', rec.get('pmcid', ''))]
    rows += [('Note', n) for n in rec.get('notes') or []]
    items = ''.join(f'<li><b>{k}:</b> {html_escape(str(val))}</li>' for k, val in rows if val)
    return f'<h3>Literature MCP provenance</h3><ul>{items}</ul>'


def html_escape(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
