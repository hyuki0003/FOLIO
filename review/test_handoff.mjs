import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const source = readFileSync(new URL('./handoff.js', import.meta.url), 'utf8');
const handoff = runInNewContext(source + '\nhandoff', Object.create(null));
const revision = 'a'.repeat(40);
const previous = 'b'.repeat(40);
const paper = {
  id: 'draft', repository: 'example/project', title: 'PDF 원고', revision,
  pages: [{width: 100, height: 100, words: [[10, 8, 35, 14], [10, 40, 35, 46]]}, {words: []}],
};
const sample = {
  id: '11111111-2222-4333-8444-555555555555', paper: paper.id, revision,
  kind: 'edit', body: '표현을 바꿔 주세요.', version: 3,
  createdAt: '2024-01-03T10:00:00Z', updatedAt: '2024-01-04T12:30:00Z',
  anchor: {page: 1, start: null, end: null, x: null, y: null, source: 'main.tex', line: null, quote: ''},
};
function note(id, anchor, fields = {}) {
  return {...sample, id, ...fields, anchor: {...sample.anchor, ...anchor}};
}

test('orders the two groups, retains the original anchors and pins each source to its own commit', () => {
  const old = note('older', {page: 7, source: 'references.bib', line: 15, quote: 'old text', start: 2, end: 5},
    {revision: previous, status: 'resolved', kind: 'check'});
  const drag = note('drag', {start: 1, end: 1, startChar: 1, endChar: 4, quote: 'PDF', line: 21},
    {kind: 'question', body: '어떤 단락인가요?\n절 번호도 알려 주세요.'});
  const inline = note('insert', {page: 2, start: 3, end: 3, quote: 'PDF',
    insert: {before: 'PD', after: 'F', offset: 2}}, {body: '[여기 확인]'});
  const notes = [old, drag, inline, sample, {...sample, paper: 'other', body: '다른 원고'}];
  const original = structuredClone(notes);
  const {markdown, json} = handoff(paper, notes);
  const data = JSON.parse(json);
  assert.deepEqual(notes, original);
  assert.equal(data.schema, 3);
  assert.equal(data.repository, paper.repository);
  assert.equal(data.paper, paper.id);
  assert.equal(data.title, paper.title);
  assert.equal(data.revision, revision);
  assert.deepEqual(data.summary, {total: 4, inline: 1, review: 3,
    current: 3, historical: 1, pageCount: 2});
  assert.deepEqual(data.reviews.map(r => r.id), ['insert', sample.id, 'drag', 'older']);
  const [first, page, selected, historical] = data.reviews;
  assert.equal(first.type, 'inline');
  assert.equal(first.context, 'PD[여기 확인]F');
  assert.equal(first.current, true);
  assert.deepEqual(first.anchor, inline.anchor);
  assert.equal(page.sourceUrl, 'https://github.com/example/project/blob/' + revision + '/papers/draft/main.tex');
  assert.equal(page.version, 3);
  assert.equal(selected.type, 'review');
  assert.deepEqual(selected.anchor, drag.anchor);
  assert.equal(selected.createdAt, sample.createdAt);
  assert.equal(selected.updatedAt, sample.updatedAt);
  assert.equal(historical.current, false);
  assert.equal(historical.sourceUrl, 'https://github.com/example/project/blob/' + previous +
    '/papers/draft/references.bib#L15');
  for (const part of ['총 4건', '2쪽', '이전 버전', '현재 버전',
    '7쪽 · 근거 확인', '페이지 전체', '선택 구간 · 2번째 단어 2번째 글자부터 4번째 글자까지', '삽입 위치 · 4번째 단어의 2자 뒤', '질문', '수정 요청', '15행 부근',
    historical.sourceUrl, sample.id, first.context, old.anchor.quote, drag.body]) {
    assert.ok(markdown.includes(part), part);
  }
  assert.match(markdown, /빨간 대괄호로 남긴 부분 지시[\s\S]+문단·흐름 리뷰/);
  assert.doesNotMatch(markdown + json, /다른 원고|\[\[여기 확인\]\]/);
});

test('exports legacy and new notes together with exact versions and no workflow statuses', () => {
  const notes = [note('a', {}, {status: 'open', version: 1}),
    note('b', {}, {status: 'resolved', version: 4}), note('c', {}, {version: 8})];
  const {markdown, json} = handoff(paper, notes);
  const {reviews, summary} = JSON.parse(json);
  assert.equal(summary.total, 3);
  assert.doesNotMatch(markdown, /미해결|완료/);
  assert.doesNotMatch(json, /"(status|open|resolved)"\s*:/);
  assert.deepEqual(reviews.map(r => [r.id, r.version]), [['a', 1], ['b', 4], ['c', 8]]);
  for (const n of notes) assert.ok(markdown.includes('ID ' + n.id + ' · 리뷰 v' + n.version));
});

test('orders UTF-16 insertions even at one word, preserving multiline instructions and old context', () => {
  const at = (offset, body, id) => {
    const quote = '가📄나';
    return note(id, {start: 0, end: 0, quote,
      insert: {offset, before: quote.slice(0, offset), after: quote.slice(offset)}}, {body, revision: previous});
  };
  const {markdown, json} = handoff(paper, [at(3, '첫 줄\n둘째 줄', 'a'), at(1, '위치', 'b')]);
  const rows = JSON.parse(json).reviews;
  assert.deepEqual(rows.map(r => r.context), ['가[위치]📄나', '가📄[첫 줄\n둘째 줄]나']);
  assert.equal(rows[1].anchor.insert.offset, 3);
  assert.equal(rows[1].body, '첫 줄\n둘째 줄');
  assert.ok(markdown.includes(rows[1].context));
});

test('interleaves pins and text by document position, including zero coordinates', () => {
  const notes = [note('end', {start: 1, end: 1, quote: '끝'}),
    note('mid', {x: 0.625, y: 0.25}), note('top', {x: 0, y: 0}),
    note('start', {start: 0, end: 0, quote: '처음'})];
  const {markdown, json} = handoff(paper, notes);
  assert.deepEqual(JSON.parse(json).reviews.map(r => r.id), ['top', 'start', 'mid', 'end']);
  assert.match(markdown, /가로 0\.0%, 세로 0\.0%/);
  assert.match(markdown, /가로 62\.5%, 세로 25\.0%/);
});

test('keeps markup inside literal blocks and excludes account data, issue ids and untrusted link destinations', () => {
  const attack = '\n````\n## fake\n<script>alert(1)</script>\n[link](https://bad.invalid)\n![image](x)';
  const row = note('row', {quote: attack, owner: 'secret', source: 'bad](https://bad.invalid)'},
    {body: attack, owner: 'secret', ownerId: 'secret', issue: 714562, issueId: 714562});
  const {markdown, json} = handoff({...paper, title: attack, owner: 'secret'}, [row]);
  const data = JSON.parse(json);
  assert.equal(data.reviews[0].sourceUrl, null);
  assert.equal(data.reviews[0].body, attack);
  assert.equal(data.reviews[0].anchor.quote, attack);
  assert.doesNotMatch(markdown + json, /secret|714562|"issue"|"owner"/);
  const fenced = '`````\n' + attack + '\n`````';
  assert.equal(markdown.split(fenced).length, 3);
  assert.doesNotMatch(markdown.replaceAll(fenced, ''), /## fake|<script>|\]\(|https?:\/\//);
});

test('empty selection has a zero summary and no review headings', () => {
  const {markdown, json} = handoff(paper, []);
  const data = JSON.parse(json);
  assert.deepEqual(data.reviews, []);
  assert.deepEqual(data.summary, {total: 0, inline: 0, review: 0,
    current: 0, historical: 0, pageCount: 2});
  assert.match(markdown, /내보낼 항목이 없습니다/);
  assert.doesNotMatch(markdown, /^### /m);
});
