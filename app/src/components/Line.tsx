import { memo, useState } from 'react';
import { Dimensions, type LayoutChangeEvent, Text, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, Defs, Line as SvgLine, Path, Pattern, Rect } from 'react-native-svg';

import type { Axis, Seg, TrainForm } from '../lines';
import { legible, type, useT } from '../theme';

// Lines of a kind share a width, so remember it: a new row draws on its first frame
// instead of popping in after a layout pass.
const screen = Dimensions.get('window').width;
const seen: Record<string, number> = { journey: screen - 64, band: screen - 64, window: screen - 40 };

function useWidth(kind: string) {
  const [w, setW] = useState(seen[kind] ?? 0);
  return [w, (e: LayoutChangeEvent) => { seen[kind] = e.nativeEvent.layout.width; setW(seen[kind]); }] as const;
}

function Dots({ x0, x1, y, r, gap, fill }: { x0: number; x1: number; y: number; r: number; gap: number; fill: string }) {
  const n = Math.max(1, Math.floor((x1 - x0) / gap) + 1);
  return <>{Array.from({ length: n }, (_, i) => <Circle key={i} cx={x0 + r + i * gap} cy={y} r={r} fill={fill} />)}</>;
}

// The app's signature: a journey drawn to scale on a shared clock.
export const JourneyLine = memo(function JourneyLine({ segs, axis, height = 16, onPlate = false, now }: {
  segs: Seg[]; axis: Axis; height?: number; onPlate?: boolean; now?: number;
}) {
  const t = useT();
  const [w, onLayout] = useWidth('journey');
  const x = (m: number) => ((m - axis.a) / (axis.b - axis.a)) * w;
  const ride = onPlate ? t.ridePlate : t.ride;
  const lc = onPlate ? t.linePlate : t.line;
  const ink = onPlate ? t.onPlate : t.ink;
  const y = height / 2;
  const r = height >= 16 ? 3 : 2.4;
  return (
    <View onLayout={onLayout} style={{ height }} accessibilityElementsHidden importantForAccessibility="no">
      {w > 0 && (
        <Svg width={w} height={height}>
          <Defs>
            <Pattern id="hatch" width={8} height={8} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <Rect width={4} height={8} fill={lc} />
            </Pattern>
          </Defs>
          {segs.map((s, i) => {
            const x0 = x(s.from);
            const x1 = Math.max(x(s.to), x0 + 2);
            if (s.kind === 'ride') return <Dots key={i} x0={x0} x1={x1} y={y} r={r} gap={height >= 16 ? 10 : 9} fill={ride} />;
            if (s.kind === 'wait') return <Rect key={i} x={x0} y={y - 1} width={x1 - x0} height={2} fill={ink} opacity={0.45} />;
            return <TrainBar key={i} x0={x0} x1={x1} h={height} form={s.form} colour={s.colour ? legible(s.colour, onPlate ? t.plate : t.ground) : lc} ink={ink} />;
          })}
          {now !== undefined && <Circle cx={x(now)} cy={y} r={5} fill={ink} />}
        </Svg>
      )}
    </View>
  );
});

function TrainBar({ x0, x1, h, form, colour, ink }: { x0: number; x1: number; h: number; form: TrainForm; colour: string; ink: string }) {
  const top = 1;
  const bh = h - 2;
  const w = x1 - x0;
  if (form === 'solid') return <Rect x={x0} y={top} width={w} height={bh} rx={2} fill={colour} />;
  if (form === 'outline') return <Rect x={x0 + 1.5} y={top + 1.5} width={w - 3} height={bh - 3} rx={2} fill="none" stroke={colour} strokeWidth={3} />;
  if (form === 'hatched') return <Rect x={x0} y={top} width={w} height={bh} rx={2} fill="url(#hatch)" />;
  const mid = (x0 + x1) / 2;
  return (
    <>
      <Rect x={x0} y={top} width={Math.max(mid - x0 - 6, 1)} height={bh} rx={2} fill={colour} />
      <Rect x={mid + 6} y={top} width={Math.max(x1 - mid - 6, 1)} height={bh} rx={2} fill={colour} />
      <SvgLine x1={mid - 2} y1={h} x2={mid + 1} y2={0} stroke={ink} strokeWidth={2.5} />
      <SvgLine x1={mid + 2} y1={h} x2={mid + 5} y2={0} stroke={ink} strokeWidth={2.5} />
    </>
  );
}

export type Labelled = Seg & { label?: string };

const BAND_PAD = 5;
const CHAR_W = 6.3; // roughly one 11px character, to keep labels from colliding

/**
 * A journey line on a quiet band, each part named underneath ("7 min", "Mildmay").
 * The band separates the line from the rows around it so it reads as one journey.
 */
export const JourneyBand = memo(function JourneyBand({ segs, axis, onPlate = false, labels = true }: {
  segs: Labelled[]; axis: Axis; onPlate?: boolean; labels?: boolean;
}) {
  const t = useT();
  const { fontScale } = useWindowDimensions();
  const [w, onLayout] = useWidth('band');
  const x = (m: number) => ((m - axis.a) / (axis.b - axis.a)) * w;
  const ink = onPlate ? t.onPlate2 : t.ink2;
  const placed: { at: number; text: string }[] = [];
  let end = -99;
  if (labels) {
    for (const s of segs) {
      if (!s.label) continue;
      const at = Math.max(x(s.from), end + 8);
      const wide = s.label.length * CHAR_W * fontScale;
      if (at + wide > w) continue; // a label that can't fit without colliding is left out
      placed.push({ at, text: s.label });
      end = at + wide;
    }
  }
  return (
    <View onLayout={onLayout} accessibilityElementsHidden importantForAccessibility="no">
      <View style={{ borderRadius: 11, paddingVertical: BAND_PAD, backgroundColor: onPlate ? 'rgba(255,255,255,0.09)' : t.band }}>
        <JourneyLine segs={segs} axis={axis} height={12} onPlate={onPlate} />
      </View>
      {placed.length > 0 && (
        <View style={{ height: 16, marginTop: 3 }}>
          {placed.map((p) => <Text key={`${p.at}`} style={[type.label, { position: 'absolute', left: p.at, fontSize: 11, lineHeight: 15, color: ink }]} numberOfLines={1}>{p.text}</Text>)}
        </View>
      )}
    </View>
  );
});

// A day's bike windows: a rail with the banned periods cut out.
export const DAY_A = 300;
export const DAY_B = 1440;

function hm(s: string) { const [h, m] = s.split(':').map(Number); return h * 60 + m; }

export const WindowLine = memo(function WindowLine({ bans, now, colour, ticks = true, height = 16 }: {
  bans: { from: string; to: string }[]; now?: number; colour: string; ticks?: boolean; height?: number;
}) {
  const [w, onLayout] = useWidth(ticks ? 'window' : 'window-mini');
  const x = (m: number) => ((m - DAY_A) / (DAY_B - DAY_A)) * w;
  // The Now marker is taller than the line; give it room so it isn't clipped.
  const pad = now !== undefined ? 11 : 0;
  const y = height / 2 + pad;
  const thick = ticks ? 6 : 4;
  const rails: [number, number][] = [];
  let cur = DAY_A;
  for (const b of bans) { rails.push([cur, hm(b.from)]); cur = hm(b.to); }
  rails.push([cur, DAY_B]);
  return (
    <View onLayout={onLayout} style={{ height }}>
      {w > 0 && (
        <Svg width={w} height={height + pad * 2} style={{ marginTop: -pad }}>
          {rails.map(([a, b], i) => <Rect key={i} x={x(a)} y={y - thick / 2} width={Math.max(x(b) - x(a), 0)} height={thick} fill={colour} />)}
          {ticks && bans.flatMap((b, i) => [hm(b.from), hm(b.to)].map((m, j) => (
            <Path key={`${i}${j}`} d={`M${x(m) - 2} ${height + pad}L${x(m) + 2} ${pad}`} stroke={colour} strokeWidth={3} />
          )))}
          {now !== undefined && <Circle cx={x(now)} cy={y} r={7} fill="#FFFFFF" stroke="#101216" strokeWidth={4} />}
        </Svg>
      )}
    </View>
  );
});

export function Mark({ width = 92, dots = '#FF5414', solid = '#101216' }: { width?: number; dots?: string; solid?: string }) {
  return (
    <Svg width={width} height={(width * 32) / 112} viewBox="0 0 112 32" accessibilityLabel="Cutline">
      <Circle cx={6} cy={16} r={6} fill={dots} /><Circle cx={24} cy={16} r={6} fill={dots} /><Circle cx={42} cy={16} r={6} fill={dots} />
      <Path d="M58 8h22l-8 16H58z" fill={solid} /><Path d="M88 8h24v16H80z" fill={solid} />
    </Svg>
  );
}

export function FormSwatch({ form, colour, ink }: { form: TrainForm | 'ride'; colour: string; ink: string }) {
  return (
    <View style={{ width: 30, marginTop: 3 }}>
      {form === 'ride'
        ? <Svg width={30} height={14}><Dots x0={0} x1={30} y={7} r={3} gap={10} fill={colour} /></Svg>
        : <Svg width={30} height={14}><Defs><Pattern id="sw" width={8} height={8} patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><Rect width={4} height={8} fill={colour} /></Pattern></Defs>
            {form === 'hatched' ? <Rect width={30} height={14} rx={2} fill="url(#sw)" /> : <TrainBar x0={0} x1={30} h={14} form={form} colour={colour} ink={ink} />}</Svg>}
    </View>
  );
}
