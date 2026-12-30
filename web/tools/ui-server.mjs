import { createServer } from 'node:http';
import { existsSync, readFileSync, realpathSync, statSync } from 'node:fs';
import { extname, isAbsolute, relative, resolve } from 'node:path';
import { gzipSync } from 'node:zlib';

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.woff2': 'font/woff2',
  '.svg': 'image/svg+xml',
  '.sse': 'text/event-stream; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
};

const COMPRESSIBLE = new Set(['.html', '.js', '.css', '.json', '.svg', '.sse']);
const SUPPORT_PREFIX = '/support/ai-finops-dashboard';

export function startUiTestServer(distDir) {
  const realDist = realpathSync(resolve(distDir));
  let upstreamMode = '503'; // '503' | 'tampered'
  let ledgerMode = 'ok'; // 'ok' | '404'

  return new Promise((resolveServer, rejectServer) => {
    const server = createServer((req, res) => {
      try {
        const parsed = new URL(req.url ?? '/', 'http://127.0.0.1');
        let rel;
        try {
          rel = decodeURIComponent(parsed.pathname);
        } catch {
          res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' });
          res.end('Bad Request');
          return;
        }

        // ADR 001 (D1): /api/ strictly returns 404
        if (
          rel === '/api' ||
          rel.startsWith('/api/') ||
          rel === `${SUPPORT_PREFIX}/api` ||
          rel.startsWith(`${SUPPORT_PREFIX}/api/`) ||
          req.method !== 'GET'
        ) {
          res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
          res.end('Not found');
          return;
        }

        // Simulated #10 upstream routes for co-hosted fallback E2E verification
        if (rel.startsWith('/support/shadow-replay-harness/')) {
          if (upstreamMode === '503') {
            res.writeHead(503, { 'Content-Type': 'text/plain; charset=utf-8' });
            res.end('Service Unavailable');
            return;
          }
          res.writeHead(200, {
            'Content-Type': 'application/json; charset=utf-8',
            'Cache-Control': 'no-store',
          });
          res.end('{"schema":"tampered.manifest","corrupted":true}\n');
          return;
        }

        if (rel === SUPPORT_PREFIX) {
          rel = '/index.html';
        } else if (rel.startsWith(`${SUPPORT_PREFIX}/`)) {
          rel = `/${rel.slice(SUPPORT_PREFIX.length + 1)}`;
        }
        if (rel === '/') rel = '/index.html';
        if (ledgerMode === '404' && rel.endsWith('/srh-run2.view.v1.json')) {
          res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
          res.end('Simulated missing recorded ledger');
          return;
        }

        if (rel.includes('\0') || rel.includes('\\')) {
          res.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
          res.end('Forbidden');
          return;
        }

        const stripped = rel.replace(/^\/+/, '');
        const candidate = resolve(realDist, stripped);
        const relCandidate = relative(realDist, candidate);
        if (relCandidate.startsWith('..') || isAbsolute(relCandidate)) {
          res.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
          res.end('Forbidden');
          return;
        }
        if (!existsSync(candidate) || statSync(candidate).isDirectory()) {
          res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
          res.end('Not found');
          return;
        }
        const filePath = realpathSync(candidate);
        const relToDist = relative(realDist, filePath);
        if (relToDist.startsWith('..') || isAbsolute(relToDist)) {
          res.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
          res.end('Forbidden');
          return;
        }

        const ext = extname(filePath).toLowerCase();
        const mime = MIME_TYPES[ext] ?? 'application/octet-stream';
        const raw = readFileSync(filePath);
        const acceptEnc = String(req.headers['accept-encoding'] ?? '');
        if (COMPRESSIBLE.has(ext) && acceptEnc.includes('gzip')) {
          const gz = gzipSync(raw);
          res.writeHead(200, {
            'Content-Type': mime,
            'Content-Encoding': 'gzip',
            'Content-Length': gz.byteLength,
            'Cache-Control': 'no-store',
          });
          res.end(gz);
          return;
        }
        res.writeHead(200, {
          'Content-Type': mime,
          'Content-Length': raw.byteLength,
          'Cache-Control': 'no-store',
        });
        res.end(raw);
      } catch (err) {
        res.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end(String(err));
      }
    });

    server.on('error', rejectServer);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      if (!addr || typeof addr === 'string') {
        rejectServer(new Error('Unexpected server address'));
        return;
      }
      resolveServer({
        server,
        baseUrl: `http://127.0.0.1:${addr.port}`,
        setUpstreamMode(next) {
          upstreamMode = next;
        },
        setLedgerMode(next) {
          ledgerMode = next;
        },
      });
    });
  });
}
