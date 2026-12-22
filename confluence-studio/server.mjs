import { createServer, request as backendRequest } from 'node:http';
import { createReadStream } from 'node:fs';
import { pipeline } from 'node:stream/promises';
import { readFile, stat } from 'node:fs/promises';

const { config } = JSON.parse(await readFile(new URL('./package.json', import.meta.url)));
const host = process.env.FRONTEND_HOST || '127.0.0.1';
const port = Number(process.env.FRONTEND_PORT || config.frontend_port);
const backendPort = Number(process.env.BACKEND_PORT || config.backend_port);
const loginUrl = process.env.PLATFORM_LOGIN_URL || 'https://axforwork.wia.co.kr/';
const assets = new Map([
  ['/', ['introduction.html', 'text/html']],
  ['/introduction.css', ['introduction.css', 'text/css']],
  ['/introduction.js', ['introduction.js', 'text/javascript']],
  ['/agent', ['index.html', 'text/html']],
  ['/brand/confluence.svg', ['brand/confluence.svg', 'image/svg+xml']],
  ['/brand/paper-studio.webp', ['brand/paper-studio.webp', 'image/webp']],
  ['/studio-user-guide.pdf', ['studio-user-guide.pdf', 'application/pdf']],
  ['/access-token-guide.pdf', ['access-token-guide.pdf', 'application/pdf']],
  ['/favicon.svg', ['favicon.svg', 'image/svg+xml']],
  ['/studio.css', ['studio.css', 'text/css']],
  ['/marketplace.js', ['marketplace.js', 'text/javascript']],
  ['/templates.js', ['templates.js', 'text/javascript']],
  ['/draft-editor.js', ['draft-editor.js', 'text/javascript']],
  ['/admin.js', ['admin.js', 'text/javascript']],
  ['/admin.css', ['admin.css', 'text/css']],
  ['/page-edit.js', ['page-edit.js', 'text/javascript']],
  ['/connection.js', ['connection.js', 'text/javascript']],
]);

for (const ext of ['docx', 'md', 'pdf', 'pptx', 'html', 'xlsx']) {
  assets.set('/icons/' + ext + '.svg', ['icons/' + ext + '.svg', 'image/svg+xml']);
}

createServer(async (request, response) => {
  response.setHeader('Cache-Control', 'no-store');
  response.setHeader('X-Content-Type-Options', 'nosniff');
  response.setHeader('Referrer-Policy', 'no-referrer');
  response.setHeader('Content-Security-Policy',
    "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self' data:; media-src 'self'; script-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'");
  const path = request.url.split('?')[0];
  if (path === '/agent/') {
    response.writeHead(308, { Location: '../agent' + request.url.slice(path.length) }).end();
    return;
  }
  if (path === '/login' && request.method === 'GET') {
    const destination = new URL('/login', loginUrl);
    destination.searchParams.set('next', '/confluencestudio/agent');
    const localHost = /^(localhost|127\.0\.0\.1)(?::[0-9]+)?$/.exec(request.headers.host || '');
    if (localHost && ['localhost', '127.0.0.1'].includes(destination.hostname)) {
      destination.hostname = localHost[1];
    }
    response.writeHead(302, { Location: destination.href }).end();
    return;
  }
  const readConnection = path === '/api/connection' && request.method === 'GET';
  const studioPost = request.method === 'POST' && ['/api/admin/overview','/api/admin/work','/api/admin/tokens','/api/admin/templates','/api/edit/load','/api/edit/resume','/api/edit/revise','/api/edit/save','/api/activity/view', '/api/connection', '/api/spaces', '/api/spaces/list', '/api/templates/preview', '/api/templates/extract', '/api/templates/save', '/api/templates/rename', '/api/templates/delete', '/api/marketplace/share', '/api/marketplace/list', '/api/marketplace/preview', '/api/marketplace/withdraw', '/api/marketplace/copy', '/api/pages', '/api/draft', '/api/draft/preview', '/api/draft/revise', '/api/draft/publish', '/api/draft/history/list', '/api/draft/history/get', '/api/draft/history/remove', '/api/draft/history/save', '/api/draft/history/publish'].includes(path);
  if (readConnection || studioPost || (path === '/api/edit/image' && request.method === 'GET')) {
    let body;
    if (request.method === 'POST') {
      const origin = request.headers.origin;
      if (request.headers['x-studio-request'] !== '1' ||
          request.headers['sec-fetch-site'] === 'cross-site' ||
          (origin && !['https://' + request.headers.host, 'http://' + request.headers.host].includes(origin))) {
        response.writeHead(403).end();
        return;
      }
      if (request.headers['content-type']?.split(';')[0] !== 'application/json') {
        response.writeHead(415).end();
        return;
      }
      const chunks = [];
      let size = 0;
      try {
        for await (const chunk of request) {
          size += chunk.length;
          if (size > (['/api/draft/publish','/api/draft/history/save'].includes(path) ? 48000000 : path === '/api/draft' ? 11500000 : path === '/api/templates/save' ? 2010000 : path.startsWith('/api/edit/') ? 3500000 : ['/api/draft/preview', '/api/draft/revise'].includes(path) ? 900000 : 12000)) {
            response.writeHead(413).end();
            return;
          }
          chunks.push(chunk);
        }
      } catch {
        response.destroy();
        return;
      }
      body = Buffer.concat(chunks);
    }
    const session = (request.headers.cookie || '').split(';').map(s => s.trim())
      .find(s => s.startsWith('ax_platform_session='));
    const upstream = backendRequest({
      host: '127.0.0.1', port: backendPort, path: path === '/api/edit/image' ? request.url : path, method: request.method,
      headers: { Cookie: session || '', 'Content-Type': 'application/json', 'X-Studio-Request': '1' },
      timeout: ['/api/draft/publish','/api/draft/history/publish'].includes(path) ? 120000 : (path.startsWith('/api/edit/') || path === '/api/pages') ? 45000 : (path.startsWith('/api/draft') || path.startsWith('/api/templates')) ? 30000 : 12000,
    }, reply => {
      response.writeHead(reply.statusCode, { 'Content-Type': reply.headers['content-type'] || 'application/json', 'X-Accel-Buffering': 'no' });
      reply.pipe(response);
    });
    upstream.on('timeout', () => upstream.destroy());
    upstream.on('error', () => {
      if (!response.headersSent) response.writeHead(503);
      response.end();
    });
    upstream.end(body);
    return;
  }
  if (!['GET', 'HEAD'].includes(request.method)) {
    response.writeHead(405, { Allow: 'GET, HEAD' }).end();
    return;
  }
  if (path === '/media/Confluence_Studio_intro.mp4') {
    const file = new URL('./frontend' + path, import.meta.url);
    try {
      const { size } = await stat(file);
      const range = /^bytes=(\d*)-(\d*)$/.exec(request.headers.range || '');
      let start = 0, end = size - 1;
      const partial = request.method === 'GET' && range && (range[1] || range[2]);
      if (partial) {
        start = range[1] ? Number(range[1]) : Math.max(0, size - Number(range[2]));
        if (range[1] && range[2]) end = Math.min(end, Number(range[2]));
        if (start > end || start >= size) {
          response.writeHead(416, { 'Content-Range': 'bytes */' + size }).end();
          return;
        }
        response.setHeader('Content-Range', `bytes ${start}-${end}/${size}`);
      }
      response.writeHead(partial ? 206 : 200, {
        'Content-Type': 'video/mp4', 'Accept-Ranges': 'bytes', 'Content-Length': end - start + 1,
      });
      if (request.method === 'HEAD') response.end();
      else await pipeline(createReadStream(file, { start, end }), response);
    } catch {
      if (!response.headersSent) response.writeHead(500).end();
    }
    return;
  }
  const asset = assets.get(request.url.split('?')[0]);
  if (!asset) {
    response.writeHead(404).end();
    return;
  }
  try {
    const body = await readFile(new URL('./frontend/' + asset[0], import.meta.url));
    response.writeHead(200, { 'Content-Type': asset[1] === 'application/pdf' ? asset[1] : asset[1] + '; charset=utf-8' });
    response.end(request.method === 'HEAD' ? undefined : body);
  } catch {
    response.writeHead(500).end();
  }
}).listen(port, host, () => console.log('Confluence Studio UI: http://' + host + ':' + port));
