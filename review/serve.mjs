// Loopback-only development preview, with simulated identity. Never publish this adapter.
import {createServer} from 'node:http';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createLocalDB} from './server/local-db.mjs';

const path = resolve(process.env.FOLIO_DIST || 'dist', 'server/index.js');
const moduleURL = 'data:text/javascript;base64,' + readFileSync(path).toString('base64');
const {default:worker} = await import(moduleURL);
const port = Number(process.env.PORT || 4126);
const origin = 'http://127.0.0.1:' + port;
const DB = createLocalDB(process.env.FOLIO_DB || ':memory:');
const server = createServer(async (req, res) => {
  try {
    if (req.headers.host !== '127.0.0.1:' + port || !/^\/(?!\/)/.test(req.url)) {
      res.writeHead(403); res.end(); return;
    }
    const headers = new Headers(req.headers);
    headers.set('oai-authenticated-user-id', 'local-preview');
    const request = new Request(origin + req.url, {
      method:req.method, headers, duplex:'half',
      body:['HEAD','GET'].includes(req.method) ? undefined : req
    });
    const result = await worker.fetch(request, {DB});
    res.writeHead(result.status, Object.fromEntries(result.headers));
    res.end(Buffer.from(await result.arrayBuffer()));
  } catch (e) {
    console.error(e.message);
    if (!res.headersSent) res.writeHead(500);
    res.end();
  }
});
server.listen(port, '127.0.0.1', () => console.log('Folio preview', origin));
for (const signal of ['SIGINT','SIGTERM']) process.on(signal, () => {
  server.close(() => { DB.close(); process.exit(0); });
  server.closeAllConnections();
});
