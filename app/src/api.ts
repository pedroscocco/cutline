import { diagnosticId, diagnosticRoute, recordDiagnostic, setDiagnosticServer } from './diagnostics';
import { trail } from './report/trail';

// Typed client for the Cutline engine API (engine/cutline/api.py).

export type Preference = 'balanced' | 'least_cycling' | 'fastest' | 'fewest_changes';
export type Status =
  | 'allowed'
  | 'not_guaranteed'
  | 'uncertain'
  | 'unchecked'
  | 'likely_not_allowed'
  | 'not_allowed';

export interface Place {
  label: string;
  lat: number;
  lon: number;
  type?: string;
  sub?: string;
  place_id?: string;
}

export interface Source {
  title: string;
  url: string;
  checked?: string;
}

export interface CycleLeg {
  type: 'cycle';
  from: string;
  to: string;
  minutes: number;
  km: number;
  colour: string;
  polyline: [number, number][];
  source?: { attribution?: string };
}

export interface StationLeg {
  type: 'station';
  kind: 'enter' | 'exit' | 'wait' | 'interchange';
  station: string;
  station_id: string;
  minutes: number;
  note: string;
  facilities?: { facts: Record<string, string>; source: string; retrieved_at: string } | null;
}

export interface TrainLeg {
  type: 'train';
  mode: string;
  line_id: string;
  line_name: string;
  colour: string;
  direction: string;
  from: string;
  to: string;
  depart: string;
  arrive: string;
  stops: number;
  estimated: boolean;
  disrupted: boolean;
  /** Live running when the train leaves within the hour: National Rail (Darwin) for rail
   *  lines, TfL arrivals for the Tube and DLR. late_min is null when delayed with no estimate. */
  live?: { expected: string | null; late_min: number | null; platform?: string | null; destination?: string | null;
           source?: string; reason?: string | null } | null;
  polyline: [number, number][];
  bike_rule?: {
    decision: string;
    summary: string;
    best_guess: string | null;
    best_guess_reason: string | null;
    sources: Source[];
  };
}

export type Leg = CycleLeg | StationLeg | TrainLeg;

export interface Option {
  id: string;
  kind: 'cycle_only' | 'hybrid';
  title: string;
  status: Status;
  confidence: 'routed' | 'scheduled' | 'estimated' | 'live';
  leave_by: string;
  arrive: string;
  duration_min: number;
  cycle_min: number;
  cycle_km: number;
  changes: number;
  wait_min: number;
  train_min: number;
  station_min: number;
  warnings: string[];
  reasons: string[];
  other_departures: string[];
  legs: Leg[];
}

export interface PlanProgress {
  job_id: string; done: boolean; total: number; completed: number; timed_out: number; error: string | null;
  pending: { from: string; to: string }[];
}

export interface PlanResponse {
  progress?: PlanProgress;
  options: Option[];
  blocked: Option[];
  earliest_legal: Option[];
  cycle_only: Option | null;
  meta: {
    day_type: string;
    live: boolean;
    elapsed_s: number;
    estimated_pairs: number;
    timetable_errors: string[];
    hidden_by_cycle_cap: number;
    rule_pack: string;
    notes: string[];
  };
}

export interface PlanRequest {
  from: Place;
  to: Place;
  depart_at: string | null; // local ISO without zone, or null = now
  preference: Preference;
  max_cycle_min: number | null;
  pace: number;
  bike: 'conventional' | 'ebike';
}

/** The server lives on the tailnet, so a name that won't resolve almost always means Tailscale is off. */
export function unreachableMessage(base: string, detail: string): string {
  if (/resolve host|UnknownHost|ENOTFOUND|hostname/i.test(detail) && /\.ts\.net/.test(base)) {
    return "Can't reach Cutline. Turn on Tailscale on this phone, then try again.";
  }
  return `Can't reach the Cutline server. Check Tailscale is on and the Mac mini is awake, then try again.`;
}

async function call<T>(base: string, path: string, init?: RequestInit, timeoutMs = 45000): Promise<T> {
  setDiagnosticServer(base);
  const requestId = diagnosticId();
  const started = performance.now();
  let status = 0;
  let outcome: 'ok' | 'http_error' | 'network_error' | 'timeout' | 'error' = 'ok';
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const headers = new Headers(init?.headers);
    headers.set('x-cutline-request-id', requestId);
    const res = await fetch(`${base.replace(/\/$/, '')}${path}`, { ...init, headers, signal: ctrl.signal });
    status = res.status;
    const text = await res.text();
    if (!res.ok) {
      let detail = text;
      try {
        detail = JSON.parse(text).detail ?? text;
      } catch {}
      throw new Error(`Server ${res.status}: ${String(detail).slice(0, 200)}`);
    }
    return JSON.parse(text) as T;
  } catch (e: any) {
    // Expo's fetch reports our own timeout as a plain error, so check the signal too.
    const timedOut = ctrl.signal.aborted || e?.name === 'AbortError';
    // No response at all. Expo Go's fetch throws a TypeError; the standalone app's throws
    // a plain "fetch failed: java.net.…" error.
    const unreachable = !timedOut && status === 0;
    outcome = timedOut ? 'timeout' : status >= 400 ? 'http_error' : unreachable ? 'network_error' : 'error';
    if (timedOut) throw new Error('The Cutline server took too long to answer.');
    if (unreachable) throw new Error(unreachableMessage(base, String(e?.message ?? '')));
    throw e;
  } finally {
    clearTimeout(timer);
    trail('request', `${diagnosticRoute(path)} ${status || outcome} ${Math.round(performance.now() - started)}ms`, requestId);
    recordDiagnostic({ kind: 'request', request_id: requestId, route: diagnosticRoute(path),
      duration_ms: Math.min(performance.now() - started, 3600000), status, outcome }, base);
  }
}

export interface BikeWindows {
  mode: string; date: string; day_type: string; at: string;
  no_bikes: { from: string; to: string }[];
  conditional: boolean;
  status: 'allowed' | 'not_allowed';
  allowed_until: string | null;
  allowed_again_at: string | null;
  source: { title: string | null; url: string | null; checked: string | null };
}

export interface LineStatus { severity: number; status: string; reason?: string | null }

export interface WhatsNewEntry {
  id: string; date: string; title: string; points: string[]; image_url: string | null;
  /** In-app reports this change resolves: the rider's words and where they stand. */
  reports: { id: string; filed: string; note: string; status: string; resolution?: string | null }[];
}

export const api = {
  op: <T,>(base: string, name: string, args: object, timeoutMs = 15000) =>
    call<T>(base, `/v1/ops/${name}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(args),
    }, timeoutMs),
  bikeWindows: (base: string, date?: string, at?: string) =>
    api.op<BikeWindows>(base, 'bike_windows', { mode: 'overground', ...(date ? { date } : {}), ...(at ? { at } : {}) }),
  lineStatus: (base: string, lines: string[]) =>
    api.op<{ lines: Record<string, LineStatus> }>(base, 'line_status', { lines }),
  health: (base: string) => call<{ ok: boolean; rule_pack: string }>(base, '/v1/health', undefined, 8000),
  places: (base: string, q: string, session?: string) =>
    call<{ results: Place[]; provider: string | null; attribution?: string }>(base,
      `/v1/places?q=${encodeURIComponent(q)}${session ? `&session=${encodeURIComponent(session)}` : ''}`, undefined, 10000),
  resolvePlace: (base: string, placeId: string, session?: string) =>
    call<Place>(base, `/v1/places/resolve?place_id=${encodeURIComponent(placeId)}${session ? `&session=${encodeURIComponent(session)}` : ''}`, undefined, 10000),
  planStart: (base: string, req: PlanRequest) =>
    call<PlanResponse>(base, '/v1/plan/start', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(req),
    }, 15000),
  planJob: (base: string, id: string) => call<PlanResponse>(base, `/v1/plan/job/${id}`, undefined, 10000),
  whatsNew: (base: string) => api.op<{ latest: string | null; entries: WhatsNewEntry[] }>(base, 'whats_new', { limit: 20 }),
  submitReport: (base: string, report: object) => api.op<{ id: string }>(base, 'submit_report', report, 30000),
  plan: (base: string, req: PlanRequest) =>
    call<PlanResponse>(base, '/v1/plan', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(req),
    }),
};
