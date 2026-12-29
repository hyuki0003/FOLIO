// The build provides PAPERS. Sites authenticates requests before they reach this handler.
const reviewUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const reviewHeaders = {
  'Cache-Control': 'private, no-store',
  'Vary': 'oai-authenticated-user-id',
  'X-Content-Type-Options': 'nosniff',
};

function reviewJSON(data, status = 200) {
  return Response.json(data, { status, headers: reviewHeaders });
}

function reviewFail(status, error) {
  throw reviewJSON({ error }, status);
}

async function readReviewJSON(request, origin) {
  if (request.headers.get('origin') !== origin) reviewFail(403, 'Cross-origin writes are blocked.');
  const type = request.headers.get('content-type')?.split(';')[0].trim().toLowerCase();
  if (type !== 'application/json' || !request.body) reviewFail(400, 'Expected a JSON body.');
  // Bound streamed bodies as well as requests with a declared Content-Length.
  const bytes = new Uint8Array(65536);
  const reader = request.body.getReader();
  let size = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    if (size + value.length > bytes.length) {
      await reader.cancel();
      reviewFail(413, 'Request body too large.');
    }
    bytes.set(value, size);
    size += value.length;
  }
  try {
    return JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes.subarray(0, size)));
  } catch {
    reviewFail(400, 'Malformed JSON.');
  }
}

function reviewFields(value, allowed, exact = true) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const keys = Object.keys(value);
  return (!exact || keys.length === allowed.length) && keys.every(k => allowed.includes(k));
}

function reviewPaper(id) {
  if (typeof id !== 'string' || !id || id.length > 128) reviewFail(400, 'Invalid paper ID.');
  const paper = PAPERS.find(p => p.id === id);
  if (!paper) reviewFail(404, 'Paper not found.');
  return paper;
}

const reviewPositive = n => Number.isSafeInteger(n) && n > 0;
const reviewFraction = n => Number.isFinite(n) && n >= 0 && n <= 1;
const reviewText = (s, max) => typeof s === 'string' && !s.includes('\0') && [...s].length <= max;
const reviewBody = s => reviewText(s, 4000) && s.trim().length > 0;
const reviewKind = k => ['edit', 'question', 'check'].includes(k);

function validReviewAnchor(a, paper, quoteLimit = 2000) {
  if (!reviewFields(a, ['page', 'start', 'end', 'x', 'y', 'line', 'source', 'quote'])) return false;
  const { page, start, end, x, y, line, source, quote } = a;
  if (!reviewPositive(page) || page > paper.pages.length || !reviewText(quote, quoteLimit)
      || (line !== null && !reviewPositive(line)) || !['main.tex', 'references.bib'].includes(source)) {
    return false;
  }
  if (start === null && end === null) {
    return (x === null && y === null) || (reviewFraction(x) && reviewFraction(y));
  }
  return x === null && y === null && Number.isInteger(start) && Number.isInteger(end)
    && start >= 0 && start <= end && end < paper.pages[page - 1].words.length;
}

function validStoredAnchor(anchor, paper) {
  if (anchor && (Object.hasOwn(anchor, 'startChar') || Object.hasOwn(anchor, 'endChar'))) {
    const { startChar, endChar, ...base } = anchor;
    const lengths = paper.pages[base.page - 1]?.wordLengths;
    const quoteLimit = lengths?.reduce((total, n) => total + n + 1, 0) || 0;
    if (!validReviewAnchor(base, paper, Math.max(2000, quoteLimit)) || base.start === null) return false;
    // UTF-16 offsets are local to each word. The last offset is exclusive.
    return reviewPositive(lengths?.[base.start]) && reviewPositive(lengths[base.end])
      && Number.isSafeInteger(startChar) && startChar >= 0 && startChar < lengths[base.start]
      && reviewPositive(endChar) && endChar <= lengths[base.end]
      && (base.start !== base.end || startChar < endChar);
  }
  if (!anchor || !Object.hasOwn(anchor, 'insert')) return validReviewAnchor(anchor, paper);
  const { insert, ...base } = anchor;
  if (!validReviewAnchor(base, paper) || base.start === null || base.start !== base.end
      || !reviewFields(insert, ['offset', 'before', 'after'])) return false;
  const { offset, before, after } = insert;
  // The offset is local to the word. The excerpt may extend across adjacent words.
  const length = paper.pages[base.page - 1].wordLengths?.[base.start];
  return reviewPositive(length) && Number.isSafeInteger(offset) && offset >= 0 && offset <= length
    && typeof before === 'string' && typeof after === 'string'
    && base.quote === before + after && base.quote.length <= 2000 && base.quote.trim() !== ''
    && !/[\uD800-\uDFFF]/u.test(before) && !/[\uD800-\uDFFF]/u.test(after);
}

function reviewRecord(row) {
  const { id, paper, revision, page, start_word: start, end_word: end, x, y, line, source, quote,
    kind, body, version, created_at: createdAt, updated_at: updatedAt, issue } = row;
  const anchor = { page, start, end, x, y, line, source, quote };
  if (row.anchor_details) {
    const { insert, startChar, endChar, quoteTail } = JSON.parse(row.anchor_details);
    if (quoteTail) anchor.quote += quoteTail;
    if (insert) anchor.insert = insert;
    else if (startChar !== undefined) Object.assign(anchor, { startChar, endChar });
  }
  return { id, paper, revision, anchor,
    kind, body, version, createdAt, updatedAt, issue };
}

async function createReview(db, owner, input) {
  if (!reviewFields(input, ['id', 'paper', 'revision', 'anchor', 'kind', 'body'])
      || typeof input.id !== 'string' || !reviewUUID.test(input.id)
      || typeof input.revision !== 'string' || !/^[0-9a-f]{40}$/.test(input.revision)
      || !reviewKind(input.kind) || !reviewBody(input.body)) {
    reviewFail(400, 'Invalid review.');
  }
  const paper = reviewPaper(input.paper);
  if (input.revision !== paper.revision) reviewFail(409, 'The paper changed. Reload it first.');
  if (!validStoredAnchor(input.anchor, paper)) reviewFail(400, 'Invalid review anchor.');
  const { page, start, end, x, y, line, source, quote, insert, startChar, endChar } = input.anchor;
  // The original quote column holds 2,000 characters. Keep longer page
  // selections intact in the same optional metadata as the two endpoints.
  const chars = Array.from(quote);
  const quoteTail = chars.length > 2000 ? chars.slice(2000).join('') : undefined;
  const details = insert ? JSON.stringify({ insert })
    : startChar !== undefined ? JSON.stringify({ startChar, endChar, quoteTail }) : null;
  const now = new Date().toISOString();
  const row = await db.prepare(`INSERT INTO reviews
    (owner_id, id, paper, revision, page, start_word, end_word, x, y, line, source, quote,
     kind, body, created_at, updated_at, anchor_details)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(owner_id, id) DO NOTHING RETURNING *`)
    .bind(owner, input.id, paper.id, paper.revision, page, start, end, x, y, line, source,
          quoteTail ? chars.slice(0, 2000).join('') : quote, input.kind, input.body, now, now, details).first();
  if (!row) reviewFail(409, 'Review ID already exists.');
  return reviewJSON({ review: reviewRecord(row) }, 201);
}

async function changeReview(db, owner, id, input, remove) {
  if (!reviewPositive(input?.version)) reviewFail(400, 'A positive version is required.');
  const where = 'WHERE owner_id = ? AND id = ? AND version = ?';
  const scope = [owner, id, input.version];
  let row;
  if (remove) {
    if (!reviewFields(input, ['version'])) reviewFail(400, 'Invalid delete request.');
    row = await db.prepare('DELETE FROM reviews ' + where + ' RETURNING id').bind(...scope).first();
  } else {
    const checks = {
      body: reviewBody, kind: reviewKind, issue: n => n === null || reviewPositive(n),
    };
    // Column names come solely from the fixed list above. Values are always bound.
    const fields = Object.keys(checks).filter(k => Object.hasOwn(input, k));
    if (!fields.length || !reviewFields(input, ['version', ...fields])
        || !fields.every(k => checks[k](input[k]))) reviewFail(400, 'Invalid review update.');
    const set = fields.map(k => k + ' = ?').join(', ');
    row = await db.prepare('UPDATE reviews SET ' + set + ', version = version + 1, updated_at = ? '
                           + where + ' RETURNING *')
      .bind(...fields.map(k => input[k]), new Date().toISOString(), ...scope).first();
  }
  if (!row) {
    const found = await db.prepare('SELECT id FROM reviews WHERE owner_id = ? AND id = ?')
      .bind(owner, id).first();
    if (!found) reviewFail(404, 'Review not found.');
    reviewFail(409, 'Review version changed. Reload it first.');
  }
  return reviewJSON(remove ? { deleted: true } : { review: reviewRecord(row) });
}

// A private Site service has no visitor identity. A release may authorize one
// exact removal per digest. The random nonce and record details stay out of Git.
async function removeAppliedReview(env, input) {
  const fields = ['owner', 'paper', 'id', 'revision', 'version', 'updatedAt', 'published', 'nonce'];
  if (!reviewFields(input, fields) || !fields.every(k => k === 'version'
      ? reviewPositive(input[k]) : reviewText(input[k], 256) && input[k].length > 0)) {
    reviewFail(400, 'Invalid review receipt.');
  }
  const { owner, paper, id, revision, version, updatedAt, published, nonce } = input;
  if (!reviewUUID.test(id) || !/^[a-f0-9]{64}$/.test(nonce) ||
      ![revision, published].every(v => /^[a-f0-9]{40}$/.test(v))) reviewFail(400, 'Invalid review receipt.');
  const bytes = new TextEncoder().encode(JSON.stringify(fields.map(k => input[k])));
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  const hex = Array.from(digest, b => b.toString(16).padStart(2, '0')).join('');
  if (!env.FOLIO_APPLIED.split(/\s+/).includes(hex) || (env.OWNER_ID && owner !== env.OWNER_ID)) {
    reviewFail(403, 'Removal is not authorized for this review.');
  }
  if (revision === published || reviewPaper(paper).revision !== published) {
    reviewFail(409, 'The revised manuscript is not live.');
  }
  const removed = await env.DB.prepare(`DELETE FROM reviews
    WHERE owner_id = ? AND paper = ? AND id = ? AND revision = ? AND version = ? AND updated_at = ?
    RETURNING id`).bind(owner, paper, id, revision, version, updatedAt).first();
  if (!removed) reviewFail(409, 'The review changed or was already removed.');
  return reviewJSON({ deleted: true });
}

export async function reviewAPI(request, env) {
  try {
    const owner = request.headers.get('oai-authenticated-user-id');
    const url = new URL(request.url);
    if (!owner && request.method === 'DELETE' && url.pathname === '/api/reviews/applied' && env.FOLIO_APPLIED) {
      return await removeAppliedReview(env, await readReviewJSON(request, url.origin));
    }
    if (!owner || owner.length > 256 || /[\s,]/.test(owner)) reviewFail(401, 'Sign-in required.');
    if (env.OWNER_ID && env.OWNER_ID !== owner) reviewFail(403, 'Access denied.');
    const list = url.pathname === '/api/reviews';
    const id = /^\/api\/reviews\/([^/]+)$/.exec(url.pathname)?.[1];
    if (list && request.method === 'GET') {
      const paper = reviewPaper(url.searchParams.get('paper'));
      const { results } = await env.DB.prepare(
        'SELECT * FROM reviews WHERE owner_id = ? AND paper = ? ORDER BY created_at DESC, id DESC'
      ).bind(owner, paper.id).all();
      return reviewJSON({ reviews: results.map(reviewRecord) });
    }
    if (list && request.method === 'POST') {
      return await createReview(env.DB, owner, await readReviewJSON(request, url.origin));
    }
    if (id && ['PATCH', 'DELETE'].includes(request.method)) {
      if (!reviewUUID.test(id)) reviewFail(400, 'Invalid review ID.');
      const input = await readReviewJSON(request, url.origin);
      return await changeReview(env.DB, owner, id, input, request.method === 'DELETE');
    }
    reviewFail(404, 'Unknown review endpoint.');
  } catch (error) {
    if (error instanceof Response) return error;
    return reviewJSON({ error: 'Could not process the review request.' }, 500);
  }
}
