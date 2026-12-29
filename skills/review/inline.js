// Original PDF geometry stays immutable. An insertion is a word ID plus a
// UTF-16 offset, separate from both the rendered page and the manuscript.
const InlineText = (() => {
  const positions = new WeakMap();
  const segmenter = typeof Intl.Segmenter === 'function'
    ? new Intl.Segmenter(undefined,{granularity:'grapheme'}) : null;
  function breaks(text) {
    if (segmenter) return [...Array.from(segmenter.segment(text),s=>s.index),text.length];
    const result=[0];
    for (const c of text) result.push(result.at(-1)+c.length);
    return result;
  }

  // Poppler's SVG stores individual glyph origins in page coordinates.
  // Ligatures and symbols can have different character counts. In those
  // cases distribute the original word box using proportional text advances.
  function prepare(page, bytes, measure) {
    const svg = new TextDecoder().decode(bytes);
    const byY = new Map();
    for (const match of svg.matchAll(/<use [^>]*?\bx="(-?[\d.]+)" y="(-?[\d.]+)"/g)) {
      const row = Math.round(+match[2]);
      if (!byY.has(row)) byY.set(row, []);
      byY.get(row).push(+match[1]);
    }
    const ratio = page.width / Math.ceil(page.width);
    for (const word of page.words) {
      const [x,y,x2,y2,text] = word;
      const offsets = breaks(text);
      const origins = [];
      for (let row=Math.floor(y*ratio); row<=Math.ceil(y2*ratio); row++) {
        for (const v of byY.get(row) || []) {
          if (v>=x*ratio-.2 && v<x2*ratio-.2) origins.push(v);
        }
      }
      origins.sort((a,b)=>a-b);
      const matched = origins.length===offsets.length-1 && Math.abs(origins[0]-x*ratio)<.8;
      const width = matched ? 1 : measure.measureText(text).width || 1;
      const xs = offsets.map((offset,i)=>{
        if (offset === text.length) return x2*ratio;
        if (matched) return origins[i];
        return ratio*(x + (x2-x) * measure.measureText(text.slice(0,offset)).width/width);
      });
      positions.set(word,{offsets,xs});
    }
  }
  function xAt(word, offset) {
    const glyphs=positions.get(word);
    const i=glyphs?.offsets.indexOf(offset);
    return i>=0 ? glyphs.xs[i] : word[0]+(word[2]-word[0])*offset/Math.max(word[4].length,1);
  }
  function nearestBoundary(word, x) {
    const glyphs=positions.get(word);
    const offsets=glyphs?.offsets || breaks(word[4]);
    let best=offsets[0], distance=Infinity;
    for (const offset of offsets) {
      const delta=Math.abs(xAt(word,offset)-x);
      if (delta<distance) {best=offset;distance=delta;}
    }
    return best;
  }
  function at(page, x, y, drag=false) {
    let best=null, distance=Infinity;
    page.words.forEach((w,index)=>{
      const dx=Math.max(0,w[0]-x,x-w[2]);
      const dy=Math.max(0,w[1]-y,y-w[3]);
      const center=((w[1]+w[3])/2-y)**2;
      // In a drag, white space beyond a line still belongs to that line.
      const d=drag ? 200*dy*dy+.5*center+Math.min(3,dx)**2+dx/page.width :
        dx*dx+6*dy*dy+0.04*center;
      if (d<distance) {distance=d;best=index;}
    });
    if (best===null || (!drag && distance>22*22)) return null;
    return {index:best,offset:nearestBoundary(page.words[best],x)};
  }
  function anchor(page, number, index, offset) {
    const words=page.words, target=words[index];
    const [,,,,text,row,line]=target;
    const left=[], right=[];
    let size=text.length;
    function belongs(w) {
      return line ? w[6]===line : w[5]===row;
    }
    // Short, literal excerpts avoid including adjacent cells, sections or headers.
    for (let j=index-1;j>=0 && left.length<24 && size<175;j--) {
      const w=words[j];
      if (!belongs(w) || (/[.!?]$/.test(w[4]) && !/^(al|e\.g|i\.e|Fig)\.$/i.test(w[4]))) break;
      left.unshift(w[4]);size+=w[4].length+1;
    }
    size=text.length;
    for (let j=index+1;j<words.length && right.length<24 && size<175;j++) {
      const w=words[j];
      if (!belongs(w) || (/[.!?]$/.test(words[j-1][4]) && !/^(al|e\.g|i\.e|Fig)\.$/i.test(words[j-1][4]))) break;
      right.push(w[4]);size+=w[4].length+1;
    }
    const before=((left.length?left.join(' ')+' ':'')+text.slice(0,offset)).slice(-600);
    const after=(text.slice(offset)+(right.length?' '+right.join(' '):'')).slice(0,600);
    return {page:number,start:index,end:index,x:null,y:null,line,source:page.source,
      quote:before+after,insert:{before,after,offset}};
  }
  function step(page, a, delta) {
    const i=a.start, w=page.words[i];
    const offsets=positions.get(w)?.offsets || breaks(w[4]);
    const next=offsets[offsets.indexOf(a.insert.offset)+delta];
    if (next!==undefined) return anchor(page,a.page,i,next);
    const adjacent=page.words[i+delta];
    if (!adjacent) return null;
    return anchor(page,a.page,i+delta,delta===1?0:adjacent[4].length);
  }
  // Word offsets are inclusive at the start, exclusive at the end. A single
  // plain space is present between words even when a printed line wraps.
  function gap(words, index) {
    const a=words[index], b=words[index+1];
    if (!b || (a[5]!==b[5] && /[a-z]-$/i.test(a[4]) && /^[a-z]/.test(b[4]))) return '';
    return ' ';
  }
  function compare(a,b) { return a.index-b.index || a.offset-b.offset; }
  function selection(page, number, a, b) {
    if (compare(a,b)>0) [a,b]=[b,a];
    const words=page.words;
    let {index:start,offset:startChar}=a, {index:end,offset:endChar}=b;
    if (!words[start] || !words[end] || compare(a,b)===0) return null;
    if (startChar>=words[start][4].length) {start++;startChar=0;}
    if (!endChar) {end--;endChar=words[end]?.[4].length;}
    if (start>end) return null;
    endChar=Math.min(endChar,words[end][4].length);
    if (start===end && startChar>=endChar) return null;
    // Browser selection handles can report the middle of a combined glyph.
    const stops=word=>positions.get(word)?.offsets || breaks(word[4]);
    startChar=stops(words[start]).findLast(n=>n<=startChar);
    endChar=stops(words[end]).find(n=>n>=endChar);
    let quote='',line=null;
    for (let i=start;i<=end;i++) {
      const word=words[i];
      if (!line) line=word[6] || null;
      if (i>start) quote+=gap(words,i-1);
      quote+=word[4].slice(i===start?startChar:0,i===end?endChar:undefined);
    }
    return {page:number,start,end,startChar,endChar,x:null,y:null,source:page.source,line,quote};
  }
  function boxes(page, anchor) {
    const rows=[];
    if (!page || anchor.start==null || anchor.insert) return rows;
    for (let i=anchor.start;i<=anchor.end;i++) {
      const word=page.words[i];
      if (!word) break;
      const l=i===anchor.start ? anchor.startChar ?? 0 : 0;
      const r=i===anchor.end ? anchor.endChar ?? word[4].length : word[4].length;
      const x=xAt(word,l), right=xAt(word,r);
      const last=rows.at(-1);
      if (last && last[4]===word[5]) {
        last[0]=Math.min(last[0],x);last[1]=Math.min(last[1],word[1]);
        last[2]=Math.max(last[2],right);last[3]=Math.max(last[3],word[3]);
      } else rows.push([x,word[1],right,word[3],word[5]]);
    }
    return rows;
  }
  function unbracket(value) {
    const t=value.trim();
    const enclosed=/^\[([\s\S]+)\]$/.exec(t);
    return enclosed && !enclosed[1].includes('] [') ? enclosed[1].trim() : t;
  }
  return {prepare,at,xAt,nearestBoundary,anchor,step,unbracket,gap,compare,selection,boxes};
})();
