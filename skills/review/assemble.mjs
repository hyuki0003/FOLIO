// Run in a checkout containing library.json, or point FOLIO_LIBRARY at a build.
import {readFileSync, writeFileSync, mkdirSync, cpSync, existsSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';

const root = dirname(fileURLToPath(import.meta.url));
const read = name => readFileSync(join(root, name), 'utf8');
const file = process.env.FOLIO_LIBRARY || join(root, 'library.json');
const papers = JSON.parse(readFileSync(file, 'utf8'));
const app = ['handoff.js', 'inline.js', 'app.js'].map(read).join('\n');
const style = read('style.css');
const template = read('index.html')
  .replace('<!--style-->', () => '<style>' + style + '</style>')
  .replace('<!--app-->', () => '<script>' + app + '</script>');
const toScript = value => JSON.stringify(value).replaceAll('<', '\\u003c');
const [before, after] = template.split('<!--papers-->');
if (!before || !after || !Array.isArray(papers)) throw Error('Invalid reader data');
const html = hosted => before.replace('data-mode="standalone"', 'data-mode="' + hosted + '"')
    + toScript(papers) + after;

if (process.argv[2] === '--html' && process.argv[3]) {
  const dest = resolve(process.argv[3]);
  mkdirSync(dirname(dest), {recursive:true});
  writeFileSync(dest, html('standalone'));
  console.log('Built portable reader', dest);
} else {
  const manifest = join(root, '.openai/hosting.json');
  const dest = resolve(process.env.FOLIO_DIST || join(root, 'dist'));
  const hashes = createHash('sha256').update(app).digest('base64');
  const csp = "default-src 'none'; script-src 'sha256-" + hashes
      + "'; style-src 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; "
      + "base-uri 'none'; form-action https://www.overleaf.com https://overleaf.com; object-src 'none'";
  // Validate positions without duplicating the manuscript in the Worker.
  const schema = papers.map(({id, revision, pages}) => ({
    id, revision, pages: pages.map(p => ({words:{length:p.words.length}, wordLengths:p.words.map(w=>w[4].length)}))
  }));
  const worker = [
    'const PAPERS = ' + JSON.stringify(schema) + ';',
    'const READER = ' + JSON.stringify(html('hosted')) + ';',
    'const POLICY = ' + JSON.stringify(csp) + ';',
    read('server/handler.mjs').replace('export async function reviewAPI', 'async function reviewAPI'),
    read('worker.mjs')
  ].join('\n');
  mkdirSync(join(dest, 'server'), {recursive:true});
  mkdirSync(join(dest, '.openai'), {recursive:true});
  if (existsSync(manifest)) cpSync(manifest, join(dest, '.openai/hosting.json'));
  cpSync(join(root, 'server/drizzle'), join(dest, '.openai/drizzle'), {recursive:true});
  writeFileSync(join(dest, 'server/index.js'), worker);
  console.log('Built review Worker', Buffer.byteLength(worker), 'bytes');
}
