#!/usr/bin/env python3
"""Zotero integration — CLI and MCP server in one file, stdlib-only.

Connects the lab to the user's Zotero library via the Zotero Web API v3 (works headless from any
machine) or, with ZOTERO_LOCAL=1, the Zotero desktop local API (http://localhost:23119).

Configuration (environment variables only):
  ZOTERO_API_KEY    key from https://www.zotero.org/settings/keys (read; +write for `add`)
  ZOTERO_USER_ID    numeric userID shown on the same page
  ZOTERO_GROUP_ID   optional — use a group library instead of the personal one
  ZOTERO_LOCAL=1    optional — talk to the running Zotero desktop app instead of the web API

CLI usage (agents call this via Bash):
  zotero_mcp.py search "query" [--limit N] [--tag TAG]
  zotero_mcp.py item KEY                 # full metadata + children (attachments/notes)
  zotero_mcp.py fulltext KEY             # indexed full text of an attachment item
  zotero_mcp.py bibtex KEY[,KEY...]      # Review the export before merging with an existing .bib
  zotero_mcp.py collections
  zotero_mcp.py add --id <doi|arXiv|OpenAlex|title> [--collection NAME] [--attach link|pdf|none] [--tag T]...
                    [--allow-preprint] [--force]
  zotero_mcp.py add --title T [--doi D] [--url U] [--venue V] [--date YYYY] [--abstract A] [--tag T]...  (manual)
  zotero_mcp.py import-bib FILE.bib [--collection NAME] [--map OUT.json] [--delete-mismatch]
                                         # add every article/inproceedings entry (DOI first, else title), check that
                                         # the stored title matches the bib title, record bibkey -> Zotero key / citekey
  zotero_mcp.py serve                    # Optional MCP stdio server
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
API_VERSION = '3'


def config():
    local = os.environ.get('ZOTERO_LOCAL') == '1'
    base = 'http://localhost:23119/api' if local else 'https://api.zotero.org'
    gid, uid = os.environ.get('ZOTERO_GROUP_ID'), os.environ.get('ZOTERO_USER_ID')
    if local:
        prefix = f'{base}/users/0'
    elif gid:
        prefix = f'{base}/groups/{gid}'
    elif uid:
        prefix = f'{base}/users/{uid}'
    else:
        raise SystemExit(
            'Zotero not configured: set ZOTERO_USER_ID or ZOTERO_GROUP_ID in the environment '
            '(plus ZOTERO_API_KEY for private libraries), or set ZOTERO_LOCAL=1 for the desktop app.')
    return prefix, '' if local else os.environ.get('ZOTERO_API_KEY', '')


def request(url, data=None, method='GET', raw=False):
    prefix, key = config()
    headers = {'Zotero-API-Version': API_VERSION}
    if data is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(data).encode()
    req = urllib.request.Request(prefix + url, data=data, headers=headers, method=method)
    if key:
        req.add_unredirected_header('Authorization', f'Bearer {key}')
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            body = resp.read().decode('utf-8', 'replace')
            return (body if raw else json.loads(body or 'null')), None
    except urllib.error.HTTPError as err:
        hints = {403: 'invalid API key, or the key lacks access to this library',
                 404: 'not found — wrong library id or item key',
                 428: 'write requires If-Unmodified-Since-Version (library changed mid-write)'}
        return None, f'HTTP {err.code}: {hints.get(err.code, err.reason)}'
    except Exception as err:  # noqa: BLE001
        return None, f'{type(err).__name__} contacting Zotero (is Zotero running, if ZOTERO_LOCAL=1?)'


def brief(item):
    d = item.get('data', {})
    creators = [c.get('lastName') or c.get('name', '') for c in d.get('creators', [])]
    return {
        'key': item.get('key'),
        'type': d.get('itemType'),
        'title': d.get('title', ''),
        'creators': creators[:4],
        'date': d.get('date', ''),
        'venue': d.get('publicationTitle') or d.get('conferenceName') or d.get('bookTitle', ''),
        'doi': d.get('DOI', ''),
        'tags': [t['tag'] for t in d.get('tags', [])][:8],
        'abstract': (d.get('abstractNote') or '')[:300],
    }


def fmt(records):
    if not records:
        return 'No results.'
    lines = ['| key | title | creators | date | venue | doi |',
             '|:--|:--|:--|:--|:--|:--|']
    for r in records:
        lines.append(f"| {r['key']} | {r['title'][:80]} | {', '.join(r['creators'][:2])}"
                     f"{' et al.' if len(r['creators']) > 2 else ''} | {r['date'][:10]} "
                     f"| {r['venue'][:40]} | {r['doi']} |")
    lines.append('')
    lines += [f"[{r['key']}] {r['abstract']}" for r in records if r['abstract']]
    return '\n'.join(lines)


def search(query, limit=10, tag=None):
    params = {'q': query, 'qmode': 'everything', 'limit': limit,
              'itemType': '-attachment || note'}
    if tag:
        params['tag'] = tag
    body, err = request('/items/top?' + urllib.parse.urlencode(params))
    return (fmt([brief(i) for i in body]) if body else 'No results.') if not err else f'ERROR: {err}'


def item(key):
    body, err = request(f'/items/{key}')
    if err:
        return f'ERROR: {err}'
    out = [json.dumps(body.get('data', {}), indent=1, ensure_ascii=False)]
    children, cerr = request(f'/items/{key}/children')
    if children and not cerr:
        out.append('\nChildren (attachments/notes):')
        for c in children:
            d = c.get('data', {})
            out.append(f"- {c.get('key')} [{d.get('itemType')}] "
                       f"{d.get('title') or d.get('filename', '')} {d.get('contentType', '')}")
    return '\n'.join(out)


def fulltext(key):
    body, err = request(f'/items/{key}/fulltext')
    if err:
        return (f'ERROR: {err}\nNote: fulltext works on ATTACHMENT items — run '
                f'`item <parent-key>` first and use the PDF attachment child key.')
    return (body or {}).get('content', '(no indexed text)')[:60000]


def bibtex(keys):
    body, err = request('/items?' + urllib.parse.urlencode(
        {'itemKey': keys, 'format': 'bibtex'}), raw=True)
    return body if not err else f'ERROR: {err}'


def collections():
    body, err = request('/collections?limit=100')
    if err:
        return f'ERROR: {err}'
    return '\n'.join(f"- {c['key']}  {c['data'].get('name', '')}" for c in body) or '(none)'


def _raw(method, path, body=None, headers=None, absolute=False, auth=True):
    """Low-level call for file uploads/downloads (non-JSON bodies, no auto-redirect)."""
    prefix, key = config()
    url = path if absolute else prefix + path
    hdrs = {'Zotero-API-Version': API_VERSION, **(headers or {})}
    if key and auth:
        hdrs['Authorization'] = f'Bearer {key}'
    if isinstance(body, str):
        body = body.encode()

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with opener.open(req, timeout=120) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read(), dict(err.headers)
    except Exception as err:  # noqa: BLE001
        return 0, str(err).encode(), {}


def download_file(att_key):
    """Bytes of a stored attachment file (follows Zotero's redirect to its file storage)."""
    status, body, hdrs = _raw('GET', f'/items/{att_key}/file')
    if status in (301, 302, 303, 307) and hdrs.get('Location'):
        status, body, _ = _raw('GET', hdrs['Location'], absolute=True, auth=False)
    if status != 200:
        return None, f'HTTP {status} fetching attachment {att_key} (no stored file? linked attachments have none)'
    return body, None


def _norm_title(t):
    return re.sub(r'[^a-z0-9]+', ' ', (t or '').lower()).strip()


def find_existing(doi=None, title=None):
    """Key of an item already in the library with this DOI or the same normalized title."""
    if doi:
        body, err = request('/items/top?' + urllib.parse.urlencode({'q': doi, 'qmode': 'everything', 'limit': 10}))
        for it in body or []:
            if (it.get('data', {}).get('DOI') or '').lower() == doi.lower():
                return it['key']
    if title:
        body, err = request('/items/top?' + urllib.parse.urlencode({'q': title[:120], 'limit': 10}))
        for it in body or []:
            if _norm_title(it.get('data', {}).get('title')) == _norm_title(title):
                return it['key']
    return None


def find_pdf_attachment(doi=None, title=None):
    parent = find_existing(doi, title)
    if not parent:
        return None
    children, err = request(f'/items/{parent}/children')
    for c in children or []:
        d = c.get('data', {})
        if d.get('contentType') == 'application/pdf' and d.get('linkMode') in ('imported_file', 'imported_url'):
            return c['key']
    return None


def ensure_collection(name_or_key):
    if not name_or_key:
        return None, None
    body, err = request('/collections?limit=100')
    if err:
        return None, err
    for c in body or []:
        if c['key'] == name_or_key or c['data'].get('name', '').lower() == name_or_key.lower():
            return c['key'], None
    res, err = request('/collections', data=[{'name': name_or_key}], method='POST')
    ok = (res or {}).get('successful', {})
    return (list(ok.values())[0]['key'], None) if ok else (None, err or f'could not create collection: {res}')


def _create(items):
    body, err = request('/items', data=items, method='POST')
    if err:
        return None, f'{err} (writing requires an API key with write access to this library)'
    ok = (body or {}).get('successful', {})
    if ok:
        return list(ok.values())[0]['key'], None
    return None, f'FAILED: {json.dumps((body or {}).get("failed", {}))[:500]}'


def attach_link(parent, url, title='Full Text (open access)'):
    return _create([{'itemType': 'attachment', 'parentItem': parent, 'linkMode': 'linked_url',
                     'title': title, 'url': url, 'contentType': 'application/pdf' if url.endswith('.pdf') else ''}])


def upload_pdf(parent, data, filename):
    """Store a PDF file in Zotero (counts against the library owner's storage quota)."""
    import hashlib
    att, err = _create([{'itemType': 'attachment', 'parentItem': parent, 'linkMode': 'imported_file',
                         'title': 'Full Text PDF', 'contentType': 'application/pdf', 'filename': filename}])
    if err:
        return None, err
    form = urllib.parse.urlencode({'md5': hashlib.md5(data).hexdigest(), 'filename': filename,
                                   'filesize': len(data), 'mtime': int(time.time() * 1000)})
    st, body, _ = _raw('POST', f'/items/{att}/file', form,
                       {'Content-Type': 'application/x-www-form-urlencoded', 'If-None-Match': '*'})
    if st != 200:
        return None, f'upload authorization failed: HTTP {st} {body[:200]!r}'
    auth = json.loads(body)
    if auth.get('exists'):
        return att, None
    st, body, _ = _raw('POST', auth['url'], auth['prefix'].encode() + data + auth['suffix'].encode(),
                       {'Content-Type': auth['contentType']}, absolute=True, auth=False)
    if st not in (200, 201):
        return None, f'file upload failed: HTTP {st}'
    st, body, _ = _raw('POST', f'/items/{att}/file', urllib.parse.urlencode({'upload': auth['uploadKey']}),
                       {'Content-Type': 'application/x-www-form-urlencoded', 'If-None-Match': '*'})
    return (att, None) if st == 204 else (None, f'upload registration failed: HTTP {st}')


def _add_by_id(fields):
    import lit_search
    import lit_zotero
    rec, err = lit_search.resolve(fields['id'])
    if err:
        return f'ERROR: {err}'
    v = rec['venue']
    if v['tier'] == 'P' and not fields.get('allow_preprint'):
        why = 'influential' if rec.get('influential') else 'low-impact'
        return (f"REFUSED: {rec['title'][:80]} is an unpublished {why} preprint ({rec['citations']} cites). "
                'Policy: references should be peer-reviewed. Pass allow_preprint=true to save it anyway '
                '(it will be tagged preprint:influential).')
    if not fields.get('force'):
        dup = find_existing(rec.get('doi'), rec['title'])
        if dup:
            return f'exists: {dup}  {rec["title"][:70]} (pass force=true to add a duplicate)'
    coll, cerr = ensure_collection(fields.get('collection'))
    if cerr:
        return f'ERROR: collection: {cerr}'
    item = lit_zotero.to_zotero(rec, fields.get('tags'), [coll] if coll else None)
    key, err = _create([item])
    if err:
        return f'ERROR: {err}'
    msg = [f"added: {key}  [{item['itemType']}] {rec['title'][:70]} — {v['abbr'] or v['name'][:40]} "
           f"{rec.get('year')} (tier {v['tier']})"]
    _create([{'itemType': 'note', 'parentItem': key, 'note': lit_zotero.provenance_note(rec)}])
    if v['tier'] == 'C':
        msg.append('note: tier C venue — prefer a top-tier source as primary evidence.')
    mode = fields.get('attach', 'link')
    if mode == 'link':
        pub = [p['url'] for p in rec.get('pdfs', []) if p['published']]
        url = (next((u for u in pub if u.lower().endswith('.pdf') or '/pdf' in u.lower()), '')
               or (f"https://arxiv.org/pdf/{rec['arxiv']}" if rec.get('arxiv') else '')
               or next(iter(pub), '') or rec.get('oa_url') or '')
        if url:
            att, err = attach_link(key, url)
            msg.append(f'linked full text: {url}' if att else f'link attachment failed: {err}')
    elif mode == 'pdf':
        import lit_read
        for label, kind, target in lit_read.candidates(rec):
            if kind != 'pdf':
                continue
            path = os.path.join(lit_read.PAPERS_DIR, lit_read._slug(rec) + '.pdf')
            lit_read.ensure_data_dir(lit_read.PAPERS_DIR)
            ok, err = lit_read._fetch_pdf(target, path)
            if ok:
                with open(path, 'rb') as fh:
                    att, err = upload_pdf(key, fh.read(), os.path.basename(path))
                msg.append(f'stored PDF ({label}): {att}' if att else f'PDF upload failed: {err}')
                break
        else:
            msg.append('no open-access PDF found; attach one with the Zotero Connector')
    return '\n'.join(msg)


def add(fields):
    if fields.get('id'):
        return _add_by_id(fields)
    creators = [{'creatorType': 'author', 'name': a} for a in fields.get('authors', []) if a]
    item_data = {'itemType': fields.get('item_type') or 'journalArticle',
                 'title': fields.get('title', ''),
                 'DOI': fields.get('doi', ''), 'url': fields.get('url', ''),
                 'date': fields.get('date', ''),
                 'abstractNote': fields.get('abstract', ''),
                 'creators': creators,
                 'tags': [{'tag': t} for t in fields.get('tags', [])]}
    item_data['proceedingsTitle' if item_data['itemType'] == 'conferencePaper' else 'publicationTitle'] = fields.get('venue', '')
    key, err = _create([item_data])
    return f'added: {key}  {fields.get("title", "")[:70]}' if key else f'ERROR: {err}'


# ---------------------------------------------------------------- MCP server

TOOLS = [
    {'name': 'zotero_search',
     'description': ('Search the user\'s Zotero library (titles, creators, full text). Returns a '
                     'markdown table with item keys — keys feed zotero_item / zotero_fulltext / '
                     'zotero_bibtex. Library-first rule: check here before searching the open web.'),
     'inputSchema': {'type': 'object',
                     'properties': {'query': {'type': 'string'},
                                    'limit': {'type': 'integer', 'minimum': 1, 'maximum': 50},
                                    'tag': {'type': 'string'}},
                     'required': ['query']}},
    {'name': 'zotero_item',
     'description': 'Full metadata for one item key, plus its children (PDF attachments, notes).',
     'inputSchema': {'type': 'object', 'properties': {'key': {'type': 'string'}},
                     'required': ['key']}},
    {'name': 'zotero_fulltext',
     'description': ('Indexed full text of an ATTACHMENT item (get the attachment child key via '
                     'zotero_item first). Read the actual paper before citing it.'),
     'inputSchema': {'type': 'object', 'properties': {'key': {'type': 'string'}},
                     'required': ['key']}},
    {'name': 'zotero_bibtex',
     'description': ('BibTeX export for one or more item keys (comma-separated) — use to build '
                     'the .bib file of the Overleaf paper. Never hand-write BibTeX for items '
                     'that exist in Zotero.'),
     'inputSchema': {'type': 'object', 'properties': {'keys': {'type': 'string'}},
                     'required': ['keys']}},
    {'name': 'zotero_collections',
     'description': 'List the library\'s collections (key + name).',
     'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'zotero_add',
     'description': ('Save a paper to Zotero with complete, citation-ready metadata. Preferred: pass `id` '
                     '(DOI, arXiv id, OpenAlex id, URL or exact title) — the paper is resolved to its '
                     'PUBLISHED version, typed correctly (conferencePaper / journalArticle), venue-tiered '
                     '(tags tier:A/B/C, venue:ABBR), de-duplicated, optionally filed into `collection` '
                     '(created if missing) and given a full-text link (attach=link, default) or a stored '
                     'PDF (attach=pdf; uses storage quota). Unpublished preprints are refused unless '
                     'allow_preprint=true. Manual mode: title/doi/url/venue/date/abstract/authors.'),
     'inputSchema': {'type': 'object',
                     'properties': {'id': {'type': 'string'},
                                    'collection': {'type': 'string'},
                                    'attach': {'type': 'string', 'enum': ['link', 'pdf', 'none']},
                                    'tags': {'type': 'array', 'items': {'type': 'string'}},
                                    'allow_preprint': {'type': 'boolean'},
                                    'force': {'type': 'boolean'},
                                    'title': {'type': 'string'}, 'doi': {'type': 'string'},
                                    'url': {'type': 'string'}, 'venue': {'type': 'string'},
                                    'date': {'type': 'string'}, 'abstract': {'type': 'string'},
                                    'authors': {'type': 'array', 'items': {'type': 'string'}},
                                    'item_type': {'type': 'string', 'enum': ['journalArticle', 'conferencePaper']}}}},
]


def call_tool(name, a):
    if name == 'zotero_search':
        return search(a['query'], int(a.get('limit', 10)), a.get('tag'))
    if name == 'zotero_item':
        return item(a['key'])
    if name == 'zotero_fulltext':
        return fulltext(a['key'])
    if name == 'zotero_bibtex':
        return bibtex(a['keys'])
    if name == 'zotero_collections':
        return collections()
    if name == 'zotero_add':
        return add(a)
    raise ValueError(f'unknown tool: {name}')


def reply(msg_id, result=None, error=None):
    out = {'jsonrpc': '2.0', 'id': msg_id}
    out['error' if error is not None else 'result'] = error if error is not None else result
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + '\n')
    sys.stdout.flush()


def serve():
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
            reply(msg_id, {'protocolVersion': '2024-11-05', 'capabilities': {'tools': {}},
                           'serverInfo': {'name': 'zotero', 'version': '2.0.0'}})
        elif method == 'notifications/initialized':
            continue
        elif method == 'ping':
            reply(msg_id, {})
        elif method == 'tools/list':
            reply(msg_id, {'tools': TOOLS})
        elif method == 'tools/call':
            p = msg.get('params') or {}
            try:
                text = call_tool(p.get('name'), p.get('arguments') or {})
                reply(msg_id, {'content': [{'type': 'text', 'text': text}]})
            except SystemExit as err:  # unconfigured — report, keep serving
                reply(msg_id, {'content': [{'type': 'text', 'text': str(err)}], 'isError': True})
            except Exception as err:  # noqa: BLE001
                reply(msg_id, {'content': [{'type': 'text', 'text': f'TOOL ERROR: {err}'}],
                               'isError': True})
        elif msg_id is not None:
            reply(msg_id, error={'code': -32601, 'message': f'method not found: {method}'})


def _bib_entries(path):
    import re
    text = open(path, encoding='utf-8').read()
    for typ, key, body in re.findall(r'@(\w+)\{([^,]+),(.*?)\n\}', text, re.S):
        get = lambda n: (m.group(1).strip() if (m := re.search(rf'\b{n}\s*=\s*\{{(.*?)\}},?\s*\n', body, re.S)) else '')  # noqa: E731
        yield typ.lower(), key.strip(), re.sub(r'[{}]', '', get('title')), get('doi'), get('eprint')


def _delete(key):
    body, err = request(f'/items/{key}')
    if err:
        return err
    status, _, _ = _raw('DELETE', f'/items/{key}', headers={'If-Unmodified-Since-Version': str(body['version'])})
    return None if status == 204 else f'HTTP {status}'


def import_bib(path, collection=None, map_path=None, delete_mismatch=False, min_ratio=0.85):
    """Import a .bib into Zotero and audit it. Title-only resolution can land on a different paper, so each
    stored item is compared with the bib title; mismatches are reported (and deleted with delete_mismatch)."""
    import difflib
    import re
    norm = lambda t: re.sub(r'[^a-z0-9 ]', '', t.lower())  # noqa: E731
    out = json.load(open(map_path)) if map_path and os.path.exists(map_path) else {}
    for typ, key, title, doi, eprint in _bib_entries(path):
        if typ not in ('article', 'inproceedings', 'book', 'techreport') or out.get(key, {}).get('status') == 'ok':
            continue
        ident = f'doi:{doi}' if doi else (f'arXiv:{eprint}' if eprint else title)
        res = add({'id': ident, **({'collection': collection} if collection else {})})
        m = re.search(r'(?:added|exists):?\s+([A-Z0-9]{8})', res)
        if not m:
            out[key] = {'status': 'failed', 'detail': res.splitlines()[0][:160] if res else ''}
            continue
        body, _ = request(f'/items/{m.group(1)}')
        stored = (body or {}).get('data', {}).get('title', '')
        ratio = difflib.SequenceMatcher(None, norm(title), norm(stored)).ratio()
        rec = {'zkey': m.group(1), 'ratio': round(ratio, 2), 'stored_title': stored[:120], 'bib_title': title[:120]}
        if ratio < min_ratio:
            rec['status'] = 'mismatch'
            if delete_mismatch and res.startswith('added'):
                rec['deleted'] = _delete(m.group(1)) is None
        else:
            rec['status'] = 'ok'
            bt = bibtex(m.group(1))
            ck = re.search(r'@\w+\{([^,]+),', bt or '')
            rec['citekey'] = ck.group(1) if ck else None
        out[key] = rec
        if map_path:
            json.dump(out, open(map_path, 'w'), indent=1)
    bad = {k: v for k, v in out.items() if v['status'] != 'ok'}
    lines = [f'{len(out)} entries: {len(out) - len(bad)} ok, {len(bad)} need attention (add by DOI or manually)']
    lines += [f"- {k}: {v['status']} {v.get('ratio', '')} | stored: {v.get('stored_title', v.get('detail', ''))[:70]} | bib: {v.get('bib_title', '')[:70]}"
              for k, v in bad.items()]
    return '\n'.join(lines)


def main(argv):
    if len(argv) < 2 or argv[1] == 'serve':
        serve()
        return 0
    cmd, args = argv[1], argv[2:]
    if cmd == 'search':
        q = args[0] if args else ''
        limit, tag = 10, None
        rest = args[1:]
        while rest:
            a = rest.pop(0)
            if a == '--limit':
                limit = int(rest.pop(0))
            elif a == '--tag':
                tag = rest.pop(0)
        print(search(q, limit, tag))
    elif cmd == 'item':
        print(item(args[0]))
    elif cmd == 'fulltext':
        print(fulltext(args[0]))
    elif cmd == 'bibtex':
        print(bibtex(args[0]))
    elif cmd == 'collections':
        print(collections())
    elif cmd == 'add':
        if not args or any(a in ('--help', '-h', 'help') for a in args):
            print(__doc__.strip(), file=sys.stderr)      # never create an item when help is asked for
            return 64
        fields = {'tags': []}
        rest = list(args)
        while rest:
            a = rest.pop(0)
            if a.startswith('--'):
                k = a[2:].replace('-', '_')
                if k in ('allow_preprint', 'force'):
                    fields[k] = True
                    continue
                v = rest.pop(0) if rest else ''
                if k == 'tag':
                    fields['tags'].append(v)
                elif k == 'author':
                    fields.setdefault('authors', []).append(v)
                else:
                    fields[k] = v
        if not (fields.get('id') or fields.get('title')):
            print('add: give --id <doi|arXiv id|title> or --title <title>; nothing was created', file=sys.stderr)
            return 64
        print(add(fields))
    elif cmd == 'import-bib':
        opt = lambda n: args[args.index(n) + 1] if n in args else None  # noqa: E731
        print(import_bib(args[0], opt('--collection'), opt('--map'), '--delete-mismatch' in args))
    else:
        print(__doc__.strip(), file=sys.stderr)
        return 64
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
