#!/usr/bin/env node
// Sits in front of Metro so production bundles reach Expo Go.
//
// Metro's manifest always names the bundle `key: "bundle"`. In production mode Expo
// Go treats a known key as already downloaded, so a phone would never get a new
// build. This gives each build its own key, and serves /cutline-build so the app can
// see that it is out of date and reload itself. Everything else passes through
// untouched. Remove it once the app ships as a standalone APK.
const crypto = require('crypto');
const fs = require('fs');
const http = require('http');
const path = require('path');

const PUBLIC_PORT = Number(process.env.PUBLIC_PORT ?? 8081);
const METRO_PORT = Number(process.env.METRO_PORT ?? 8082);
const root = path.join(__dirname, '..');

function files(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = path.join(dir, e.name);
    return e.isDirectory() ? files(p) : [p];
  });
}

const hash = crypto.createHash('sha1');
for (const f of [path.join(root, 'App.tsx'), path.join(root, 'package-lock.json'), ...files(path.join(root, 'src'))].sort()) hash.update(fs.readFileSync(f));
// The build stamp too: a restart can change only the environment (build id, API URL).
const build = { build: process.env.EXPO_PUBLIC_BUILD_ID ?? 'unknown', built_at: process.env.EXPO_PUBLIC_BUILT_AT ?? null };
hash.update(JSON.stringify(build));
const key = `bundle-${hash.digest('hex').slice(0, 12)}`;

http.createServer((req, res) => {
  if (req.url.split('?')[0] === '/cutline-build') {
    res.writeHead(200, { 'content-type': 'application/json', 'cache-control': 'no-store' });
    res.end(JSON.stringify({ ...build, key }));
    return;
  }
  const wantsManifest = req.url.split('?')[0] === '/' && req.headers['expo-platform'];
  const upstream = http.request({ port: METRO_PORT, path: req.url, method: req.method,
    headers: { ...req.headers, host: req.headers.host, ...(wantsManifest ? { 'accept-encoding': 'identity' } : {}) } }, (r) => {
    if (!wantsManifest) {
      res.writeHead(r.statusCode, r.headers);
      r.pipe(res);
      return;
    }
    const chunks = [];
    r.on('data', (c) => chunks.push(c));
    r.on('end', () => {
      const body = Buffer.concat(chunks).toString('utf8')
        .replaceAll('"key":"bundle"', `"key":"${key}"`)
        .replaceAll(`:${METRO_PORT}`, `:${PUBLIC_PORT}`);
      const headers = { ...r.headers, 'content-length': Buffer.byteLength(body) };
      delete headers['transfer-encoding'];
      res.writeHead(r.statusCode, headers);
      res.end(body);
    });
  });
  upstream.on('error', () => { res.writeHead(502); res.end('Metro is starting'); });
  req.pipe(upstream);
}).listen(PUBLIC_PORT, () => console.log(`phone proxy :${PUBLIC_PORT} -> Metro :${METRO_PORT}, ${key}`));
