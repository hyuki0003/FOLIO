#!/usr/bin/env python3
"""Literature MCP server — zero-dependency JSON-RPC 2.0 over stdio.

Top-tier-first search, published-version resolution, full-text reading and venue tiering, built
on lit_search.py / lit_read.py / lit_venues.py (see their docstrings for the policy).

Tools:
  lit_search   search peer-reviewed literature, flagship venues first, preprints filtered
  lit_resolve  identifier -> published version, venue tier, ids, Zotero-ready item JSON
  lit_read     read a paper's full text (paged, with outline), cached in the user's data folder
  lit_venues   list / check / explicitly refresh the venue registry (CORE + OpenAlex)
  lit_fetch    fetch a URL and return the first part of the body
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lit_search as core  # noqa: E402
import lit_venues  # noqa: E402

PROTOCOL = '2024-11-05'
FIELDS = ['ml', 'cv', 'nlp', 'speech', 'sp', 'ai', 'dm', 'hci', 'robotics', 'med', 'neuro', 'multi']

TOOLS = [
    {
        'name': 'lit_search',
        'description': (
            'Search PEER-REVIEWED literature, top-tier venues first. Venues are recognized '
            'year-agnostically (CVPR/ICCV/ECCV, NeurIPS/ICML/ICLR, ACL/EMNLP/NAACL, ICASSP/Interspeech, '
            'AAAI/IJCAI, KDD/WWW/SIGIR, CHI/IMWUT, ICRA/CoRL, MICCAI, flagship journals; others via JCR '
            'export or OpenAlex lists). Tier A = flagship, B = strong, C = other. arXiv/bioRxiv '
            'preprints are replaced by their published/accepted version when one exists; otherwise '
            'listed separately if influential (defaults: >= 1,000 total and >= 50 per year). Each row has an adoption '
            'priority: 1 top-tier conference, 2 top-tier journal, 3 mid/upper-tier venue, 4 preprint >= 1,000 '
            'citations, 5 lower-tier journal, 6 lower-tier conference; * marks a non-top-tier paper with '
            '>= 1,000 citations that may be adopted ahead of its rank when it fits. Readable (open-access) papers rank '
            'higher; closed-access journal papers only from tier A. Defaults: last 5 years, min_tier B. '
            'Returns a table with ids for lit_read / zotero_add. Abstracts are not evidence — read first.'),
        'inputSchema': {
            'type': 'object',
            'properties': {
                'query': {'type': 'string'},
                'fields': {'type': 'array', 'items': {'type': 'string', 'enum': FIELDS},
                           'description': 'restrict the venue-filtered search to these fields'},
                'years': {'type': 'string', 'description': 'YYYY, YYYY-YYYY or YYYY- (default: last 5 years)'},
                'venues': {'type': 'array', 'items': {'type': 'string'},
                           'description': 'only these venues (abbreviations, e.g. ["CVPR","ICCV"])'},
                'min_tier': {'type': 'string', 'enum': ['A', 'B', 'C']},
                'preprints': {'type': 'string', 'enum': ['none', 'influential', 'all'],
                              'description': 'unpublished preprints: influential (default) lists highly '
                                             'cited ones separately'},
                'sort': {'type': 'string', 'enum': ['relevance', 'priority', 'recent', 'citations', 'impact'],
                         'description': 'relevance (default) weights relevance by adoption priority; priority '
                                        'orders by priority first'},
                'limit': {'type': 'integer', 'minimum': 1, 'maximum': 30},
            },
            'required': ['query'],
        },
    },
    {
        'name': 'lit_resolve',
        'description': ('Resolve one paper (DOI, arXiv id, OpenAlex id, OpenReview/landing URL or exact '
                        'title) to its peer-reviewed version: venue + tier + basis, status '
                        '(published/accepted/preprint), citations, ids, abstract. zotero=true also '
                        'shows the exact Zotero item that zotero_add would create.'),
        'inputSchema': {'type': 'object',
                        'properties': {'id': {'type': 'string'}, 'zotero': {'type': 'boolean'}},
                        'required': ['id']},
    },
    {
        'name': 'lit_read',
        'description': ('Read a paper\'s FULL TEXT, paged. id: DOI / arXiv / OpenAlex / URL / title, '
                        '"file:/path/x.pdf", or "zotero:<attachmentKey>". Uses only legitimate access: '
                        'a PDF in Zotero (e.g. saved via Zotero Connector), PubMed Central, publisher/venue '
                        'open-access PDF, arXiv HTML/PDF. Returns an outline with offsets; continue with '
                        'offset=… or jump with section="Method". Downloads stay under FOLIO_RESEARCH_HOME.'),
        'inputSchema': {'type': 'object',
                        'properties': {'id': {'type': 'string'},
                                       'offset': {'type': 'integer', 'minimum': 0},
                                       'max_chars': {'type': 'integer', 'minimum': 1000, 'maximum': 60000},
                                       'section': {'type': 'string'},
                                       'refresh': {'type': 'boolean'}},
                        'required': ['id']},
    },
    {
        'name': 'lit_venues',
        'description': ('Venue registry: action=list (optionally field=…) shows tiers; action=check '
                        'name="IEEE Sensors Journal" or an ISSN explains how a venue is tiered right now '
                        '(curated / JCR / OpenAlex lists and metrics); action=refresh re-pulls OpenAlex '
                        'source ids + the newest CORE ranking on explicit request; '
                        'action=status shows data freshness.'),
        'inputSchema': {'type': 'object',
                        'properties': {'action': {'type': 'string', 'enum': ['list', 'check', 'refresh', 'status']},
                                       'field': {'type': 'string', 'enum': FIELDS},
                                       'name': {'type': 'string'}},
                        'required': ['action']},
    },
    {
        'name': 'lit_fetch',
        'description': ('Fetch a URL and return the first part of the body (verify a link, skim a landing '
                        'page). For reading papers use lit_read.'),
        'inputSchema': {'type': 'object',
                        'properties': {'url': {'type': 'string'},
                                       'max_chars': {'type': 'integer', 'minimum': 200, 'maximum': 20000}},
                        'required': ['url']},
    },
]


def call_tool(name, a):
    if name == 'lit_search':
        res = core.search(a['query'], a.get('fields'), a.get('years'), a.get('venues'), a.get('min_tier'),
                          a.get('preprints', 'influential'), a.get('sort', 'relevance'), int(a.get('limit', 10)))
        return core.to_markdown(res)
    if name == 'lit_resolve':
        rec, err = core.resolve(a['id'])
        return f'ERROR: {err}' if err else core.record_markdown(rec, bool(a.get('zotero')))
    if name == 'lit_read':
        import lit_read
        return lit_read.read(a['id'], int(a.get('offset', 0)), int(a.get('max_chars', 20000)),
                             a.get('section'), bool(a.get('refresh')))
    if name == 'lit_venues':
        act = a.get('action', 'list')
        if act == 'list':
            return lit_venues.list_venues(a.get('field'))
        if act == 'check':
            return lit_venues.check_venue(a.get('name', ''))
        if act == 'refresh':
            return lit_venues.refresh(full=True)
        age = lit_venues.auto_age_days()
        return (f"cached venue data: {'%.1f days old' % age if age is not None else 'missing'}; "
                f"JCR entries loaded: {len(lit_venues.load_jcr())}")
    if name == 'lit_fetch':
        body, err, _ = core.http(a['url'])
        return f'FETCH ERROR: {err}' if err else body[: int(a.get('max_chars', 5000))]
    raise ValueError(f'unknown tool: {name}')


def reply(msg_id, result=None, error=None):
    out = {'jsonrpc': '2.0', 'id': msg_id}
    out['error' if error is not None else 'result'] = error if error is not None else result
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + '\n')
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        method, msg_id = msg.get('method'), msg.get('id')
        if method == 'initialize':
            reply(msg_id, {'protocolVersion': PROTOCOL, 'capabilities': {'tools': {}},
                           'serverInfo': {'name': 'literature', 'version': '2.0.0'}})
        elif method == 'notifications/initialized':
            continue
        elif method == 'ping':
            reply(msg_id, {})
        elif method == 'tools/list':
            reply(msg_id, {'tools': TOOLS})
        elif method == 'tools/call':
            params = msg.get('params') or {}
            try:
                text = call_tool(params.get('name'), params.get('arguments') or {})
                reply(msg_id, {'content': [{'type': 'text', 'text': text}]})
            except Exception as err:  # noqa: BLE001 — surface to client, keep serving
                reply(msg_id, {'content': [{'type': 'text', 'text': f'TOOL ERROR: {type(err).__name__}: {err}'}],
                               'isError': True})
        elif msg_id is not None:
            reply(msg_id, error={'code': -32601, 'message': f'method not found: {method}'})


if __name__ == '__main__':
    main()
