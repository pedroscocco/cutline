// No device or test framework required. Run: node scripts/test-diagnostics.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const vm = require('node:vm');
const tick = () => new Promise((r) => setImmediate(r));

async function main() {
  let stored = null;
  let offline = true;
  const batches = [];
  const storage = { getItem: async () => stored, setItem: async (_, value) => { stored = value; } };
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/diagnostics.ts', 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
  }).outputText, {
    module, exports: module.exports, require: () => storage, __DEV__: true, process,
    setTimeout, clearTimeout, AbortController,
    fetch: async (_, init) => { if (offline) throw new Error('offline'); batches.push(JSON.parse(init.body).events); return { ok: true }; },
  });
  const d = module.exports;
  assert.equal(d.diagnosticRoute('/v1/places?q=private-address'), '/v1/places');
  assert.equal(d.diagnosticRoute('/v1/plan/job/private-id'), '/v1/plan/job/{job_id}');
  d.setDiagnosticServer('http://localhost:8787');
  for (let i = 0; i < 110; i++) d.recordDiagnostic({ kind: 'request', outcome: 'ok', duration_ms: i });
  await tick(); await tick();
  assert.equal(JSON.parse(stored).length, 100);
  await d.flushDiagnostics();
  assert.equal(JSON.parse(stored).length, 100); // Outage preserves pending events.
  offline = false;
  await d.flushDiagnostics(); await tick();
  assert.equal(batches[0].length, 25);
  assert.equal(JSON.parse(stored).length, 75);
  assert.equal(batches[0][0].environment, 'development');
  assert.ok(batches[0][0].occurred_at);
  const captured = [];
  const trailed = [];
  const apiModule = { exports: {} };
  let reply = async () => ({ status: 200, ok: true, text: async () => '{"results":[]}' });
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/api.ts', 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
  }).outputText, {
    module: apiModule, exports: apiModule.exports,
    require: () => ({ ...d, recordDiagnostic: (e) => captured.push(e), trail: (...step) => trailed.push(step) }),
    setTimeout, clearTimeout, AbortController, Headers, performance, TypeError,
    fetch: async (_, init) => { assert.ok(init.headers.get('x-cutline-request-id')); return reply(); },
  });
  await apiModule.exports.api.places('http://localhost:8787', 'private-address');
  assert.equal(captured.at(-1).outcome, 'ok');
  assert.equal(captured.at(-1).route, '/v1/places');
  assert.ok(!JSON.stringify(captured).includes('private-address'));
  assert.ok(trailed.length > 0 && !JSON.stringify(trailed).includes('private-address')); // Reports never carry queries.
  reply = async () => ({ status: 502, ok: false, text: async () => '{"detail":"provider failed"}' });
  await assert.rejects(apiModule.exports.api.health('http://localhost:8787'));
  assert.equal(captured.at(-1).outcome, 'http_error');
  reply = async () => { throw new TypeError('offline'); };
  await assert.rejects(apiModule.exports.api.health('http://localhost:8787'));
  assert.equal(captured.at(-1).outcome, 'network_error');
  reply = async () => { throw Object.assign(new Error('aborted'), { name: 'AbortError' }); };
  await assert.rejects(apiModule.exports.api.health('http://localhost:8787'));
  assert.equal(captured.at(-1).outcome, 'timeout');
  console.log('Diagnostics: redaction, queue cap, retries, batching, request IDs and API error classification passed.');
}
main().catch((error) => { console.error(error); process.exitCode = 1; });
