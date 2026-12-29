import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { createLocalDB } from './local-db.mjs';
import { reviewAPI } from './handler.mjs';

const origin = 'https://preview.example';
const paper = 'inline-demo';
const revision = 'b'.repeat(40);
const id = '12345678-1234-4567-89ab-123456789abc';
const owner = 'demo-reader';
globalThis.PAPERS = [{ id: paper, revision, pages: [{ words: [[], [], []], wordLengths: [5, 3, 6] }] }];

function inline(before, after, offset) {
  return { page: 1, start: 1, end: 1, x: null, y: null, line: 7, source: 'main.tex',
    quote: before + after, insert: { offset, before, after } };
}

async function send(DB, method, payload, status) {
  const suffix = method === 'GET' ? '?paper=' + paper : method === 'POST' ? '' : '/' + id;
  const request = new Request(origin + '/api/reviews' + suffix, {
    method, headers: { origin, 'content-type': 'application/json', 'oai-authenticated-user-id': owner },
    body: JSON.stringify(payload),
  });
  const response = await reviewAPI(request, { DB });
  assert.equal(response.status, status);
  return response.json();
}

const note = { id, paper, revision, kind: 'edit', body: 'Use the full term here.' };

test('additive migration preserves legacy notes and inline instructions across reopen', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'inline-test-'));
  const file = join(dir, 'demo.sqlite');
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const old = new DatabaseSync(file);
  old.exec(readFileSync(new URL('./drizzle/0000_reviews.sql', import.meta.url), 'utf8'));
  const oldID = '12345678-1234-4567-89ab-123456789abd';
  const now = new Date().toISOString();
  old.prepare(`INSERT INTO reviews (owner_id, id, paper, revision, page, source, quote, kind,
    body, status, version, created_at, updated_at, issue) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
    .run(owner, oldID, paper, 'c'.repeat(40), 1, 'main.tex', '', 'check', 'Original note',
      'resolved', 3, now, now, 17);
  old.close();

  const initial = createLocalDB(file);
  const legacy = (await send(initial, 'GET', undefined, 200)).reviews[0];
  assert.equal(legacy.id, oldID);
  assert.equal(legacy.issue, 17);
  assert.equal(legacy.version, 3);
  assert.equal(legacy.body, 'Original note');
  assert.equal(Object.hasOwn(legacy, 'status'), false);
  assert.equal(Object.hasOwn(legacy.anchor, 'insert'), false);
  const anchor = inline('First P', 'DF review', 1);
  const created = await send(initial, 'POST', { ...note, anchor }, 201);
  assert.deepEqual(created.review.anchor, anchor);
  const updated = await send(initial, 'PATCH', { version: 1, body: 'Reword this sentence.' }, 200);
  assert.deepEqual(updated.review.anchor, anchor);
  initial.close();

  const reopened = createLocalDB(file);
  const { reviews } = await send(reopened, 'GET', undefined, 200);
  assert.equal(reviews.length, 2);
  assert.ok(reviews.every(r => !Object.hasOwn(r, 'status')));
  assert.deepEqual(reviews.find(r => r.id === oldID), legacy);
  assert.deepEqual(reviews.find(r => r.id === id), updated.review);
  const raw = await reopened.prepare('SELECT anchor_details, status FROM reviews WHERE id = ?').bind(oldID).first();
  assert.equal(raw.anchor_details, null);
  assert.equal(raw.status, 'resolved');
  reopened.close();
});

test('inline anchors support either edge of the word and Unicode excerpts', async t => {
  const DB = createLocalDB(':memory:');
  t.after(() => DB.close());
  const anchors = [inline('', 'PDF', 0), inline('PDF', '', 3), inline('문서 📄 P', 'DF', 1),
    inline('x'.repeat(1998), 'DF', 1)];
  for (const [index, anchor] of anchors.entries()) {
    const input = { ...note, id: String(index) + id.slice(1), anchor };
    const { review } = await send(DB, 'POST', input, 201);
    assert.deepEqual(review.anchor, anchor);
  }
});

test('invalid inline instructions do not create records', async t => {
  const DB = createLocalDB(':memory:');
  t.after(() => DB.close());
  const anchor = inline('P', 'DF', 1);
  const malformed = [
    { start: null, end: null }, { start: 0, end: 1 }, { x: 0, y: 0 }, { quote: 'different' },
    { insert: null }, { insert: [] }, { insert: { offset: 1, before: 'PDF' } },
    { insert: { ...anchor.insert, extra: true } }, { insert: { offset: 1, before: 2, after: 'DF' },
      quote: '2DF' }, inline('', '', 0), inline(' ', ' ', 1), inline('x'.repeat(2000), 'a', 0),
    inline('\uD83D', '\uDCC4', 1), inline('P', 'DF', 4), inline('P', 'DF', -1),
    inline('P', 'DF', 1.5), inline('P', 'DF', '1'),
  ];
  for (const change of malformed) {
    await send(DB, 'POST', { ...note, anchor: { ...anchor, ...change } }, 400);
  }
  assert.deepEqual((await send(DB, 'GET', undefined, 200)).reviews, []);
});
