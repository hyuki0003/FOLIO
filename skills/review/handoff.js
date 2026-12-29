// Pure export for the hosted and portable readers. Only the caller's selection is exported.
function handoff(paper, notes) {
  'use strict';
  const {repository, id, revision, pages} = paper;
  const title = paper.title || paper.name || id;
  const intents = {edit: '수정 요청', question: '질문', check: '근거 확인'};
  const point = a => Number.isFinite(a.x) && Number.isFinite(a.y);
  const lineAt = a => Number.isSafeInteger(a.line) && a.line > 0 ? a.line : null;

  // Never use a free-form field as a link destination, or point an old note at HEAD.
  function sourceAt(a, rev) {
    if (!/^[\w-]+\/[\w-][\w.-]*$/.test(repository) || !/^[\w-]+$/.test(id)
        || !/^[a-f0-9]{40}$/i.test(rev) || !['main.tex', 'references.bib'].includes(a.source)) {
      return null;
    }
    const file = 'https://github.com/' + repository + '/blob/' + rev + '/papers/' + id + '/' + a.source;
    return file + (lineAt(a) ? '#L' + a.line : '');
  }

  function record(note) {
    const {id, paper, revision: rev, kind, body, createdAt, updatedAt, version} = note;
    const {page, start, end, x, y, line, source, quote, startChar, endChar, insert} = note.anchor;
    const anchor = {page, start, end, x, y, line, source, quote, startChar, endChar};
    const review = {id, paper, revision: rev, kind, body, createdAt, updatedAt, version,
      anchor, type: 'review', current: rev === revision, sourceUrl: sourceAt(anchor, rev)};
    if (insert) {
      const {offset, before, after} = insert;
      anchor.insert = {offset, before, after};
      review.type = 'inline';
      const instruction = body.trim();
      const wrapped = instruction.startsWith('[') && instruction.endsWith(']');
      review.context = before + (wrapped ? instruction : '[' + body + ']') + after;
    }
    return review;
  }

  // Place a pin between nearby words only on its own PDF. Old page geometry is unavailable.
  function position(review) {
    const a = review.anchor;
    let word = a.start ?? -1;
    if (point(a)) {
      const page = review.current && pages[a.page - 1];
      const next = page?.words?.findIndex(([left, top, right, bottom]) =>
        top > a.y * page.height || (bottom >= a.y * page.height && (left + right) / 2 >= a.x * page.width));
      word = next >= 0 ? next - 0.5 : Number.MAX_SAFE_INTEGER;
    }
    return [review.type === 'inline' ? 0 : 1, a.page, word, a.insert?.offset ?? a.startChar ?? 0,
      a.y ?? 0, a.x ?? 0, a.end ?? 0, a.endChar ?? 0];
  }
  const reviews = notes.filter(n => n.paper === id).map(record)
    .map(review => ({review, order: position(review)}))
    .sort((a, b) => {
      for (let i = 0; i < a.order.length; i++) {
        if (a.order[i] !== b.order[i]) return a.order[i] - b.order[i];
      }
      return a.review.id.localeCompare(b.review.id);
    }).map(item => item.review);
  const total = reviews.length;
  const current = reviews.filter(r => r.current).length;
  const inline = reviews.filter(r => r.type === 'inline').length;
  const summary = {total, inline, review: total - inline,
    current, historical: total - current, pageCount: pages.length};
  const json = JSON.stringify({schema: 3, repository, paper: id, title, revision, summary, reviews}, null, 2);

  // Keep free text literal even if a reviewer includes HTML, Markdown links or entire code blocks.
  function block(text) {
    const runs = text.match(/`+/g) || [];
    const fence = '`'.repeat(runs.reduce((n, run) => Math.max(n, run.length + 1), 3));
    return fence + '\n' + text + '\n' + fence;
  }
  function label(text) {
    return String(text).replace(/[\r\n\u2028\u2029]+/g, ' ')
      .replace(/[^\p{L}\p{M}\p{N} /-]/gu, c => '&#' + c.codePointAt(0) + ';');
  }
  const lines = ['# 원고 검토 · ' + label(title), '',
    '현재 원고 ' + label(revision) + ' · ' + summary.pageCount + '쪽  ',
    '총 ' + total + '건', ''];
  if (summary.historical) lines.push('이전 버전 ' + summary.historical +
    '건은 당시 원문의 위치와 인용문을 현재 원고와 대조해 주세요.', '');
  if (!total) lines.push('내보낼 항목이 없습니다.');
  let number = 0;
  function selectionLabel(a) {
    if (a.start == null) return '페이지 전체';
    const start = (a.start + 1) + '번째 단어';
    const end = (a.end + 1) + '번째 단어';
    if (a.startChar == null) return '선택 구간 · ' + start + (a.start === a.end ? '' : '부터 ' + end + '까지');
    return '선택 구간 · ' + start + ' ' + (a.startChar + 1) + '번째 글자부터 ' +
      (a.start === a.end ? '' : end + ' ') + a.endChar + '번째 글자까지';
  }
  function group(heading, items) {
    if (!items.length) return;
    lines.push('## ' + heading + ' · ' + items.length + '건', '');
    for (const r of items) {
      const a = r.anchor;
      const location = point(a) ? '위치 표시 · 가로 ' + (a.x * 100).toFixed(1) +
        '%, 세로 ' + (a.y * 100).toFixed(1) + '%' : a.insert ? '삽입 위치 · ' + (a.start + 1) + '번째 단어' +
        (a.insert.offset ? '의 ' + a.insert.offset + '자 뒤' : ' 앞') :
        selectionLabel(a);
      const file = r.sourceUrl ? a.source : label(a.source);
      const source = file + (lineAt(a) ? ' · ' + a.line + '행 부근' : '');
      const link = r.sourceUrl ? '[' + source + '](' + r.sourceUrl + ')' : source;
      const version = Number.isSafeInteger(r.version) && r.version > 0 ? ' · 리뷰 v' + r.version : '';
      lines.push('### ' + (++number) + '. ' + a.page + '쪽 · ' + intents[r.kind], '',
        location + ' · ' + link + '  ',
        (r.current ? '현재 버전 ' : '이전 버전 ') + label(r.revision.slice(0, 7)) +
        ' · ID ' + label(r.id) + version, '');
      if (a.quote) lines.push('**원문**', '', block(a.quote), '');
      lines.push(r.type === 'inline' ? '**지시 위치**' : '**리뷰 내용**', '',
        block(r.context ?? r.body), '');
    }
  }
  group('빨간 대괄호로 남긴 부분 지시', reviews.slice(0, inline));
  group('문단·흐름 리뷰', reviews.slice(inline));
  return {markdown: lines.join('\n').trimEnd() + '\n', json};
}
