(() => {
'use strict';
const $ = (s, node=document) => node.querySelector(s);
const $$ = (s, node=document) => Array.from(node.querySelectorAll(s));
const escapeHTML = s => String(s).replace(/[&<>"']/g, ch => (
  {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]
));
const glyphs = {
  brackets:'M8 4H4v16h4m8-16h4v16h-4M14 7l-4 10',
  left:'M15 6l-6 6 6 6',right:'M9 6l6 6-6 6',
  down:'M6 9l6 6 6-6',up:'M6 15l6-6 6 6',plus:'M12 5v14M5 12h14',
  minus:'M5 12h14',close:'M6 6l12 12M6 18 18 6',check:'M5 12l4 4L19 6',
  panel:'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM9 4v16',
  panelRight:'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM15 4v16',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
  leaf:'M4.4 18.5C.3 7 10.2 4.8 20.7 3c.4 12.5-3.6 20-16.3 15.5ZM3 21l7-7 6-5m-6 5 0-4m0 4h5',
  branch:'M6 3v12m0 6a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm12-12a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM9 18q9 0 9-9',
  code:'M7 6l-6 6 6 6M17 6l6 6-6 6m-3-15-4 18',
  diff:'M7 3v9M3 7h8m-2 11h12M16 3h3q2 0 2 2v8M3 13v6q0 2 2 2h1',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 4.7 2.55C12.3 12.5 12 13 12 14m0 3h.01',
  search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0Zm-2 5.5 5 5',
  pin:'M19.5 10C19.5 15.5 12 22 12 22S4.5 15.5 4.5 10a7.5 7.5 0 1 1 15 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
  comment:'M5 4h14q2 0 2 2v10q0 2-2 2H9l-6 4V6q0-2 2-2Z',
  commentPlus:'M5 4h14q2 0 2 2v10q0 2-2 2H9l-6 4V6q0-2 2-2ZM12 8v6M9 11h6',
  copy:'M10 8h9q2 0 2 2v9q0 2-2 2h-9q-2 0-2-2v-9q0-2 2-2ZM4 16q-1 0-1-2V5q0-2 2-2h9q2 0 2 1',
  refresh:'M20 11a8 8 0 0 0-14-4L3 10m0-6v6h6m-5 3a8 8 0 0 0 14 4l3-3m0 6v-6h-6',
  cloud:'M6 18a5 5 0 0 1-1-9.9A7.3 7.3 0 0 1 19 10a4 4 0 0 1-1 8H6Zm3-5 2 2 4-4',
  lock:'M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2ZM8 10V7a4 4 0 1 1 8 0v3m-4 4v3',
  file:'M5 3h9l5 5v13H5ZM14 3v5h5M8 12h8m-8 4h6',
  edit:'M14 6l4 4M4 20l5-1L21 7q1-1 0-2l-2-2q-1-1-2 0L5 15Z',
  delete:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15m-8 4v7m4-7v7',
  history:'M3.5 11a8.5 8.5 0 1 1 1.7 6M3 5v6h6m3-4v6l4 2',
  done:'M21.5 12A9.5 9.5 0 1 1 12 2.5a9.5 9.5 0 0 1 9.5 9.5ZM7.5 12l3 3 6-6',
  github:'M12 1.35a10.78 10.78 0 0 0-3.41 21c.54.1.74-.23.74-.52v-2.01c-3.01.65-3.64-1.28-3.64-1.28-.49-1.25-1.2-1.58-1.2-1.58-.98-.67.08-.66.08-.66 1.08.08 1.65 1.12 1.65 1.12.96 1.65 2.52 1.17 3.14.89.1-.7.38-1.18.69-1.45-2.41-.28-4.94-1.21-4.94-5.34 0-1.18.42-2.14 1.11-2.9-.11-.28-.48-1.37.11-2.85 0 0 .91-.29 2.97 1.1a10.25 10.25 0 0 1 5.4 0c2.07-1.39 2.97-1.1 2.97-1.1.59 1.48.22 2.57.11 2.85.69.76 1.11 1.72 1.11 2.9 0 4.14-2.53 5.06-4.95 5.33.39.34.74.99.74 2.01v2.97c0 .29.2.62.75.52A10.78 10.78 0 0 0 12 1.35Z'
};
function icon(id) {
  return '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24"><path '+
    (id === 'github' ? 'style="fill:currentColor;stroke:none" ' : '')+'d="'+glyphs[id]+'"/></svg>';
}
$$('[data-icon]').forEach(item => item.outerHTML = icon(item.dataset.icon));
const library = JSON.parse($('#paper-data').textContent);
$('#paper-data').remove();
if (!library.length) {
  const blank = $('#empty-library').content.cloneNode(true);
  blank.querySelector('header').prepend($('.brand'));
  document.body.replaceChildren(blank);
  return;
}
const query = new URLSearchParams(location.search);
const paper = library.find(p => p.id === query.get('paper')) || library[0];
const hosted = document.documentElement.dataset.mode === 'hosted';
const repoURL = 'https://github.com/' + paper.repository;
const path = '/papers/' + paper.id + '/';
const short = rev => rev.slice(0,7);
const GH = (file, line, revision=paper.revision) =>
  repoURL + '/blob/' + revision + path + file + (line ? '#L' + line : '');
const external = (url, label, css='link') => '<a class="'+css+'" href="'+escapeHTML(url)+
    '" rel="noopener noreferrer" target="_blank">'+label+'</a>';
const clamp = (n, min, max) => Math.max(min, Math.min(max, n));
const pageAt = number => paper.pages[number - 1];
const firstPage = clamp(parseInt(query.get('page'),10) || 1, 1, paper.pages.length);
const viewport = $('#viewport'), sheets = $('#sheets'), layout = $('.layout');
const modal = $('#dialog'), content = $('#dialog-content'), composer = $('#composer');
const types = {edit:'수정 요청', question:'질문', check:'근거 확인'};
const desktopLeft = matchMedia('(min-width:1171px)');
const desktopRight = matchMedia('(min-width:921px)');
const cacheKey = 'folio:local:v1:' + paper.id;
let current = firstPage, zoom = 1, pinning = false, draft = null, quote = null;
let notes = [], selected = null, ready = false, sending = false, loading = false;
let matches = [], matchIndex = -1, toastTimer, renderFrame, projectURL = null;
let hasData = false;
const pages = [];
document.title = paper.name + ' · Folio';
$('#paper-name').textContent = paper.name;
$('#revision span').textContent = short(paper.revision);
$('#repo').href = repoURL + '/tree/' + paper.revision + path;
$('#total-pages').textContent = paper.pages.length;
function toast(message) {
  const box = $('#toast');
  clearTimeout(toastTimer);
  box.textContent = message;
  box.hidden = false;
  toastTimer = setTimeout(() => box.hidden=true, 3350);
}
function dialog(title, html, wide=false) {
  clearSelection();
  $('#dialog-title').textContent = title;
  modal.classList.toggle('wide', wide);
  content.innerHTML = html;
  content.scrollTop = 0;
  if (!modal.open) modal.showModal();
}
$('#close-dialog').onclick = () => modal.close();
modal.addEventListener('click', e => {
  if (e.target !== modal) return;
  const box = modal.getBoundingClientRect();
  if (e.clientY < box.top || e.clientY > box.bottom || e.clientX < box.left || e.clientX > box.right) modal.close();
});
function from64(s) {
  const bin = atob(s), result = new Uint8Array(bin.length);
  for (let i=0; i<bin.length; i++) result[i]=bin.charCodeAt(i);
  return result;
}
function saveFile(name, data, mime) {
  const url = URL.createObjectURL(new Blob([data],{type:mime}));
  const a = document.createElement('a');
  a.href = url; a.download = name; document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 45000);
}
async function copy(text, trigger) {
  try {
    await navigator.clipboard.writeText(text);
    if (trigger && modal.open) trigger.textContent = '복사됨';
    else toast('클립보드에 복사했습니다.');
  } catch {
    dialog('텍스트 복사','<p>아래 내용을 선택해 복사하세요.</p><textarea readonly id="manual-copy"></textarea>');
    $('#manual-copy').value = text;
    $('#manual-copy').select();
  }
}
function drawersClose() { layout.classList.remove('left-open','right-open'); }
function toggleSide(side, force) {
  const large = side === 'left' ? desktopLeft.matches : desktopRight.matches;
  if (large) {
    const cls = side + '-closed';
    layout.classList.toggle(cls, force === undefined ? !layout.classList.contains(cls) : !force);
  } else {
    const cls = side + '-open', visible = layout.classList.contains(cls);
    drawersClose();
    layout.classList.toggle(cls, force === undefined ? !visible : force);
  }
}
$$('[data-action]').forEach(el => el.onclick = () => toggleSide(el.dataset.action));
$('#scrim').onclick = drawersClose;
[desktopLeft,desktopRight].forEach((mq,i) => mq.addEventListener('change', () => {
  drawersClose();
  layout.classList.remove(i === 0 ? 'left-closed' : 'right-closed');
}));

// The image is the PDF's exact vector output. Selectable words are transparent
// and positioned in the same coordinate system, including at fractional zoom.
const measure = document.createElement('canvas').getContext('2d');
measure.font = '100px "Times New Roman", Times, serif';
const percent = (value,base) => (value / base * 100).toFixed(4) + '%';
function textLayer(page) {
  const buf = [];
  for (let i=0; i<page.words.length; i++) {
    const word = page.words[i], [,y,,bottom,text] = word;
    const x = InlineText.xAt(word,0), right = InlineText.xAt(word,text.length);
    const h = Math.max(1,bottom-y), advance = measure.measureText(text).width / 100;
    const scale = advance > 0 ? (right-x) / h / advance : 1;
    const space = InlineText.gap(page.words,i);
    buf.push('<span data-word="'+i+'" style="left:'+percent(x,page.width)+';top:'+percent(y,page.height)+
      ';font-size:'+(100*h/page.width).toFixed(5)+'cqw;transform:scaleX('+scale.toFixed(5)+')">'+escapeHTML(text)+space+'</span>');
  }
  return buf.join('');
}
async function loadPage(number) {
  const view = pages[number-1], page = pageAt(number);
  if (view.loaded) return;
  view.loaded = true;
  try {
    const bytes = new Blob([from64(page.svg)]).stream().pipeThrough(new DecompressionStream('gzip'));
    const vector = await new Response(bytes).arrayBuffer();
    InlineText.prepare(page,vector,measure);
    view.img.src = URL.createObjectURL(new Blob([vector],{type:'image/svg+xml'}));
    view.text.innerHTML = textLayer(page);
    if (notes.some(n=>n.anchor.page===number && n.anchor.start!==null)) paintAll();
    await view.img.decode();
    view.loading.remove();
  } catch {
    view.loading.innerHTML = '<button class="btn">PDF 내려받기</button>';
    view.loading.style.zIndex = 2;
    $('button',view.loading).onclick = () => downloadArtifact('pdf');
    toast('이 브라우저에서는 페이지를 표시할 수 없습니다. PDF를 내려받아 주세요.');
  }
}
const observer = new IntersectionObserver(entries => {
  for (const entry of entries) if (entry.isIntersecting) {
    loadPage(+entry.target.dataset.page);
    observer.unobserve(entry.target);
  }
},{root:viewport,rootMargin:'800px 0px'});
function createPages() {
  for (const [i,page] of paper.pages.entries()) {
    const el = document.createElement('article');
    el.className = 'sheet';
    el.dataset.page = String(i+1);
    el.setAttribute('aria-label', (i+1)+'쪽 '+page.title);
    el.style.aspectRatio = page.width+' / '+page.height;
    el.innerHTML = '<div class="loading">원고 여는 중…</div><img alt="" draggable="false">'+
      '<div class="paint" aria-hidden="true"></div><div class="live-selection" aria-hidden="true"></div>'+
      '<div lang="en" class="text-layer"></div><div class="markers"></div>';
    pages.push({el,img:$('img',el),loading:$('.loading',el),text:$('.text-layer',el),
      paint:$('.paint',el),preview:$('.live-selection',el),markers:$('.markers',el),loaded:false});
    sheets.append(el); observer.observe(el);
  }
  loadPage(firstPage);
}
function drawOutline() {
  const result = [];
  for (let i=0; i<paper.pages.length; i++) {
    const p = paper.pages[i], start = i+1;
    while (paper.pages[i+1]?.title === p.title) i++;
    const end = i+1;
    if (p.source === 'references.bib' && start > 1) result.push('<div class="section-rule"></div>');
    const flagged = notes.some(n => n.revision === paper.revision && n.anchor.page>=start && n.anchor.page<=end);
    result.push('<button data-start="'+start+'" data-end="'+end+'" class="section-btn">'+escapeHTML(p.title)+
      (flagged ? '<span class="dot" title="저장된 지시와 리뷰"></span>' : '')+
      '<span class="number">'+start+(end!==start ? '–'+end : '')+'</span></button>');
  }
  $('#sections').innerHTML = result.join('');
  updateCounter();
}
$('#sections').onclick = e => {
  const b = e.target.closest('[data-start]');
  if (b) {go(+b.dataset.start); drawersClose();}
};
function updateCounter() {
  if (document.activeElement !== $('#page-number')) $('#page-number').value = current;
  $('#prev').disabled = current <= 1;
  $('#next').disabled = current >= pages.length;
  $('#new-review span').textContent = current+'쪽 리뷰';
  $$('.section-btn').forEach(b => {
    const active = current >= +b.dataset.start && current <= +b.dataset.end;
    b.classList.toggle('current',active);
    if (active) b.setAttribute('aria-current','page');
    else b.removeAttribute('aria-current');
  });
}
function go(num, y=0, x=null) {
  current = clamp(num,1,pages.length);
  const el = pages[current-1].el;
  const pad = parseFloat(getComputedStyle(sheets).paddingTop);
  viewport.scrollTop = Math.max(0, el.offsetTop + y*el.offsetHeight - (y ? viewport.clientHeight*.34 : pad));
  if (x !== null) viewport.scrollLeft = Math.max(0, x*el.offsetWidth - viewport.clientWidth*.45);
  loadPage(current);
  updateCounter();
}
function resize(nextZoom=zoom) {
  if (!pages.length || !viewport.clientWidth) return;
  const ref = pages[current-1].el, pad = parseFloat(getComputedStyle(sheets).paddingTop);
  const before = (viewport.scrollTop + pad - ref.offsetTop)/Math.max(1,ref.offsetHeight);
  const center = (viewport.scrollLeft + viewport.clientWidth/2) / Math.max(1,viewport.scrollWidth);
  zoom = clamp(Math.round(nextZoom*100)/100,.65,3);
  const ideal = Math.min(viewport.clientWidth - 2*pad,910);
  sheets.style.setProperty('--sheet-width', Math.round(ideal*zoom)+'px');
  viewport.scrollTop = ref.offsetTop + before*ref.offsetHeight - pad;
  viewport.scrollLeft = center*viewport.scrollWidth - viewport.clientWidth/2;
  $('#fit').textContent = Math.round(zoom*100)+'%';
  $('#minus').disabled = zoom <= .65;
  $('#plus').disabled = zoom >= 3;
  writerPosition();
  hideSelection();
}
$('#fit').onclick = () => resize(1);
$('#minus').onclick = () => resize(zoom-.15);
$('#plus').onclick = () => resize(zoom+.15);
$('#prev').onclick = () => go(current-1);
$('#next').onclick = () => go(current+1);
$('#page-number').onfocus = e => e.currentTarget.select();
$('#page-number').onkeydown = e => {if (e.key === 'Enter') e.target.blur();};
$('#page-number').onblur = e => {
  const n = parseInt(e.target.value,10);
  if (Number.isFinite(n)) go(n);
  e.target.value = current;
};
viewport.onscroll = () => {
  hideSelection();
  if (renderFrame) return;
  renderFrame = requestAnimationFrame(() => {
    const scan = viewport.scrollTop + viewport.clientHeight*.34;
    let number = 1;
    for (let i=1; i<pages.length; i++) {
      if (pages[i].el.offsetTop > scan) break;
      number = i+1;
    }
    if (number !== current) {current=number; updateCounter();}
    writerPosition();
    renderFrame=0;
  });
};

// Red instructions are attached to a single boundary without mutating PDF text.
const writer = $('#inline-writer'), ink = $('#insert-field');
let penOn=false, instruction=null;
const rawInk=()=>ink.innerText.replace(/\r/g,'').trim();
const inkValue=()=>InlineText.unbracket(rawInk());
const dirtyInk=()=>!!instruction && inkValue()!==InlineText.unbracket(instruction.note?.body || '');
const onPaper=revision=>!revision || revision===paper.revision;
function penMode(value) {
  penOn=value;
  $('#pen').setAttribute('aria-pressed',String(value));
  $('#pen-tip').hidden=!value;
  sheets.classList.toggle('writing',value);
  removeGuide();
  if (value) {
    clearSelection();pinMode(false);closeFind();drawersClose();
  }
}
function removeGuide() { $('.pen-guide',sheets)?.remove(); }
function insertionLocation(event) {
  const sheet=event.target.closest('.sheet');
  if (!sheet || !pages[+sheet.dataset.page-1].loaded) return null;
  const number=+sheet.dataset.page,page=pageAt(number),rect=sheet.getBoundingClientRect();
  const pt=InlineText.at(page,(event.clientX-rect.left)/rect.width*page.width,
    (event.clientY-rect.top)/rect.height*page.height);
  return pt && {page,number,sheet,...pt};
}
function caretStyle(page,index,offset) {
  const word=page.words[index];
  return 'left:'+percent(InlineText.xAt(word,offset),page.width)+';top:'+percent(word[1]-1.4,page.height)+
    ';height:'+percent(word[3]-word[1]+2.8,page.height);
}
sheets.addEventListener('pointermove',event=>{
  if (!penOn || event.pointerType==='touch') return;
  const pt=insertionLocation(event);
  if (!pt) return removeGuide();
  let guide=$('.pen-guide',sheets);
  if (!guide) {guide=document.createElement('span');guide.className='pen-guide ink-caret';}
  guide.style.cssText=caretStyle(pt.page,pt.index,pt.offset);
  if (guide.parentElement!==pt.sheet) pt.sheet.append(guide);
});
sheets.addEventListener('pointerleave',removeGuide);
function writerPosition() {
  if (!instruction) return;
  const {anchor:a,note}=instruction;
  const area=$('.reader').getBoundingClientRect(), bounds=viewport.getBoundingClientRect();
  const room = Math.max(128,Math.min(innerHeight,window.visualViewport?.height || innerHeight,area.bottom)-bounds.top-18);
  writer.style.maxHeight=room+'px';
  const height=writer.offsetHeight, width=writer.offsetWidth;
  let x=area.width/2,y=room/2;
  const page=pageAt(a.page), word=page?.words[a.start];
  if (word && onPaper(note?.revision)) {
    const box=pages[a.page-1].el.getBoundingClientRect();
    x=box.left-area.left+InlineText.xAt(word,a.insert.offset)*box.width/page.width;
    y=box.top-bounds.top+word[3]*box.height/page.height;
  }
  const location=y+height+20<=room ? y+13 : y-height-28;
  writer.style.top=(bounds.top-area.top+clamp(location,8,Math.max(8,room-height+8)))+'px';
  writer.style.left=clamp(x-width*.48,8,Math.max(8,area.width-width-8))+'px';
}
function updateInk() {
  if (!instruction) return;
  const value=inkValue();
  const size=[...value].length;
  $('#insert-error').textContent=size>4000?'4,000자까지 저장할 수 있습니다.':'';
  $('#insert-save').disabled=sending || !ready || !value || size>4000;
  $('.insert-presets',writer).hidden=rawInk().length>0;
  writerPosition();
}
function inkEnd() {
  ink.focus({preventScroll:true});
  const range=document.createRange();
  range.selectNodeContents(ink);range.collapse(false);
  getSelection().removeAllRanges();getSelection().addRange(range);
}
function showExcerpt() {
  const {anchor:a,note}=instruction;
  $('#insert-before').textContent=a.insert.before;
  $('#insert-after').textContent=a.insert.after;
  $('#insert-location').textContent=a.page+'쪽 · '+sourceLabel(a)+(onPaper(note?.revision)?'':' · 이전 버전');
  $('#insert-step').hidden=!!note;
  if (!note) {
    $('#step-back').disabled=!InlineText.step(pageAt(a.page),a,-1);
    $('#step-forward').disabled=!InlineText.step(pageAt(a.page),a,1);
  }
  paintAll();updateInk();
}
function finishInk(force=false) {
  if (!instruction) return true;
  if (!force && (sending || (dirtyInk() && !confirm('작성 중인 부분 지시를 지울까요?')))) return false;
  writer.hidden=true;instruction=null;ink.textContent='';drawNotes();
  return true;
}
function writeAt(anchor,note=null) {
  if (!ready) {toast('연결을 확인한 뒤 다시 시도하세요.');return;}
  if (!finishInk() || !discard()) return;
  penMode(false);pinMode(false);clearSelection();closeFind();drawersClose();
  selected=note?.id || null;
  instruction={anchor,note,id:note?.id || crypto.randomUUID()};
  const word=pageAt(anchor.page)?.words[anchor.start];
  if (note && word && onPaper(note.revision)) reveal(anchor);
  writer.hidden=false;
  $('#insert-save').textContent=note?'변경 저장':hosted?'지시 저장':'로컬 저장';
  ink.textContent=InlineText.unbracket(note?.body || '');
  showExcerpt();drawNotes();inkEnd();
}
function activatePen() {
  if (!ready) {toast('검토실 연결을 확인하세요.');return;}
  if (finishInk() && discard()) penMode(!penOn);
}
$('#pen').onclick=activatePen;
$('#pen-off').onclick=()=>penMode(false);
$('#after-quote').onclick=()=>{
  if (!quote) return;
  const p=pageAt(quote.page), i=quote.end;
  writeAt(InlineText.anchor(p,quote.page,i,quote.endChar ?? p.words[i][4].length));
};
$('#insert-close').onclick=$('#insert-cancel').onclick=()=>finishInk();
function adjustInk(step) {
  if (sending || !instruction || instruction.note) return;
  const a=instruction.anchor;
  const next=InlineText.step(pageAt(a.page),a,step);
  if (next) {instruction.anchor=next;showExcerpt();ink.focus({preventScroll:true});}
}
$('#step-back').onclick=()=>adjustInk(-1);
$('#step-forward').onclick=()=>adjustInk(1);
$$('.insert-presets button').forEach(btn=>btn.onclick=()=>{
  ink.textContent=btn.textContent;updateInk();inkEnd();
});
$('.insert-context',writer).onclick=e=>{
  if (e.target!==ink && !sending && getSelection().isCollapsed) inkEnd();
};
ink.addEventListener('input',updateInk);
ink.addEventListener('keydown',e=>{
  if (e.isComposing || e.keyCode===229) return;
  if (e.key==='Enter' && !e.shiftKey) {e.preventDefault();$('#insert-save').click();}
  if (e.altKey && ['ArrowLeft','ArrowRight'].includes(e.key)) {
    e.preventDefault();adjustInk(e.key==='ArrowLeft'?-1:1);
  }
});
$('#insert-save').onclick=async ()=>{
  if (!instruction || sending || !ready || loading) return;
  const body=inkValue();
  if (!body || [...body].length>4000) return;
  const {note,anchor,id}=instruction;
  ink.contentEditable='false';$('#insert-save').disabled=true;
  const saved=note ? await mutate('PATCH',{body},note) :
    await mutate('POST',{body,kind:'edit',anchor,paper:paper.id,revision:paper.revision,id});
  ink.contentEditable='plaintext-only';
  if (!saved) {
    updateInk();
    $('#insert-error').textContent='저장을 확인하지 못했습니다. 내용을 복사한 뒤 다시 불러오세요.';
    return;
  }
  selected=saved.id;finishInk(true);
  if (desktopRight.matches) {
    toggleSide('right',true);
    $('#review-'+saved.id)?.scrollIntoView({block:'nearest'});
  }
  toast(hosted?'부분 지시를 저장했습니다.':'이 브라우저에 부분 지시를 저장했습니다.');
};
window.visualViewport?.addEventListener('resize',writerPosition);
function insertCard(a,body) {
  return '<button class="ink-quote" data-task="focus" title="원고에서 위치 확인">'+
    escapeHTML(a.insert.before)+'<strong>['+escapeHTML(InlineText.unbracket(body))+']</strong>'+
    escapeHTML(a.insert.after)+'</button>';
}

// Mouse selection follows the printed glyphs. Keyboard and touch selections
// supply browser ranges, then share the same quote and highlight geometry.
function emptyAnchor(number) {
  return {page:number,start:null,end:null,x:null,y:null,line:null,source:pageAt(number).source,quote:''};
}
let dragging=null,dragFrame=0,selectionTimer=0,pointerKind='';
function hideSelection() { $('#selection-bar').hidden=true; }
function highlight(page,row,cls) {
  const [x,y,right,bottom]=row;
  return '<div class="hl '+cls+'" style="left:'+percent(x,page.width)+
    ';top:'+percent(y-.55,page.height)+';width:'+percent(right-x,page.width)+
    ';height:'+percent(bottom-y+1.1,page.height)+'"></div>';
}
function preview(anchor) {
  if (quote && quote.page!==anchor?.page) {
    const old=pages[quote.page-1];
    old.preview.replaceChildren();
    old.text.classList.remove('exact');
  }
  quote=anchor;
  if (!anchor) return hideSelection();
  const view=pages[anchor.page-1],page=pageAt(anchor.page);
  view.preview.innerHTML=InlineText.boxes(page,anchor).map(r=>highlight(page,r,'live')).join('');
  view.text.classList.add('exact');
}
function clearSelection() {
  clearTimeout(selectionTimer);preview(null);
  if (getSelection()?.rangeCount) getSelection().removeAllRanges();
}
function endpoint(node,offset,last) {
  const el=node.nodeType===3?node.parentElement:node;
  let word=el.closest?.('[data-word]');
  if (!word && el.classList?.contains('text-layer')) {
    const i=offset-(last?1:0);
    word=el.children[i];
    if (word) offset=last?word.textContent.length:0;
  } else if (word && node.nodeType!==3) offset=offset?word.textContent.length:0;
  if (!word) return null;
  return {index:+word.dataset.word,number:+word.closest('.sheet').dataset.page,offset};
}
function showSelection() {
  if (!quote || dragging || getSelection().isCollapsed || modal.open) return hideSelection();
  const layer=pages[quote.page-1].preview;
  const first=layer.firstElementChild?.getBoundingClientRect();
  const last=layer.lastElementChild?.getBoundingClientRect();
  if (!first || !last) return hideSelection();
  const bar=$('#selection-bar'),bounds=viewport.getBoundingClientRect();
  const backwards=getSelection().direction==='backward';
  bar.hidden=false;
  const x=backwards?first.left:last.right,under=last.bottom+9,over=first.top-bar.offsetHeight-9;
  const preferOver=backwards?over>=bounds.top+4:under+bar.offsetHeight>bounds.bottom-4;
  bar.style.left=clamp(x-bar.offsetWidth*(backwards ? .35 : .65),bounds.left+6,bounds.right-bar.offsetWidth-6)+'px';
  bar.style.top=clamp(preferOver?over:under,bounds.top+2,bounds.bottom-bar.offsetHeight-2)+'px';
}
function selectionChanged() {
  if (dragging) return;
  clearTimeout(selectionTimer);
  const sel=getSelection();
  if (!sel?.rangeCount || sel.isCollapsed || pinning || penOn || modal.open) return preview(null);
  const range=sel.getRangeAt(0);
  const a=endpoint(range.startContainer,range.startOffset,false);
  const b=endpoint(range.endContainer,range.endOffset,true);
  if (!a || !b) return preview(null);
  if (a.number!==b.number) {
    preview(null);toast('한 페이지 안에서 문장을 선택해 주세요.');return;
  }
  const next=InlineText.selection(pageAt(a.number),a.number,a,b);
  if (next && quote && next.page===quote.page && next.start===quote.start && next.end===quote.end &&
      next.startChar===quote.startChar && next.endChar===quote.endChar) return;
  hideSelection();preview(next);
  if (next) selectionTimer=setTimeout(showSelection,120);
}
document.addEventListener('selectionchange',selectionChanged);

function dragPosition(view,number,x,y) {
  const box=view.el.getBoundingClientRect(),page=pageAt(number);
  return InlineText.at(page,(x-box.left)*page.width/box.width,(y-box.top)*page.height/box.height,true);
}
function updateDrag() {
  const {view,number,origin,x,y,focus}=dragging;
  const point=dragPosition(view,number,x,y);
  if (!point || (focus && !InlineText.compare(point,focus))) return;
  dragging.focus=point;
  const a=InlineText.selection(pageAt(number),number,origin,point);
  if (!a) return clearSelection();
  const start=view.text.children[a.start].firstChild,end=view.text.children[a.end].firstChild;
  const sel=getSelection();
  if (InlineText.compare(origin,point)>0) sel.setBaseAndExtent(end,a.endChar,start,a.startChar);
  else sel.setBaseAndExtent(start,a.startChar,end,a.endChar);
  preview(a);
}
function scrollDrag() {
  dragFrame=0;
  if (!dragging?.moved) return;
  const {view,x,y}=dragging, box=viewport.getBoundingClientRect(),page=view.el.getBoundingClientRect();
  const speed=(p,lo,hi)=>clamp(Math.min(0,p-lo-20)+Math.max(0,p-hi+20),-55,55)*.36;
  const dx=speed(x,box.left,box.right),dy=speed(y,box.top,box.bottom);
  const {scrollLeft,scrollTop}=viewport;
  viewport.scrollLeft+=dx;
  viewport.scrollTop+=clamp(dy,Math.min(0,page.top-box.top),Math.max(0,page.bottom-box.bottom));
  if (viewport.scrollTop!==scrollTop || viewport.scrollLeft!==scrollLeft) {
    updateDrag();dragFrame=requestAnimationFrame(scrollDrag);
  }
}
sheets.addEventListener('pointerdown',e=>{pointerKind=e.pointerType;});
sheets.addEventListener('mousedown',e=>{
  if (e.button!==0 || e.detail>1 || e.shiftKey || e.ctrlKey || e.metaKey || pinning || penOn ||
      pointerKind==='touch' || !e.target.closest('.text-layer')) return;
  const number=+e.target.closest('.sheet').dataset.page,view=pages[number-1];
  const x=e.clientX,y=e.clientY;
  const origin=dragPosition(view,number,x,y);
  if (!origin || !view.text.childElementCount) return;
  e.preventDefault();
  viewport.focus({preventScroll:true});
  clearSelection();
  dragging={view,number,origin,x,y,moved:false,focus:null};
});
document.addEventListener('mousemove',e=>{
  if (!dragging) return;
  if (!(e.buttons&1)) return endDrag();
  if (!dragging.moved && Math.hypot(e.clientX-dragging.x,e.clientY-dragging.y)<2) return;
  dragging.x=e.clientX;dragging.y=e.clientY;dragging.moved=true;
  updateDrag();
  if (!dragFrame) dragFrame=requestAnimationFrame(scrollDrag);
});
function endDrag(e) {
  if (!dragging) return;
  if (dragging.moved && e?.type==='mouseup') {
    dragging.x=e.clientX;dragging.y=e.clientY;updateDrag();
  }
  cancelAnimationFrame(dragFrame);dragFrame=0;dragging=null;
  if (quote) showSelection();
}
document.addEventListener('mouseup',endDrag);
window.addEventListener('blur',endDrag);
$('#selection-bar').onpointerdown = e => e.preventDefault();
$('#annotate').onclick = () => {
  if (quote) startReview(quote);
};
$('#copy-quote').onclick = () => {if (quote) copy(quote.quote);};
function pinMode(value) {
  if (value) {
    if (!finishInk()) return;
    penMode(false);
  }
  pinning = value;
  sheets.classList.toggle('pinning',value);
  $('#pin-tip').hidden = !value;
  $('#pin').setAttribute('aria-pressed',String(value));
  if (value) {clearSelection(); closeFind(); drawersClose();}
}
$('#pin').onclick = () => pinMode(!pinning);
$('#unpin').onclick = () => pinMode(false);
sheets.onclick = e => {
  const sheet = e.target.closest('.sheet');
  if (!sheet) return;
  const n = +sheet.dataset.page;
  if (penOn) {
    const point=insertionLocation(e);
    if (!point) {toast('문장 위나 글자 사이를 눌러 주세요.');return;}
    writeAt(InlineText.anchor(point.page,n,point.index,point.offset));
    return;
  }
  if (pinning) {
    const box = sheet.getBoundingClientRect(), point = emptyAnchor(n);
    point.x = clamp((e.clientX-box.left)/box.width,0,1);
    point.y = clamp((e.clientY-box.top)/box.height,0,1);
    const page = pageAt(n);
    let distance = Infinity;
    for (const [x,y,x2,y2,,,line] of page.words) {
      if (!line) continue;
      const d = Math.hypot((x+x2)/2-point.x*page.width,(y+y2)/2-point.y*page.height);
      if (d < distance) {distance=d; point.line=line;}
    }
    if (distance > 55) point.line=null;
    pinMode(false); startReview(point); return;
  }
  if (!getSelection()?.isCollapsed) return;
  const marker = e.target.closest('.marker');
  const word = e.target.closest('[data-word]');
  const note = marker ? notes.find(r => r.id === marker.dataset.id) : word && notes.find(r=>{
    const a=r.anchor,i=+word.dataset.word;
    if (r.revision!==paper.revision || a.page!==n ||
        a.insert || a.start===null || i<a.start || i>a.end) return false;
    const page=pageAt(n),box=sheet.getBoundingClientRect(),x=(e.clientX-box.left)*page.width/box.width;
    return (i!==a.start || a.startChar==null || x>=InlineText.xAt(page.words[i],a.startChar)) &&
      (i!==a.end || a.endChar==null || x<=InlineText.xAt(page.words[i],a.endChar));
  });
  if (note?.anchor.insert) writeAt(note.anchor,note);
  else if (note) focusReview(note,false);
};
function paintAll() {
  const overlays = pages.map(() => []), markers = pages.map(() => []), used = pages.map(() => []);
  function paint(a, cls, id, label) {
    const page = pageAt(a.page);
    if (!page) return;
    if (a.insert) {
      const style=caretStyle(page,a.start,a.insert.offset);
      overlays[a.page-1].push('<span class="ink-caret '+cls+'" style="'+style+'"></span>');
    }
    const rows = InlineText.boxes(page,a);
    for (const row of rows) overlays[a.page-1].push(highlight(page,row,cls));
    if (!id) return;
    let y = a.insert ? page.words[a.start][1]/page.height :
      a.y ?? (rows.length ? rows[0][1]/page.height : .045);
    let x = a.x ?? .953;
    if (a.x === null) {
      const bucket = used[a.page-1];
      while (bucket.some(v => Math.abs(v-y) < .029) && y < .955) y+=.031;
      bucket.push(y);
    }
    if (a.insert) {
      cls+=' ink-marker';
      label='['+label+']';
    }
    markers[a.page-1].push('<button class="marker '+cls+'" data-id="'+escapeHTML(id)+
      '" aria-label="'+escapeHTML(label)+'번 리뷰" style="top:'+percent(clamp(y,.02,.99),1)+
      ';left:'+percent(clamp(x,.02,.98),1)+'">'+label+'</button>');
  }
  matches.forEach((a,i) => paint(a, i===matchIndex ? 'match' : 'found'));
  notes.filter(n => n.revision === paper.revision).forEach((n,i) =>
    paint(n.anchor,selected === n.id ? 'focus' : '',n.id,i+1));
  if (instruction && !instruction.note) paint(instruction.anchor,'draft','draft','+');
  if (draft && (!draft.note || draft.note.revision === paper.revision)) paint(draft.anchor,'draft','draft','+');
  pages.forEach((p,i) => {p.paint.innerHTML=overlays[i].join('');p.markers.innerHTML=markers[i].join('');});
}
function reveal(a) {
  const first = pageAt(a.page)?.words[a.start];
  go(a.page,a.y ?? (first ? first[1]/pageAt(a.page).height : 0),
     a.x ?? (first ? first[0]/pageAt(a.page).width : null));
}
const searchable = paper.pages.map(p => {
  let text = '';
  const offsets = [];
  p.words.forEach((w,i) => {
    const prev = p.words[i-1];
    if (prev && prev[5] !== w[5] && /[a-z]-$/i.test(prev[4]) && /^[a-z]/.test(w[4])) {
      text = text.slice(0,-1); offsets.pop();
    } else if (i) {text+=' '; offsets.push(i);}
    const s = w[4].toLowerCase();
    text+=s;
    for (let j=0;j<s.length;j++) offsets.push(i);
  });
  return {text,offsets};
});
function jumpMatch(delta) {
  const count = matches.length;
  matchIndex = count ? (matchIndex+count+delta)%count : -1;
  $('#hits').textContent = count ? (matchIndex+1)+' / '+count : ($('#search-query').value ? '결과 없음' : '');
  $('#prev-hit').disabled = $('#next-hit').disabled = !count;
  if (count) reveal(matches[matchIndex]);
  paintAll();
}
function findText() {
  const query = $('#search-query').value.toLowerCase().trim().replace(/\s+/g,' ');
  matches = []; matchIndex = -1;
  if (query) searchable.forEach(({text,offsets},i) => {
    let start = 0;
    while ((start = text.indexOf(query,start)) >= 0) {
      const end = start+query.length-1, prev=matches.at(-1);
      if (prev?.page !== i+1 || prev?.start !== offsets[start])
        matches.push({page:i+1,start:offsets[start],end:offsets[end]});
      start = end+1;
    }
  });
  jumpMatch(1);
}
function openFind() {
  if (!finishInk()) return;
  penMode(false);pinMode(false);
  $('#search-bar').hidden = false;
  $('#find').setAttribute('aria-expanded','true');
  $('#search-query').select(); $('#search-query').focus();
  findText();
}
function closeFind() {
  $('#search-bar').hidden = true;
  $('#find').setAttribute('aria-expanded','false');
  matches = []; matchIndex = -1; paintAll();
}
$('#find').onclick = () => $('#search-bar').hidden ? openFind() : closeFind();
$('#search-query').oninput = findText;
$('#search-query').onkeydown = e => {
  if (e.key === 'Enter' && !e.isComposing) {e.preventDefault();jumpMatch(e.shiftKey ? -1 : 1);}
};
$('#prev-hit').onclick = () => jumpMatch(-1);
$('#next-hit').onclick = () => jumpMatch(1);
$('#close-find').onclick = closeFind;

// Save only by explicit action. Hosted errors never masquerade as saved local notes.
function problem(message) {
  const alert = $('#status-alert');
  alert.textContent = message || '';
  alert.hidden = !message;
  if (message) {
    const retry = document.createElement('button');
    retry.textContent='다시 불러오기'; retry.onclick=refresh;
    alert.append(retry);
  }
}
async function api(url, method='GET', payload=null) {
  const args = {method, credentials:'same-origin', cache:'no-store', headers:{Accept:'application/json'}};
  if (payload) {
    args.body = JSON.stringify(payload);
    args.headers['Content-Type']='application/json';
  }
  const response = await fetch(url,args);
  if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) {
    const e = new Error('Review API');
    e.status = response.status; throw e;
  }
  return response.json();
}
function localRead() {
  const rows = JSON.parse(localStorage.getItem(cacheKey) || '[]');
  if (!Array.isArray(rows)) throw new Error('Invalid local data');
  return rows.filter(n => n && n.paper === paper.id && Object.hasOwn(types,n.kind)
    && /^[0-9a-f-]{36}$/.test(n.id) && /^[0-9a-f]{40}$/.test(n.revision)
    && typeof n.body==='string'
    && typeof n.anchor?.quote==='string' && Number.isSafeInteger(n.anchor.page)
    && (n.revision !== paper.revision || pageAt(n.anchor.page)) && ['main.tex','references.bib'].includes(n.anchor.source));
}
function updateStorage() {
  $('#storage').innerHTML = icon(hosted ? 'cloud' : 'lock') + (hosted ?
    (loading ? '리뷰 불러오는 중' : ready ? '비공개 검토실에 연결됨' : '연결을 확인해 주세요') : '이 브라우저에만 저장');
  $('#new-review').disabled = !ready || sending || !!draft;
  $('#refresh').disabled = loading || sending;
  $('#review-export').disabled = !notes.length || loading || sending;
  if (instruction) updateInk();
  if ($('#save')) $('#save').disabled = sending || !ready || !$('#comment-text').value.trim();
}
async function refresh() {
  if (loading || sending) return;
  loading = true; updateStorage();
  try {
    const list = hosted ? (await api('/api/reviews?paper='+paper.id)).reviews : localRead();
    if (!Array.isArray(list)) throw new Error('Invalid reviews');
    notes = list; ready = true; hasData = true; problem('');
  } catch {
    ready = false;
    problem(hosted ? '리뷰를 불러오지 못했습니다. 로그인과 네트워크를 확인하세요.' :
      '이 브라우저에서 로컬 저장소에 접근할 수 없습니다.');
  } finally {
    loading=false; drawNotes();
  }
}
function localChange(method, payload, original) {
  const list=localRead(), now = new Date().toISOString();
  const index=list.findIndex(n => n.id === (original?.id || payload.id));
  if (original ? list[index]?.version !== payload.version : index !== -1) {
    const e = new Error('Conflict'); e.status=409; throw e;
  }
  let review;
  if (method==='DELETE') list.splice(index,1);
  if (method==='POST') {
    review={...payload,version:1,issue:null,updatedAt:now,createdAt:now};
    list.unshift(review);
  }
  if (method==='PATCH') {
    review={...list[index],...payload,version:payload.version+1,updatedAt:now};
    list[index]=review;
  }
  localStorage.setItem(cacheKey,JSON.stringify(list));
  return {review,deleted:method==='DELETE'};
}
async function mutate(method, input, original=null) {
  if (!ready || loading || sending) return null;
  sending=true; updateStorage();
  const payload = original ? {...input,version:original.version} : input;
  try {
    const result = hosted ? await api('/api/reviews'+(original ? '/'+original.id : ''),method,payload) :
      localChange(method,payload,original);
    if (result.deleted && original) notes=notes.filter(n=>n.id!==original.id);
    else if (result.review) {
      if (original) notes=notes.map(n=>n.id===original.id?result.review:n);
      else notes.unshift(result.review);
    } else throw new Error('No saved review');
    problem('');
    return result.review || true;
  } catch (error) {
    const msg = error.status===409 || error.status===404 ?
      '다른 곳에서 원고나 리뷰가 바뀌었습니다. 내용을 복사한 뒤 최신 상태를 불러오세요.' :
      '저장을 확인하지 못했습니다. 내용을 복사한 뒤 새로고침해 주세요.';
    problem(msg);
    if (modal.open) {
      const warning = document.createElement('p');
      warning.className='notice';warning.textContent=msg;content.append(warning);
    } else if ($('#save-error')) $('#save-error').textContent=msg;
    return null;
  } finally {
    sending=false;updateStorage();
  }
}
function stamp(ts) {
  return new Date(ts).toLocaleString('ko-KR',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'});
}
function locationLabel(a) {
  return a.page+'쪽'+(a.x !== null ? ' · 위치 표시' : a.start!==null ? ' · 선택 문장' : ' · 페이지 전체');
}
function sourceLabel(a) {
  return a.source+(a.line ? ' · '+a.line+'행 부근' : '');
}
function sourceButton(a) {
  return '<button class="meta-link" data-task="source">'+icon('code')+escapeHTML(sourceLabel(a))+'</button>';
}
function quoteBox(a, linked=false) {
  if (!a.quote) return '';
  const tag = linked ? 'button' : 'div';
  return '<'+tag+' class="quote" lang="en" '+(linked?'data-task="focus"':'')+'>'+escapeHTML(a.quote)+'</'+tag+'>';
}
function discard() {
  if (!draft) return true;
  if (sending) return false;
  if ($('#comment-text').value.trim() !== (draft.note?.body || '').trim() &&
      !confirm('저장하지 않은 내용을 지울까요?')) return false;
  draft=null;composer.hidden=true;composer.replaceChildren();drawNotes();return true;
}
function startReview(anchor, note=null) {
  if (!ready) {toggleSide('right',true);toast('연결을 확인한 뒤 다시 시도하세요.');return;}
  if (anchor.insert) {writeAt(anchor,note);return;}
  if (!finishInk() || !discard()) return;
  penMode(false);pinMode(false); clearSelection();
  if (!note) selected=null;
  draft={anchor,note,kind:note?.kind || 'edit',id:note?.id || crypto.randomUUID()};
  toggleSide('right',true);
  composer.hidden=false;
  composer.innerHTML =
    '<div class="editor-head"><strong>'+escapeHTML(locationLabel(anchor))+'</strong><div class="fill"></div>'+
    '<button class="icon-btn" id="cancel-top" aria-label="작성 취소">'+icon('close')+'</button></div>'+
    quoteBox(anchor)+sourceButton(anchor)+
    '<div class="kinds" role="group" aria-label="리뷰 유형">'+Object.entries(types).map(([key,label])=>
      '<button class="kind" data-kind="'+key+'" aria-pressed="'+(draft.kind===key)+'">'+label+'</button>').join('')+'</div>'+
    '<textarea id="comment-text" aria-label="리뷰 내용" maxlength="4000" rows="4" placeholder="어떤 부분을 어떻게 바꾸면 좋을까요?"></textarea>'+
    '<div class="meta" id="count"></div><div class="error" id="save-error" role="alert"></div>'+
    '<div class="actions no-border"><div class="fill"></div><button class="btn plain slim" id="cancel">취소</button>'+
    '<button class="btn primary slim" id="save" disabled>'+(note?'변경 저장':hosted?'리뷰 저장':'로컬 저장')+'</button></div>';
  const field = $('#comment-text');
  field.value=note?.body || '';
  $('#cancel').onclick = $('#cancel-top').onclick = discard;
  $('.meta-link',composer).onclick = () => showSource(anchor,note?.revision);
  $$('.kind',composer).forEach(k => k.onclick = () => {
    draft.kind=k.dataset.kind;
    $$('.kind',composer).forEach(b=>b.setAttribute('aria-pressed',String(b===k)));
  });
  field.oninput = () => {
    $('#count').textContent = field.value.length.toLocaleString('ko-KR')+' / 4,000';
    updateStorage();
  };
  field.oninput();
  $('#save').onclick = async () => {
    const body = field.value.trim();
    if (!body || !draft || sending) return;
    const {id,kind}=draft;
    field.readOnly=true;
    const result = note ? await mutate('PATCH',{kind,body},note) :
      await mutate('POST',{id,paper:paper.id,revision:paper.revision,anchor,kind,body});
    field.readOnly=false;
    if (!result) return;
    draft=null;composer.hidden=true;composer.replaceChildren();selected=result.id;
    drawNotes();
    $('#review-'+result.id)?.scrollIntoView({block:'nearest'});
    toast(hosted ? '검토실에 저장했습니다.' : '이 브라우저에 저장했습니다.');
  };
  field.onkeydown = e => {
    if (e.key==='Enter' && (e.ctrlKey||e.metaKey) && !e.isComposing) {e.preventDefault();$('#save').click();}
  };
  drawNotes();
  $('.review-scroll').scrollTop=0;
  field.focus({preventScroll:true});
}
$('#new-review').onclick = () => startReview(emptyAnchor(current));
$('#refresh').onclick = refresh;
const illustration = '<svg viewBox="0 0 164 112" fill="none" aria-hidden="true">'+
  '<ellipse cx="82" cy="95" rx="59" ry="8" fill="#edf4f0"/>'+
  '<path d="M43 86C12 39 59 12 95 16c39 5 58 31 34 65" fill="#f2f8f5"/>'+
  '<g transform="rotate(-10 66 51)"><rect x="36" y="19" width="68" height="72" rx="6" fill="#cce7dc" stroke="#8eb9a6" stroke-width="1.6"/></g>'+
  '<rect x="46" y="14" width="68" height="78" rx="6" fill="#fff" stroke="#49766b" stroke-width="1.8"/>'+
  '<rect x="55" y="43" width="48" height="9" rx="2" fill="#f9de83"/>'+
  '<path d="M57 26h23m-23 12h44M57 47h39M57 57h42M57 66h26M57 75h18" stroke="#698e84" stroke-width="2.3" stroke-linecap="round"/>'+
  '<path d="M97 49h34a6 6 0 0 1 6 6v22a6 6 0 0 1-6 6h-20L99 93V83h-2a6 6 0 0 1-6-6V55a6 6 0 0 1 6-6Z" fill="#147963" stroke="#086451" stroke-width="1.5"/>'+
  '<path d="M114 59v14m-7-7h14" stroke="white" stroke-width="3" stroke-linecap="round"/>'+
  '<path d="M127 34l5-5m2 12 7-1M25 60l-5-4m9 13-6 2" stroke="#60a78e" stroke-width="2" stroke-linecap="round"/></svg>';
function emptyState() {
  if (!hasData) return '<div class="empty"><p>'+(loading?'리뷰를 불러오는 중입니다.':'저장된 리뷰를 확인할 수 없습니다.')+'</p></div>';
  return '<div class="empty">'+illustration+'<h3>첫 리뷰를 남겨 보세요</h3>'+
    '<p>문단은 드래그해서 검토하고, 단어나 인용을 바꿀 곳은 <button id="empty-pen" data-task="pen">[부분 지시]</button>로 표시하세요.</p>'+
    '<button class="helper-link" data-task="help">'+icon('help')+'리뷰 남기는 방법</button></div>';
}
function noteCard(n) {
  const a=n.anchor, old=n.revision !== paper.revision, inline=!!a.insert;
  return '<article id="review-'+n.id+'" data-id="'+n.id+'" class="comment-card'+(n.id===selected?' selected':'')+'">'+
    '<div class="comment-head"><button class="anchor-btn" data-task="focus">'+icon(a.x===null?'file':'pin')+a.page+'쪽</button>'+
    '<span class="tag '+(inline?'red-tag':n.kind)+'">'+(inline?'[부분 지시]':types[n.kind])+'</span><div class="fill"></div>'+
    '<button class="icon-btn" data-task="edit" title="리뷰 수정" aria-label="리뷰 수정">'+icon('edit')+'</button>'+
    '<button class="icon-btn" data-task="delete" title="리뷰 삭제" aria-label="리뷰 삭제">'+icon('delete')+'</button></div>'+
    (old ? '<div class="notice">이전 원고 · '+short(n.revision)+'</div>' : '')+
    (inline ? insertCard(a,n.body) : quoteBox(a,true)+'<p class="comment-body">'+escapeHTML(n.body)+'</p>')+
    sourceButton(a)+'<div class="actions"><span class="comment-timing">'+escapeHTML(stamp(n.updatedAt))+'</span>'+
    '<button data-task="export" class="action-link">'+icon('download')+'내보내기</button></div></article>';
}
function drawNotes() {
  const filtered=notes.filter(n=>n.id!==draft?.note?.id);
  $('#review-count').textContent=notes.length;
  $('#bubble').hidden=!notes.length;
  $('#bubble').textContent=notes.length;
  $('#review-list').innerHTML=filtered.length?filtered.map(noteCard).join(''):draft?'':emptyState();
  drawOutline();paintAll();updateStorage();
}
function focusReview(n, fromCard) {
  if (n.revision!==paper.revision) return showSource(n.anchor,n.revision);
  selected=n.id;drawNotes();reveal(n.anchor);
  if (fromCard && !desktopRight.matches) drawersClose();
  else {
    toggleSide('right',true);
    $('#review-'+n.id)?.scrollIntoView({block:'nearest'});
  }
}
$('#review-list').onclick = async e => {
  const task=e.target.closest('[data-task]')?.dataset.task;
  if (task==='help') return showHelp();
  if (task==='pen') return activatePen();
  const n=notes.find(item=>item.id===e.target.closest('.comment-card')?.dataset.id);
  if (!n || !task || sending) return;
  if (task==='focus') focusReview(n,true);
  if (task==='edit') startReview(n.anchor,n);
  if (task==='source') showSource(n.anchor,n.revision);
  if (task==='export') showExport(n);
  if (task==='delete') {
    const label=n.anchor.insert?'부분 지시':'리뷰';
    dialog(label+' 삭제','<p>'+n.anchor.page+'쪽에 남긴 '+label+'를 삭제하면 되돌릴 수 없습니다.</p>'+
      '<div class="dialog-actions"><button class="btn" id="keep">취소</button><button class="btn critical" id="delete-review">삭제</button></div>');
    $('#keep').onclick = () => modal.close();
    $('#delete-review').onclick = async () => {
      if (await mutate('DELETE',{},n)) {
        if (selected===n.id) selected=null;
        modal.close();drawNotes();toast(label+'를 삭제했습니다.');
      }
    };
  }
};

// Hand off only the requested scope. Exports never update a review or send a message.
function showExport(only=null) {
  const available=only?[only]:notes;
  dialog(only?'이 항목 내보내기':'지시와 리뷰 내보내기',
    '<p class="hint">파일 하나를 대화에 첨부하면 원고 버전, 수정 위치와 요청 내용을 함께 전달할 수 있습니다.</p>'+
    (only?'':'<label class="handoff-type"><span>내보낼 항목</span><select id="export-type">'+
      '<option value="all">지시와 리뷰 전체</option><option value="inline">부분 지시만</option>'+
      '<option value="review">문단·흐름 리뷰만</option></select>'+icon('down')+'</label>')+
    '<div class="handoff-counts" id="handoff-counts" aria-live="polite"></div>'+
    '<div id="handoff-files">'+fileRow('md','file','Markdown','원문과 대괄호 지시, 리뷰를 읽기 좋게 정리')+
    fileRow('json','code','JSON','정확한 글자 위치와 좌표, 작성 당시 버전 포함')+
    '<div class="dialog-actions"><button class="btn" id="copy-handoff">'+icon('copy')+'내용 복사</button></div></div>'+
    ((draft||instruction)?'<p class="notice">저장 전인 내용은 제외됩니다.</p>':''));
  function update() {
    const type=only?'all':$('#export-type').value;
    const selectedNotes=available.filter(n=>type==='all'||(type==='inline')===!!n.anchor.insert);
    const inline=selectedNotes.filter(n=>n.anchor.insert).length;
    const old=selectedNotes.filter(n=>n.revision!==paper.revision).length;
    $('#handoff-counts').innerHTML=selectedNotes.length?
      '<strong>'+selectedNotes.length+'건 선택</strong><span>부분 지시 '+inline+' · 리뷰 '+(selectedNotes.length-inline)+'</span>'+
      (old?'<small>이전 버전 '+old+'건 포함</small>':''):'이 조건에 해당하는 항목이 없습니다.';
    $('#handoff-files').hidden=!selectedNotes.length;
    const file=handoff(paper,selectedNotes);
    const slug=paper.id+'-'+(only?only.id.slice(0,8):type)+'-'+short(paper.revision);
    const copyButton=$('#copy-handoff');
    copyButton.innerHTML=icon('copy')+'내용 복사';
    copyButton.onclick=()=>copy(file.markdown,copyButton);
    $('[data-file=md]').onclick=()=>saveFile(slug+'.md',file.markdown,'text/markdown;charset=utf-8');
    $('[data-file=json]').onclick=()=>saveFile(slug+'.json',file.json,'application/json');
  }
  $$('select',content).forEach(field=>field.onchange=update);
  update();
}
function fileRow(key,ico,title,desc) {
  return '<button class="file-link" data-file="'+key+'">'+icon(ico)+'<span><strong>'+escapeHTML(title)+
    '</strong><small>'+escapeHTML(desc)+'</small></span><span class="fill"></span>'+icon('download')+'</button>';
}
function downloadArtifact(key) {
  if (key==='pdf') saveFile(paper.id+'.pdf',from64(paper.pdf),'application/pdf');
  if (key==='zip') saveFile(paper.id+'-overleaf.zip',from64(paper.zip),'application/zip');
  if (key==='main.tex' || key==='references.bib') saveFile(key,paper.sources[key],'text/plain;charset=utf-8');
  if (key==='handoff') showExport();
}
content.addEventListener('click',e=>{
  const button=e.target.closest('[data-file]');
  if (button) downloadArtifact(button.dataset.file);
});
$('#review-export').onclick=()=>showExport();
$('#downloads').onclick = () => dialog('파일 다운로드',
  '<p class="hint">'+escapeHTML(paper.title)+' · '+short(paper.revision)+'</p>'+
  fileRow('pdf','file','검토용 PDF',paper.pages.length+'쪽 · 원본 PDF')+
  fileRow('zip','leaf','Overleaf용 ZIP','컴파일에 필요한 파일을 프로젝트 루트에 배치')+
  fileRow('main.tex','code','main.tex','LaTeX 원고')+
  fileRow('references.bib','code','references.bib','BibTeX 참고문헌')+
  (notes.length ? fileRow('handoff','comment','지시와 리뷰 내보내기','Markdown 또는 JSON · '+notes.length+'건') : ''));
$('#overleaf').onclick = () => {
  dialog('Overleaf로 열기',
    '<h3>새 프로젝트 만들기</h3><p>아래 버튼을 누르면 현재 버전의 소스 ZIP을 Overleaf로 보냅니다. 원고와 참고문헌만 포함하며 리뷰는 검토실에 남습니다.</p>'+
    '<form method="post" action="https://www.overleaf.com/docs" target="_blank" rel="noopener noreferrer" id="import-project">'+
    '<input type="hidden" name="snip_uri"><input type="hidden" name="main_document" value="main.tex">'+
    '<button type="submit" class="btn primary btn-block">'+icon('leaf')+'새 프로젝트로 가져오기</button></form>'+
    '<hr><h3>기존 프로젝트에서 편집하기</h3>'+
    '<p>원고 파일을 내려받아 기존 편집본과 비교한 뒤 업로드하세요. 검토실에 저장한 내용은 기존 프로젝트에 자동으로 반영되지 않습니다.</p>'+
    fileRow('zip','download','소스 ZIP 받기','main.tex · references.bib')+
    '<div class="dialog-actions"><button class="btn" data-file="main.tex">main.tex</button><button class="btn" data-file="references.bib">references.bib</button>'+
    external(projectURL || 'https://www.overleaf.com/project',projectURL?'기존 프로젝트 열기':'내 프로젝트 목록','btn')+'</div>');
  $('[name="snip_uri"]').value='data:application/zip;base64,'+paper.zip;
};
function showLibrary() {
  dialog('원고 목록',library.map(p =>
    '<button class="file-link '+(p===paper?'selected':'')+'" data-paper="'+escapeHTML(p.id)+'">'+icon('file')+
    '<span><strong>'+escapeHTML(p.title)+'</strong><small>'+p.pages.length+'쪽 · '+short(p.revision)+'</small></span>'+
    (p===paper?icon('check'):'')+'</button>').join('')+
    '<div class="dialog-actions">'+external(repoURL+'/tree/main/papers',icon('github')+'GitHub 원고 목록','btn')+
    '<button class="btn" id="view-revision">'+icon('branch')+'버전 정보</button></div>');
  $$('[data-paper]',content).forEach(btn=>btn.onclick=()=>{
    if (btn.dataset.paper===paper.id) return modal.close();
    if (!finishInk() || !discard()) return;
    const url=new URL(location.href);
    url.search='';url.hash='';url.searchParams.set('paper',btn.dataset.paper);location.href=url.href;
  });
  $('#view-revision').onclick=showRevision;
}
function reviewHistory() {
  if (!paper.reviewHistory?.length) return '';
  const kst=entry=>escapeHTML(entry.receivedAt.slice(0,19).replace('T',' '));
  const rows=paper.reviewHistory.map((group,i)=>{
    const first=group.rounds.find(entry=>entry.round===0);
    const entries=group.rounds.map(entry=>{
      const label=entry.round ? entry.round+'차 재심' : '최초 심사';
      const time='<time datetime="'+escapeHTML(entry.receivedAt)+'">'+kst(entry)+'</time>';
      const pdf=entry.pdf ? external(GH(entry.pdf,null,'main'),
        '<span class="sr-only">심사 요청 '+group.request+' '+label+' </span>PDF') : '';
      return '<dt>'+label+'</dt><dd>'+external(GH(entry.report,null,'main'),time)+pdf+'</dd>';
    }).join('');
    const summary=group.summary ? external(GH(group.summary,null,'main'),'심사 요청 '+group.request+' 기록 보기') : '';
    return '<details'+(i===0?' open':'')+'><summary>심사 요청 '+group.request+
      (first?'<span> · '+kst(first)+'</span>':'')+
      '</summary><dl>'+entries+'</dl>'+summary+'</details>';
  }).join('');
  return '<section class="panel-history"><h3>독립 심사 이력</h3>'+
    '<p class="hint">R1 수신 일시(KST)를 누르면 보고서가 열립니다.</p>'+rows+
    external(GH('README.md#독립-심사',null,'main'),'전체 심사 이력 보기')+'</section>';
}
function showRevision() {
  dialog('검토 중인 버전','<h3>'+escapeHTML(paper.title)+'</h3>'+
    '<p>이 검토본은 GitHub 커밋 '+external(repoURL+'/commit/'+paper.revision,short(paper.revision))+'에 고정되어 있습니다. 새 원고를 발행할 때까지 페이지 번호와 인용문이 유지됩니다.</p>'+
    '<p class="hint">'+escapeHTML(paper.repository+path)+'</p>'+
    reviewHistory()+
    '<div class="dialog-actions">'+external(repoURL+'/commits/main'+path+'main.tex',icon('history')+'변경 이력','btn')+
    external(repoURL+'/tree/'+paper.revision+path,icon('github')+'원본 파일','btn')+
    '<button class="btn primary" id="version-diff">버전 비교</button></div>');
  $('#version-diff').onclick=showDiff;
}
$('#library').onclick=showLibrary;
$('#revision').onclick=showRevision;
function showHelp() {
  dialog('지시와 리뷰 남기는 방법','<h3>글자 사이에 부분 지시 넣기</h3>'+
    '<p>상단의 <b class="red-text">[부분 지시]</b>를 누른 뒤 원고에서 단어나 글자 사이를 선택하세요. 빨간 대괄호에 요청을 적고 저장합니다. 화살표로 위치를 한 글자씩 옮길 수 있습니다. Enter로 저장하고 Shift + Enter로 줄을 바꿉니다.</p>'+
    '<h3>문단과 흐름 검토</h3><p>본문을 드래그하고 ‘리뷰 남기기’를 누르세요. ‘뒤에 지시’를 선택하면 선택 끝에 짧은 지시를 덧붙입니다. 표와 그림은 위치 지정으로 표시하세요.</p>'+
    '<h3>수정 요청 전달</h3><p>지시와 리뷰를 Markdown이나 JSON으로 내보내 대화에 첨부하세요. 내보내도 목록에 남습니다. '+(hosted?'수정본을 GitHub와 Folio에 올린 뒤 반영한 항목만 삭제합니다.':'오프라인 리뷰는 이 브라우저에만 저장됩니다. 반영한 항목은 휴지통으로 삭제하세요.')+'</p>'+
    '<p class="hint">LaTeX 줄 번호는 원문을 찾기 위한 근삿값입니다. 표, 수식, 줄바꿈에서는 표시된 위치와 인용문을 함께 확인하세요.</p>'+
    '<hr><p class="hint">[ 부분 지시 · / 검색 · PageUp / PageDown 페이지 이동 · Esc 닫기 · Ctrl 또는 ⌘ + Enter 리뷰 저장</p>');
}
$('#help').onclick=showHelp;
function sourceRow(line, label, css='') {
  return '<div class="code-row '+css+'"><span>'+escapeHTML(label)+'</span><span>'+escapeHTML(line||' ')+'</span></div>';
}
function showSource(anchor, revision=paper.revision) {
  if (revision!==paper.revision) {
    dialog('이전 버전의 리뷰','<p>이 리뷰는 '+escapeHTML(short(revision))+' 버전 '+anchor.page+'쪽에 남겼습니다.</p>'+
      quoteBox(anchor)+'<div class="dialog-actions">'+external(GH('exports/preview.pdf',null,revision),'이전 PDF','btn')+
      external(GH(anchor.source,anchor.line,revision),icon('github')+'당시 원문','btn primary')+'</div>');
    return;
  }
  const file=anchor.source;
  dialog('LaTeX 원문','<p class="hint">'+escapeHTML(sourceLabel(anchor))+' · '+short(revision)+'</p>'+
    '<div class="code-box" tabindex="0" id="source-code"></div><div class="dialog-actions">'+
    '<button id="other-source" class="btn">'+(file==='main.tex'?'references.bib':'main.tex')+'</button>'+
    external(GH(file,anchor.line),icon('github')+'GitHub에서 보기','btn primary')+'</div>',true);
  const code=$('#source-code');
  code.innerHTML=paper.sources[file].split('\n').map((l,i)=>sourceRow(l,i+1,i+1===anchor.line?'jump':'')).join('');
  const hit=$('.jump',code);
  if (hit) code.scrollTop=hit.getBoundingClientRect().top-code.getBoundingClientRect().top-55;
  $('#other-source').onclick=()=>showSource({...anchor,source:file==='main.tex'?'references.bib':'main.tex',line:null});
}
$('#source').onclick=()=>{
  const a=emptyAnchor(current);
  a.line=pageAt(current).words.find(w=>w[6])?.[6] || null;
  showSource(a);
};
// Line-level LCS is bounded before allocation and runs entirely in the browser.
function diffLines(before,after) {
  const split=text=>text.replace(/\r\n?/g,'\n').replace(/\n$/,'').split('\n');
  const a=split(before), b=split(after);
  if ((a.length+1)*(b.length+1)>5000000) return null;
  const columns=b.length+1, table=new Uint32Array((a.length+1)*columns);
  for (let i=a.length-1;i>=0;i--) for (let j=b.length-1;j>=0;j--) {
    const pos=i*columns+j;
    table[pos]=a[i]===b[j]?1+table[pos+columns+1]:Math.max(table[pos+columns],table[pos+1]);
  }
  let i=0,j=0,added=0,removed=0;
  const lines=[];
  while (i<a.length || j<b.length) {
    if (i<a.length && j<b.length && a[i]===b[j]) {i++;j++;continue;}
    const pos=i*columns+j;
    if (i<a.length && (j===b.length || table[pos+columns]>=table[pos+1])) {
      lines.push(sourceRow(a[i], '− '+(i+1),'minus'));i++;removed++;
    } else {
      lines.push(sourceRow(b[j], '+ '+(j+1),'plus'));j++;added++;
    }
  }
  return {lines,added,removed};
}
function showDiff() {
  dialog('버전 비교','<p>기기에서 이전 원고를 선택하면 현재 검토본과 다른 줄을 표시합니다. 선택한 파일은 브라우저 안에서만 처리합니다.</p>'+
    '<input class="compare-input" type="file" accept=".tex,.bib" id="compare-file" aria-label="이전 원고 또는 참고문헌">'+
    '<div id="diff-result" aria-live="polite"></div><div class="dialog-actions">'+
    external(repoURL+'/compare/'+paper.revision+'...main',icon('github')+'GitHub 최신 버전과 비교','btn')+'</div>',true);
  $('#compare-file').onchange=async e=>{
    const file=e.target.files[0], result=$('#diff-result');
    if (!file) return;
    if (!/\.(tex|bib)$/i.test(file.name) || file.size>500000) {
      result.textContent='500 KB 이하의 .tex 또는 .bib 파일을 선택하세요.';return;
    }
    const key=/\.bib$/i.test(file.name)?'references.bib':'main.tex';
    try {
      const diff=diffLines(await file.text(),paper.sources[key]);
      if (!diff) {result.textContent='파일이 너무 깁니다. GitHub에서 비교하세요.';return;}
      result.innerHTML=diff.lines.length ?
        '<p class="hint">이전 파일에서 삭제 '+diff.removed+'행 · 현재 '+key+'에서 추가 '+diff.added+'행</p><div class="code-box">'+diff.lines.join('')+'</div>' :
        '<p>현재 '+key+' 파일과 내용이 같습니다.</p>';
    } catch {result.textContent='선택한 파일을 읽지 못했습니다.';}
  };
}
$('#compare').onclick=showDiff;
document.addEventListener('keydown',e=>{
  if (modal.open || e.isComposing) return;
  if (e.key==='Escape') {
    if (!$('#selection-bar').hidden) clearSelection();
    else if (!$('#search-bar').hidden) closeFind();
    else if (penOn) penMode(false);
    else if (instruction) finishInk();
    else if (pinning) pinMode(false);
    else if (draft) discard();
    else drawersClose();
    return;
  }
  if (e.target.isContentEditable || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
  if (e.key==='[' && !e.ctrlKey && !e.metaKey && !e.altKey) {
    e.preventDefault();
    if (!$('#selection-bar').hidden && quote) $('#after-quote').click();
    else activatePen();
  }
  if (e.key==='/' || ((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='f')) {e.preventDefault();openFind();}
  if (e.key==='PageDown' || e.key==='PageUp') {e.preventDefault();go(current+(e.key==='PageDown'?1:-1));}
});
window.addEventListener('beforeunload',e=>{
  if (dirtyInk() || (draft && $('#comment-text')?.value.trim() !== (draft.note?.body || '').trim())) {
    e.preventDefault();e.returnValue='';
  }
});
if (!hosted) window.addEventListener('storage',e=>{if (e.key===cacheKey) refresh();});
createPages();
drawOutline();
resize();go(firstPage);
new ResizeObserver(()=>resize()).observe(viewport);
refresh();
if (hosted) api('/api/project?paper='+paper.id).then(result=>{
  if (/^https:\/\/www\.overleaf\.com\/project\/[a-f0-9]{24}$/.test(result.url)) projectURL=result.url;
}).catch(()=>{ /* The project list remains available if no mapping can be loaded. */ });
})();
