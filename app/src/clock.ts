// Pure clock logic, free of app imports so scripts/test-lines.mjs can run it directly.

export interface Axis { a: number; b: number; ticks: number[] }

export function axisSpan(a: number, b: number): Axis {
  const span = b - a;
  const step = span <= 75 ? 15 : span <= 180 ? 30 : span <= 360 ? 60 : 120;
  const ticks: number[] = [];
  for (let t = Math.ceil(a / step) * step; t <= b; t += step) ticks.push(t);
  return { a, b, ticks: ticks.length > 5 ? ticks.filter((_, i) => i % 2 === 0) : ticks };
}

/**
 * The next axis to show. It only ever widens, so trains arriving late don't rescale
 * every line on screen. `room` leaves space for them when a search starts.
 */
export function holdAxis(held: Axis | null, next: Axis, room: number): Axis {
  if (!held) return axisSpan(next.a, next.b + room);
  if (held.a <= next.a && held.b >= next.b) return held;
  return axisSpan(Math.min(held.a, next.a), Math.max(held.b, next.b));
}

const clockMin = (s: string) => { const [h, m] = s.split(':').map(Number); return h * 60 + m; };

/** Whether bikes are allowed at `minute`, from a day's no-bikes windows. */
export function bikesAt(bans: { from: string; to: string }[], minute: number) {
  const inside = bans.find((b) => minute >= clockMin(b.from) && minute < clockMin(b.to)) ?? null;
  const next = inside ? null : bans.find((b) => minute < clockMin(b.from)) ?? null;
  return { inside, next };
}
