// READER, POLICY, PAPERS and reviewAPI are supplied by assemble.mjs.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const user = request.headers.get('oai-authenticated-user-id');
    const headers = {'Cache-Control': 'private, no-store', 'Referrer-Policy': 'no-referrer',
      'X-Content-Type-Options': 'nosniff', 'Vary': 'oai-authenticated-user-id'};
    if (url.pathname === '/api/reviews' || url.pathname.startsWith('/api/reviews/')) {
      return reviewAPI(request, env);
    }
    if (!user || (env.OWNER_ID && user !== env.OWNER_ID)) {
      return Response.json({error:'Sign-in required.'}, {status:user ? 403 : 401, headers});
    }
    // Return only project URLs for configured manuscripts. Never expose the environment.
    if (url.pathname === '/api/project' && request.method === 'GET') {
      const paper = PAPERS.find(p => p.id === url.searchParams.get('paper'));
      const project = paper && env['OVERLEAF_' + paper.id.toUpperCase().replaceAll('-', '_')];
      const safe = /^https:\/\/www\.overleaf\.com\/project\/[a-f0-9]{24}$/.test(project);
      return Response.json({url:safe ? project : null}, {headers});
    }
    if (!['GET','HEAD'].includes(request.method) || !['/', '/index.html'].includes(url.pathname)) {
      return new Response('Not found', {status:404, headers});
    }
    return new Response(request.method === 'HEAD' ? null : READER, {headers: {
      ...headers, 'Content-Type':'text/html; charset=utf-8', 'Content-Security-Policy':POLICY
    }});
  }
};
