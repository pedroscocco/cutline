// Small, bounded, best-effort queue. No queries, request bodies, locations or error messages.
import AsyncStorage from '@react-native-async-storage/async-storage';

export type DiagnosticEvent = {
  id: string; occurred_at: string; build: string; kind: 'request' | 'render_error' | 'js_stall'; source: 'app';
  session: string; environment: 'development' | 'release';
  request_id?: string; route?: string; duration_ms?: number; status?: number;
  components?: string[];
  outcome: 'ok' | 'http_error' | 'network_error' | 'timeout' | 'error';
};
const KEY = 'cutline.diagnostics.v1';
const MAX = 100;
export const diagnosticId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
const session = diagnosticId();
export const diagnosticSession = session;
const build = (process.env.EXPO_PUBLIC_BUILD_ID ?? 'unknown').replace(/[^a-zA-Z0-9_.-]/g, '_').slice(0, 80) || 'unknown';
export const buildId = build;
export const builtAt = process.env.EXPO_PUBLIC_BUILT_AT ? new Date(process.env.EXPO_PUBLIC_BUILT_AT) : null;
const environment = __DEV__ ? 'development' : 'release';
type Pending = { base: string; event: DiagnosticEvent };
let queue: Pending[] = [];
let base = '';
let busy = false;
let persistence = Promise.resolve();
const ready = AsyncStorage.getItem(KEY).then((raw) => {
  if (raw) queue = (JSON.parse(raw) as Pending[]).slice(-MAX);
}).catch(() => {});

function persist() {
  const snapshot = JSON.stringify(queue);
  persistence = persistence.then(() => AsyncStorage.setItem(KEY, snapshot)).catch(() => {});
}

export function diagnosticRoute(path: string): string {
  const route = path.split('?')[0];
  if (route.startsWith('/v1/plan/job/')) return '/v1/plan/job/{job_id}';
  if (route.startsWith('/v1/ops/')) return '/v1/ops/{name}';
  return ['/v1/health', '/v1/places', '/v1/places/resolve', '/v1/plan', '/v1/plan/start'].includes(route) ? route : '/unknown';
}

export function recordDiagnostic(fields: Omit<DiagnosticEvent, 'id' | 'occurred_at' | 'build' | 'session' | 'environment' | 'source'>, server = base) {
  const destination = server.replace(/\/$/, '');
  const occurred_at = new Date().toISOString();
  if (!destination) return;
  void ready.then(() => {
    queue.push({ base: destination, event: { ...fields, id: diagnosticId(), session, environment, occurred_at, build, source: 'app' } });
    queue = queue.slice(-MAX);
    persist();
    if (fields.outcome !== 'ok') void flushDiagnostics();
  });
}

export function setDiagnosticServer(server: string) { base = server.replace(/\/$/, ''); }

export async function flushDiagnostics() {
  await ready;
  if (busy || !queue.length) return;
  busy = true;
  const destination = queue[0].base;
  const batch = queue.filter((p) => p.base === destination).slice(0, 25);
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 5000);
  try {
    // Deliberately bypass the instrumented API client to avoid reporting ourselves.
    const response = await fetch(`${destination}/v1/ops/record_diagnostics`, {
      method: 'POST', headers: { 'content-type': 'application/json' }, signal: ctrl.signal,
      body: JSON.stringify({ events: batch.map((p) => p.event) }),
    });
    if (response.ok) {
      const sent = new Set(batch.map((p) => p.event.id));
      queue = queue.filter((p) => !sent.has(p.event.id));
      persist();
    }
  } catch { /* Retry on next timer. Diagnostics never break the app. */ }
  finally { clearTimeout(timer); busy = false; }
}
