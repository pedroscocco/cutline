// Turns plan options into segments on a shared clock.
import type { Option, Status, TrainLeg } from './api';
import { axisSpan, type Axis } from './clock';
import { mins } from './theme';

export type TrainForm = 'solid' | 'outline' | 'hatched' | 'cut';
export type Seg =
  | { kind: 'ride'; from: number; to: number }
  | { kind: 'train'; from: number; to: number; form: TrainForm; colour?: string }
  | { kind: 'wait'; from: number; to: number };

export function formOf(status: Status): TrainForm {
  if (status === 'allowed') return 'solid';
  if (status === 'not_guaranteed') return 'outline';
  if (status === 'not_allowed' || status === 'likely_not_allowed') return 'cut';
  return 'hatched';
}

export function segmentsOf(o: Option): Seg[] {
  const start = mins(o.leave_by);
  const unwrap = (m: number) => (m < start - 120 ? m + 1440 : m);
  const end = unwrap(mins(o.arrive));
  const trains = o.legs.filter((l): l is TrainLeg => l.type === 'train');
  if (!trains.length) return [{ kind: 'ride', from: start, to: end }];
  const cycles = o.legs.filter((l) => l.type === 'cycle') as { minutes: number }[];
  const form = formOf(o.status);
  const segs: Seg[] = [{ kind: 'ride', from: start, to: start + (cycles[0]?.minutes ?? 0) }];
  for (const t of trains) segs.push({ kind: 'train', from: unwrap(mins(t.depart)), to: unwrap(mins(t.arrive)), form, colour: t.colour });
  const last = cycles.length > 1 ? cycles[cycles.length - 1].minutes : 0;
  if (last >= 0.5) segs.push({ kind: 'ride', from: end - last, to: end });
  return segs;
}

export { bikesAt, holdAxis } from './clock';
export type { Axis } from './clock';

export function axisFor(opts: Option[], nowM?: number): Axis {
  const ms = opts.flatMap(segmentsOf).flatMap((s) => [s.from, s.to]);
  if (nowM !== undefined) ms.push(nowM);
  if (!ms.length) return { a: 0, b: 60, ticks: [] };
  const a = Math.floor(Math.min(...ms) / 15) * 15;
  return axisSpan(a, Math.max(a + 60, Math.ceil(Math.max(...ms) / 15) * 15));
}
