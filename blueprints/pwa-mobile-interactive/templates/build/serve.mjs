import { createServer } from 'node:http';
import { extname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { writeRelease } from './build.mjs';

const contentTypes = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.png': 'image/png',
  '.webmanifest': 'application/manifest+json',
  '.svg': 'image/svg+xml',
  '.json': 'application/json',
};

/** Serve only release assets on loopback. A mount simulates static subdirectory hosting. */
export function staticServer(files, mount = '/') {
  if (!/^\/(?:[a-z0-9][a-z0-9_-]*\/)*$/.test(mount)) throw new Error('Use a mount like / or /preview/workspace/.');
  return createServer((request, response) => {
    const { pathname } = new URL(request.url, 'http://localhost');
    const path = pathname === mount ? 'index.html' : pathname.startsWith(mount) && pathname.slice(mount.length);
    const file = files.get(path);
    if (!['GET', 'HEAD'].includes(request.method) || !file) {
      response.writeHead(404).end('File not found');
      return;
    }
    response.writeHead(200, {
      'Content-Type': contentTypes[extname(path)] ?? 'application/octet-stream',
      'Cache-Control': 'no-cache',
      'Content-Length': file.length,
    });
    response.end(request.method === 'HEAD' ? undefined : file);
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const port = Number(process.argv[2] ?? 8080);
  const mount = process.argv[3] ?? '/';
  if (!Number.isInteger(port) || port < 0 || port > 65535) throw new Error('Choose a port from 0 to 65535.');
  const server = staticServer(writeRelease(undefined, mount).files, mount);
  server.on('error', error => { console.error(`Local server: ${error.message}`); process.exitCode = 1; });
  server.listen(port, '127.0.0.1', () => {
    console.log(`Open http://127.0.0.1:${server.address().port}${mount} in your browser. Press Ctrl+C to stop.`);
  });
}
