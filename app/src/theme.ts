// Design tokens from DESIGN.md. Orange means "you, riding"; ink is the answer; indigo is
// anything you can act on;
// real line colours are data only.
import { createContext, useContext } from 'react';
import type { TextStyle } from 'react-native';

export interface Palette {
  ground: string; surface: string; ink: string; ink2: string; rule: string;
  plate: string; onPlate: string; onPlate2: string;
  line: string; linePlate: string; ride: string; ridePlate: string;
  orange: string; onOrange: string; mapGround: string; scrim: string; band: string; card: string;
  act: string; onAct: string; actPlate: string;
}

export const light: Palette = {
  ground: '#ECEFF2', surface: '#FFFFFF', ink: '#101216', ink2: '#3A3F47', rule: '#C3C9D0',
  plate: '#101216', onPlate: '#FFFFFF', onPlate2: '#D6DADF',
  line: '#2E6BB4', linePlate: '#5F9FEC', ride: '#E04400', ridePlate: '#FF6A2E',
  orange: '#FF5414', onOrange: '#101216', mapGround: '#DDE2E7', scrim: 'rgba(16,18,22,0.6)', band: 'rgba(16,18,22,0.06)', card: '#FFFFFF',
  act: '#3F1AC4', onAct: '#FFFFFF', actPlate: '#B7ABFF',
};

export const dark: Palette = {
  ground: '#0F1114', surface: '#1B1E23', ink: '#F3F5F7', ink2: '#BDC3CB', rule: '#383D45',
  plate: '#F3F5F7', onPlate: '#101216', onPlate2: '#3A3F47',
  line: '#6AA7F0', linePlate: '#2E6BB4', ride: '#FF6A2E', ridePlate: '#D43C00',
  orange: '#FF5414', onOrange: '#101216', mapGround: '#20242A', scrim: 'rgba(0,0,0,0.65)', band: 'rgba(255,255,255,0.07)', card: '#1B1E23',
  act: '#B7ABFF', onAct: '#101216', actPlate: '#3F1AC4',
};

export const ThemeContext = createContext<Palette>(light);
export const useT = () => useContext(ThemeContext);

const tnum: TextStyle = { fontVariant: ['tabular-nums'] };
export const type = {
  display: { fontFamily: 'ArchivoCondensed-ExtraBold', ...tnum } as TextStyle,
  title: { fontFamily: 'ArchivoCondensed-Bold', ...tnum } as TextStyle,
  body: { fontFamily: 'Roboto_400Regular', fontSize: 16, lineHeight: 21, ...tnum } as TextStyle,
  bodyS: { fontFamily: 'Roboto_400Regular', fontSize: 14, lineHeight: 19, ...tnum } as TextStyle,
  label: { fontFamily: 'Roboto_500Medium', fontSize: 14, lineHeight: 19, ...tnum } as TextStyle,
  labelL: { fontFamily: 'Roboto_500Medium', fontSize: 16, lineHeight: 21, ...tnum } as TextStyle,
  action: { fontFamily: 'Roboto_700Bold', fontSize: 16, lineHeight: 21, ...tnum } as TextStyle,
};

export const PREFERENCES = [
  ['least_cycling', 'Least riding'],
  ['fastest', 'Fastest'],
  ['fewest_changes', 'Fewest changes'],
  ['balanced', 'Balanced'],
] as const;

function lum(hex: string) {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}
const contrast = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

// Real line colours are data, so keep the hue but lift or darken until the line is visible.
export function legible(hex: string, bg: string, min = 3): string {
  if (!/^#[0-9a-f]{6}$/i.test(hex)) return hex;
  const to = lum(bg) < 0.4 ? 255 : 0;
  let out = hex;
  for (let k = 0.1; k <= 1 && contrast(out, bg) < min; k += 0.1) {
    out = '#' + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * (1 - k) + to * k).toString(16).padStart(2, '0')).join('');
  }
  return out;
}
export const textOn = (hex: string) => (contrast('#FFFFFF', hex) >= 4.5 ? '#FFFFFF' : '#101216');

export const ymd = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

export function hhmm(iso: string): string {
  const m = iso.match(/T(\d{2}:\d{2})/);
  return m ? m[1] : iso;
}

export function mins(iso: string): number {
  const [h, m] = hhmm(iso).split(':').map(Number);
  return h * 60 + m;
}

export function clock(m: number): string {
  const t = ((Math.round(m) % 1440) + 1440) % 1440;
  return `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`;
}

export function localIso(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}

export function dayLabel(d: Date): string {
  return d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }).replace(',', '');
}

const titleCase = (t: string) => t.toLowerCase().replace(/(^|[\s(/-])(\p{L})/gu, (_, a, b) => a + b.toUpperCase());

export function short(name: string) {
  // TfL labels streets as "Hackney (London), MARE STREET".
  const m = name.match(/^(.+?)(?: \(London\))?, (.+)$/);
  if (m && !/^(London )?Borough of/.test(m[1])) {
    const place = m[2] === m[2].toUpperCase() ? titleCase(m[2]) : m[2];
    return `${place}, ${m[1]}`;
  }
  return name.replace(/^London Borough of [^,]+, /, '').replace(/^Borough of [^,]+, /, '')
    .replace(/ (Rail|Underground|DLR) Station$/, '').replace(/^London /, '');
}
