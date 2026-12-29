import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createLocalDB } from './local-db.mjs';
import { reviewAPI } from './handler.mjs';

const paper = 'range-demo';
const revision = 'a'.repeat(40);
const words = ['alpha', 'A📄B', 'strings'];
globalThis.PAPERS = [{ id: paper, revision, pages: [
  { words: words.map(() => []), wordLengths: words.map(word => word.length) },
  { words: [[]] },
] }];
const base = { page: 1, start: 0, end: 0, x: null, y: null, source: 'main.tex', line: 7, quote: 'alpha' };
const origin = 'https://preview.example';

function client(t) {
  const DB = createLocalDB(':memory:');
  t.after(() => DB.close());
  return async (method, status, body, id) => {
    const suffix = method === 'GET' ? '?paper=' + paper : id ? '/' + id : '';
    const request = new Request(origin + '/api/reviews' + suffix, {
      method, headers: { origin, 'content-type': 'application/json', 'oai-authenticated-user-id': 'demo' },
      body: JSON.stringify(body),
    });
    const response = await reviewAPI(request, { DB });
    assert.equal(response.status, status, JSON.stringify(body));
    return response.json();
  };
}

function note(anchor) {
  return { id: crypto.randomUUID(), paper, revision, anchor, kind: 'edit', body: 'Review this phrase.' };
}

test('character selections preserve both UTF-16 offsets after saving, editing and listing', async t => {
  const send = client(t);
  const anchors = [
    { ...base, startChar: 0, endChar: 5 },
    { ...base, start: 1, end: 1, startChar: 1, endChar: 3, quote: '📄' },
    { ...base, start: 1, end: 1, startChar: 3, endChar: 4, quote: 'B' },
    { ...base, end: 2, startChar: 4, endChar: 1, quote: 'a A📄B s' },
    { ...base, end: 2, startChar: 0, endChar: 7, quote: words.join(' ') },
    base,
    { ...base, insert: { offset: 1, before: 'a', after: 'lpha' } },
  ];
  const expected = new Map();
  for (const anchor of anchors) {
    const input = note(anchor);
    const created = await send('POST', 201, input);
    assert.deepEqual(created.review.anchor, anchor);
    const edited = await send('PATCH', 200, { version: 1, body: 'Updated' }, input.id);
    assert.deepEqual(edited.review.anchor, anchor);
    expected.set(input.id, anchor);
  }
  const { reviews } = await send('GET', 200);
  assert.equal(reviews.length, expected.size);
  for (const row of reviews) assert.deepEqual(row.anchor, expected.get(row.id));
});

test('partial, mixed, empty, reversed and out-of-bounds character selections are rejected', async t => {
  const send = client(t);
  const range = { startChar: 0, endChar: 5 };
  for (const fields of [
    { startChar: 0 }, { endChar: 1 }, { ...range, startChar: null }, { ...range, endChar: null },
    { ...range, startChar: -1 }, { ...range, endChar: 0 }, { ...range, endChar: 6 },
    { ...range, startChar: 0.5 }, { ...range, endChar: 2.5 }, { ...range, startChar: '0' },
    { startChar: 1, endChar: 1 }, { startChar: 2, endChar: 1 },
    { startChar: 5, end: 2, endChar: 1 }, { startChar: 0, end: 1, endChar: 5 },
    { ...range, start: null, end: null }, { ...range, start: null, end: null, x: 0, y: 1 },
    { ...range, insert: { offset: 1, before: 'a', after: 'lpha' } }, { ...range, page: 2 },
  ]) {
    await send('POST', 400, note({ ...base, ...fields }));
  }
  assert.deepEqual((await send('GET', 200)).reviews, []);
});

test('round trips a long multi-paragraph selection through the legacy column limit', async t => {
  const longWords = Array.from({length: 450}, () => 'sample');
  const quote = longWords.join(' ');
  const pages = globalThis.PAPERS[0].pages;
  const page = pages.push({words: {length:longWords.length}, wordLengths:longWords.map(w=>w.length)});
  t.after(() => pages.pop());
  const send = client(t);
  const anchor = {...base, page, startChar:0, end:longWords.length-1, endChar:6, quote};
  const created = await send('POST', 201, note(anchor));
  assert.equal(created.review.anchor.quote,quote);
  const result = await send('GET', 200);
  assert.deepEqual(result.reviews[0].anchor, anchor);
  await send('POST', 400, note({...anchor, quote:quote.repeat(2)}));
});
