import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const source = readFileSync(new URL('./inline.js', import.meta.url), 'utf8');
const inline = runInNewContext(source + '\nInlineText', {TextDecoder});
const page = {width: 160, height: 100, source: 'main.tex', words: [
  [5, 5, 30, 12, 'Before.', 0, 9],
  [5, 18, 54, 25, 'Highlighted', 1, 10],
  [59, 18, 88, 25, 'phrases', 1, 10],
  [92, 18, 111, 25, 'show', 1, 10],
  [5, 29, 51, 36, 'patterns.', 2, 10],
  [55, 29, 90, 36, 'Another', 2, 10],
  [94, 29, 133, 36, 'sentence.', 2, 10],
  [5, 41, 17, 48, 'A🌳B', 3, 20],
  [20, 41, 42, 48, 'e\u0301cole', 3, 21],
]};

test('places a bracket between words with an exact page, word, line and source excerpt', () => {
  const anchor = inline.anchor(page, 3, 3, 4);
  assert.equal(anchor.start, 3);
  assert.equal(anchor.end, 3);
  assert.equal(anchor.page, 3);
  assert.equal(anchor.source, 'main.tex');
  assert.equal(anchor.line, 10);
  assert.equal(anchor.insert.before, 'Highlighted phrases show');
  assert.equal(anchor.insert.after, ' patterns.');
  assert.equal(anchor.quote, anchor.insert.before + anchor.insert.after);
  assert.equal(inline.step(page, anchor, 1).insert.before, 'Highlighted phrases show ');
  assert.equal(inline.step(page, anchor, -1).insert.after, 'w patterns.');
  assert.equal(inline.anchor(page, 3, 4, 9).insert.after, '');
  assert.equal(inline.anchor(page, 3, 5, 0).insert.before, '');
  assert.equal(inline.step(page, inline.anchor(page, 3, 0, 0), -1), null);
  assert.equal(inline.step(page, inline.anchor(page, 3, 8, 6), 1), null);
});

test('preserves graphemes at the cursor, including emoji and combining accents', () => {
  const right = inline.step(page, inline.anchor(page, 3, 7, 1), 1);
  assert.equal(right.insert.offset, 3);
  assert.equal(right.insert.before, 'A🌳');
  assert.equal(right.insert.after, 'B');
  assert.equal(inline.step(page, right, -1).insert.before, 'A');
  assert.equal(inline.step(page, inline.anchor(page, 3, 8, 0), 1).insert.offset, 2);
});

test('maps a pointer using real glyph origins, with proportional fallback and a margin cutoff', () => {
  const svg = [92, 97, 100, 103].map(x => '<use href="#a" x="'+x+'" y="23"/>').join('');
  inline.prepare(page, new TextEncoder().encode(svg), {measureText(text) {return {width:text.length};}});
  assert.equal(inline.xAt(page.words[3], 3), 103);
  const target = inline.at(page, 102.7, 22);
  assert.equal(target.index, 3);
  assert.equal(target.offset, 3);
  assert.equal(inline.at(page, 44, 92), null);
  assert.equal(inline.at(page, 50, 32).index, 4);
  assert.equal(inline.at(page, 51, 32).offset, 9);
});

test('normalizes a single outer bracket while keeping nested citations and literal text', () => {
  assert.equal(inline.unbracket(' [여기에 [3]을 인용] '), '여기에 [3]을 인용');
  assert.equal(inline.unbracket('표 제목과\n캡션을 추가'), '표 제목과\n캡션을 추가');
  assert.equal(inline.unbracket('[1] [2]'), '[1] [2]');
});

const textPage={width:200,height:200,source:'main.tex',words:[
  [10,10,95,20,'exampleformatting',1,69],
  [102,10,138,20,'explain',1,69],
  [10,25,30,35,'what',2,69],
  [35,25,85,35,'changed?',2,69],
  [92,25,110,35,'well-',2,71],
  [10,41,80,51,'structured',3,71]
]};
const point=(index,offset)=>({index,offset});
const selected=(...args)=>inline.selection(textPage,1,...args);

test('keeps both boundaries of format in either direction through quotation and paint', () => {
  const a=point(0,7),b=point(0,13);
  const result=selected(a,b);
  assert.deepEqual(result,selected(b,a));
  assert.equal(result.quote,'format');
  assert.equal(result.startChar,7);
  assert.equal(result.endChar,13);
  assert.equal(result.line,69);
  assert.deepEqual(Array.from(inline.boxes(textPage,result)[0]),[45,10,75,20,1]);
  assert.deepEqual(Array.from(inline.boxes(textPage,{start:0,end:0})[0]),[10,10,95,20,1]);
  assert.equal(selected(a,a),null);
});

test('preserves a space across printed lines and drops edge-only white space', () => {
  const a=point(1,0),b=point(2,4);
  assert.equal(selected(a,b).quote,'explain what');
  assert.equal(selected(b,a).quote,'explain what');
  assert.equal(selected(point(0,17),point(3,0)).quote,'explain what');
  assert.equal(selected(point(1,7),point(2,0)),null);
  assert.equal(selected(point(1,8),point(2,2)).quote,'wh');
  const partial=selected(point(1,2),point(2,2));
  assert.equal(partial.quote,'plain wh');
  const rows=inline.boxes(textPage,partial);
  assert.equal(rows.length,2);
  assert.equal(rows[0][2],138);
  assert.equal(rows[1][2],20);
  assert.equal(selected(point(4,0),point(5,10)).quote,'well-structured');
});

test('line margins snap to the end of the row and selections never bisect a grapheme', () => {
  const last=inline.at(textPage,175,16,true);
  assert.equal(last.index,1);
  assert.equal(last.offset,7);
  assert.equal(inline.selection(page,1,point(7,1),point(7,2)).quote,'🌳');
  assert.equal(inline.selection(page,1,point(8,1),point(8,2)).quote,'e\u0301');
});
