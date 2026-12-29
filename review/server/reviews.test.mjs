import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { createLocalDB } from './local-db.mjs';
import { reviewAPI } from './handler.mjs';

const origin = 'https://preview.example';
const api = '/api/reviews';
const paper = 'sample-paper';
const revision = 'e'.repeat(40);
globalThis.PAPERS = [paper, 'another-paper'].map(id => ({
  id, revision, pages: [{ words: [[], [], []] }, { words: [] }],
}));
const id = '11111111-2222-4333-8444-555555555555';
const item = api + '/' + id;
const list = api + '?paper=' + paper;
const anchor = { page: 1, start: null, end: null, x: null, y: null, line: null,
  source: 'main.tex', quote: '' };
const sample = { id, paper, revision, anchor, kind: 'edit', body: 'Check this sentence.' };

function client(t, ownerID) {
  const DB = createLocalDB(':memory:');
  t.after(() => DB.close());
  return async (method, path, input, status, changes = {}) => {
    const headers = new Headers({ 'oai-authenticated-user-id': 'reader-a',
      'content-type': 'application/json; charset=utf-8', origin });
    for (const [key, value] of Object.entries(changes)) {
      if (value === null) headers.delete(key);
      else headers.set(key, value);
    }
    const body = typeof input === 'string' ? input : JSON.stringify(input);
    const response = await reviewAPI(new Request(origin + path, { method, headers, body }),
      { DB, OWNER_ID: ownerID });
    const result = await response.json();
    assert.equal(response.status, status, method + ' ' + path + ' ' + JSON.stringify(result).slice(0, 200));
    assert.match(response.headers.get('cache-control'), /no-store/);
    if (status >= 400) assert.deepEqual(Object.keys(result), ['error']);
    return result;
  };
}

test('a release can delete only a named, unchanged review after the new manuscript goes live', async t => {
  const DB = createLocalDB(':memory:');
  t.after(() => { DB.close(); PAPERS[0].revision = revision; });
  const published = 'c'.repeat(40);
  const request = (method, path, body, user, env = {}, from = origin) => {
    const headers = { origin: from, 'content-type': 'application/json' };
    if (user) headers['oai-authenticated-user-id'] = user;
    return reviewAPI(new Request(origin + path, { method, headers, body: JSON.stringify(body) }), { DB, ...env });
  };
  const first = await (await request('POST', api, sample, 'reader-a')).json();
  const another = { ...sample, id: 'a' + id.slice(1) };
  const second = await (await request('POST', api, another, 'reader-a')).json();
  await request('POST', api, sample, 'reader-b');
  const receipt = { owner: 'reader-a', paper, id, revision, version: 1, updatedAt: first.review.updatedAt,
    published, nonce: '7'.repeat(64) };
  const changed = { ...receipt, id: another.id, updatedAt: second.review.updatedAt };
  const digest = r => createHash('sha256').update(JSON.stringify(Object.values(r))).digest('hex');
  const release = { FOLIO_APPLIED: [digest(receipt), digest(changed)].join(' ') };
  const apply = (body, env = release, user = null, from) =>
    request('DELETE', api + '/applied', body, user, env, from);
  assert.equal((await apply(receipt, {})).status, 401);
  assert.equal((await apply(receipt, release, 'reader-a')).status, 400);
  assert.equal((await apply(receipt, release, null, 'https://other.example')).status, 403);
  assert.equal((await apply(receipt, { ...release, OWNER_ID: 'reader-b' })).status, 403);
  assert.equal((await apply(receipt)).status, 409);
  await request('PATCH', api + '/' + another.id, { version: 1, body: 'New edit' }, 'reader-a');
  PAPERS[0].revision = published;
  assert.equal((await apply({ ...receipt, extra: true })).status, 400);
  for (const altered of [{ owner: 'reader-b' }, { paper: 'another-paper' }, { version: 2 },
    { revision: published }, { nonce: '8'.repeat(64) }, { updatedAt: 'later' }]) {
    assert.equal((await apply({ ...receipt, ...altered })).status, 403);
  }
  assert.equal((await apply(changed)).status, 409);
  const same = { ...receipt, revision: published };
  assert.equal((await apply(same, { FOLIO_APPLIED: digest(same) })).status, 409);
  const result = await apply(receipt);
  assert.equal(result.status, 200);
  assert.deepEqual(await result.json(), { deleted: true });
  assert.equal((await apply(receipt)).status, 409);
  const listFor = async owner => (await (await request('GET', list, undefined, owner)).json()).reviews;
  assert.deepEqual((await listFor('reader-a')).map(r => [r.id, r.body]), [[another.id, 'New edit']]);
  assert.deepEqual((await listFor('reader-b')).map(r => r.id), [id]);
});

test('authentication, origin and body limits apply before writes', async t => {
  const send = client(t, 'reader-a');
  await send('GET', list, undefined, 401, { 'oai-authenticated-user-id': null });
  await send('GET', list, undefined, 403, { 'oai-authenticated-user-id': 'reader-b' });
  await send('POST', api, sample, 403, { origin: null });
  await send('POST', api, sample, 403, { origin: 'https://elsewhere.example' });
  await send('POST', api, sample, 400, { 'content-type': 'text/plain' });
  await send('POST', api, '{', 400);
  await send('POST', api, { ...sample, body: 'A'.repeat(65537) }, 413);
  await send('GET', api, undefined, 400);
  await send('GET', api + '?paper=missing-paper', undefined, 404);
  assert.deepEqual(await send('GET', list, undefined, 200), { reviews: [] });
});

test('reviews stay scoped to their owner and paper across revisions', async t => {
  const send = client(t);
  const other = { 'oai-authenticated-user-id': 'reader-b' };
  const { review } = await send('POST', api, sample, 201);
  assert.equal(new Date(review.createdAt).toISOString(), review.createdAt);
  assert.deepEqual(review, { ...sample, version: 1, issue: null,
    createdAt: review.createdAt, updatedAt: review.createdAt });
  await send('POST', api, sample, 409);
  assert.deepEqual((await send('GET', list, undefined, 200, other)).reviews, []);
  assert.deepEqual((await send('GET', api + '?paper=another-paper', undefined, 200)).reviews, []);
  await send('PATCH', item, { version: 1, body: 'Other reader' }, 404, other);
  await send('DELETE', item, { version: 1 }, 404, other);
  await send('POST', api, { ...sample, body: 'Private to reader B' }, 201, other);
  const newRevision = 'b'.repeat(40);
  PAPERS[0].revision = newRevision;
  t.after(() => { PAPERS[0].revision = revision; });
  const second = { ...sample, id: 'a' + id.slice(1) };
  await send('POST', api, second, 409);
  await send('POST', api, { ...second, revision: newRevision }, 201);
  const { reviews } = await send('GET', list, undefined, 200);
  assert.equal(reviews.length, 2);
  assert.deepEqual(reviews.find(r => r.id === id), review);
});

test('accept page, point, and inclusive quote anchors while rejecting mixed anchors', async t => {
  const send = client(t);
  for (const bad of [{ page: 0 }, { page: 3 }, { x: 1 }, { x: -0.1, y: 1 }, { start: 1 },
    { start: 1, end: 0 }, { start: 2, end: 3 }, { start: 0, end: 0, x: 0, y: 0 },
    { page: 2, start: 0, end: 0 }, { line: -1 }, { source: 'paper.tex' }, { quote: 'x'.repeat(2001) }]) {
    await send('POST', api, { ...sample, anchor: { ...anchor, ...bad } }, 400);
  }
  for (const bad of [{ id: 'invalid' }, { id: id.replace('4333', '5333') }, { owner_id: 'elsewhere' },
    { body: ' ' }, { body: 'x'.repeat(4001) }, { kind: 'invalid' }, { revision: 'bad' },
    { status: 'open' }]) {
    await send('POST', api, { ...sample, ...bad }, 400);
  }
  const examples = [{ page: 2 }, { x: 0, y: 1, line: 3, source: 'references.bib' },
    { start: 0, end: 2, line: 5, quote: '문'.repeat(2000) }];
  for (const [i, change] of examples.entries()) {
    const value = { ...sample, id: String(i) + id.slice(1), anchor: { ...anchor, ...change } };
    const { review } = await send('POST', api, value, 201);
    assert.deepEqual(review.anchor, value.anchor);
  }
});

test('guarded mutations preserve the first edit and reject stale or invalid versions', async t => {
  const send = client(t);
  await send('POST', api, sample, 201);
  for (const patch of [{}, { version: 0, kind: 'edit' }, { version: 1 }, { version: 1, paper },
    { version: 1, issue: 0 }, { version: 1, status: 'open' }, { version: 1, status: 'resolved' },
    { version: 1, body: 'Changed', status: 'resolved' }, { version: 1, body: '' }]) {
    await send('PATCH', item, patch, 400);
  }
  const changes = { issue: 31, kind: 'question', body: "It’s 'quoted' text." };
  const { review } = await send('PATCH', item, { version: 1, ...changes }, 200);
  assert.equal(review.version, 2);
  assert.equal(Object.hasOwn(review, 'status'), false);
  for (const [key, value] of Object.entries(changes)) assert.equal(review[key], value);
  await send('PATCH', item, { version: 1, body: 'Stale comment' }, 409);
  await send('DELETE', item, { version: 1 }, 409);
  assert.deepEqual((await send('GET', list, undefined, 200)).reviews, [review]);
  const reset = await send('PATCH', item, { version: 2, issue: null }, 200);
  assert.equal(reset.review.issue, null);
  await send('DELETE', item, { version: 3, extra: true }, 400);
  assert.deepEqual(await send('DELETE', item, { version: 3 }, 200), { deleted: true });
  await send('DELETE', item, { version: 3 }, 404);
});
