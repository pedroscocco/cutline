import { type ComponentRef, memo, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import Animated, { Easing, FadeIn, FadeOut, interpolate, LinearTransition, useAnimatedStyle, useReducedMotion, useSharedValue, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { scheduleOnRN } from 'react-native-worklets';

import type { Option, PlanResponse, Preference, TrainLeg } from '../api';
import { FormSwatch, JourneyBand, type Labelled } from '../components/Line';
import { AppBar, AxisLabels, Button, Icon, IconButton, Notice, PreferenceBar } from '../components/ui';
import { axisFor, formOf, holdAxis, type Axis, segmentsOf } from '../lines';
import { useNow } from '../now';
import { trail } from '../report/trail';
import { hhmm, legible, mins, short, type, useT } from '../theme';

type Rect = { x: number; y: number; width: number; height: number };

const trainsOf = (o: Option) => o.legs.filter((l): l is TrainLeg => l.type === 'train');
const firstTrain = (o: Option) => trainsOf(o)[0];

const SORTED: Record<Preference, string> = {
  least_cycling: 'Least riding first.',
  fastest: 'Fastest first.',
  fewest_changes: 'Fewest changes first.',
  balanced: 'Balancing riding and time.',
};

export function statusWords(o: Option): string {
  return { allowed: 'Bikes allowed', not_guaranteed: 'Space not guaranteed', uncertain: 'Unconfirmed: train time estimated, probably allowed',
    unchecked: 'Bike rules not checked for this operator', likely_not_allowed: 'Probably not allowed', not_allowed: 'Not allowed' }[o.status];
}

function reasonOf(o: Option) {
  // Engine reasons read "<line> <HH:MM>: <rule text>".
  const m = (o.reasons[0] ?? '').match(/^(.+?) (\d\d:\d\d): (.*)$/s);
  if (!m) return { line: firstTrain(o)?.line_name ?? '', time: firstTrain(o) ? hhmm(firstTrain(o)!.depart) : '', why: o.reasons[0] ?? '' };
  const window = m[3].match(/\d\d:\d\d-\d\d:\d\d/);
  const why = window ? `no bikes ${window[0].replace('-', '–')}` : m[3].replace(/^probably not allowed - /, 'probably not allowed: ').split('. ')[0].replace(/\.$/, '');
  return { line: m[1], time: m[2], why };
}

function checkedDate(iso?: string | null) {
  if (!iso) return '';
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
}

function ruleCredit(o: Option) {
  const src = o.legs.flatMap((l) => (l.type === 'train' ? l.bike_rule?.sources ?? [] : []))[0];
  if (!src) return '';
  const who = /Transport for London/.test(src.title) ? 'TfL' : src.title.split(':')[0];
  return `. ${who} rules, ${checkedDate(src.checked)}`;
}

/** When to set off: relative for a trip now, a clock time for one planned ahead. */
function leaveOf(o: Option, now: Date | null): [string, string] {
  if (!now) return ['Leave', hhmm(o.leave_by)];
  let wait = mins(o.leave_by) - (now.getHours() * 60 + now.getMinutes());
  if (wait < -720) wait += 1440;
  if (wait <= 1) return ['Leave', 'now'];
  if (wait < 90) return ['Leave in', `${wait} min`];
  return ['Leave', hhmm(o.leave_by)];
}

/** What the journey involves, in one line. */
function whatOf(o: Option): string {
  const trains = trainsOf(o);
  if (!trains.length) return `Ride all the way, ${o.cycle_km} km`;
  const [a, ...rest] = trains;
  const changes = rest.map((tr) => `, change at ${short(tr.from)} to ${tr.line_name}`).join('');
  return `Ride to ${short(a.from)}, ${a.line_name}${changes} to ${short(trains[trains.length - 1].to)}`;
}

/** The bike rule for the row, with the form it is drawn in. */
function ruleOf(o: Option, wayForward: boolean): string | null {
  const tr = firstTrain(o);
  if (!tr) return null;
  if (wayForward) return `First ${tr.line_name} that takes bikes. Earlier ones don't.`;
  if (o.status === 'allowed') return 'Bikes allowed';
  if (o.status === 'not_guaranteed') {
    const leg = trainsOf(o).find((l) => l.bike_rule?.decision === 'allowed_but_not_guaranteed') ?? tr;
    return `Space not guaranteed on ${leg.line_name}`;
  }
  if (o.status === 'uncertain') return 'Probably allowed: train time estimated';
  return statusWords(o);
}

/** The line's parts, named: "7 min", "Mildmay 40 min", "3". A wait leads in when there is one. */
function labelled(o: Option, nowM: number | undefined): Labelled[] {
  const segs = segmentsOf(o);
  const trains = trainsOf(o);
  let rides = 0;
  let train = 0;
  const named: Labelled[] = segs.map((s) => {
    const span = Math.round(s.to - s.from);
    if (s.kind === 'ride') {
      rides += 1;
      if (o.kind === 'cycle_only') return { ...s, label: `${o.cycle_min} min, ${o.cycle_km} km` };
      return { ...s, label: rides === 1 ? `${span} min` : `${span}` };
    }
    if (s.kind === 'train') {
      const name = trains[train++]?.line_name ?? '';
      return { ...s, label: span >= 15 ? `${name} ${span} min` : name };
    }
    return s;
  });
  const start = segs[0]?.from;
  if (nowM !== undefined && start !== undefined && start - nowM > 1) named.unshift({ kind: 'wait', from: nowM, to: start });
  return named;
}

/** Same train, same arrival: the rows differ only in where you board. */
const trainKey = (o: Option) => trainsOf(o).map((t) => `${t.line_id}@${t.arrive}`).join('|') || null;

function Progress({ completed, total, pending }: { completed: number; total: number; pending: { from: string }[] }) {
  const t = useT();
  const names = [...new Set(pending.map((p) => p.from))].slice(0, 3).join(', ');
  const share = Math.max(0.04, completed / Math.max(total, 1));
  const fill = useSharedValue(share);
  useEffect(() => { fill.set(withTiming(share, { duration: 260 })); }, [share, fill]);
  const bar = useAnimatedStyle(() => ({ transform: [{ scaleX: fill.get() }] }));
  return (
    <Animated.View entering={FadeIn.duration(160)} exiting={FadeOut.duration(160)} style={st.prog} accessibilityLiveRegion="polite" accessibilityLabel={`Checking trains, ${completed} of ${total}`}>
      <View style={[st.track, { backgroundColor: t.rule }]}><Animated.View style={[st.fill, { backgroundColor: t.ink }, bar]} /></View>
      <Text style={[type.bodyS, { color: t.ink2 }]} numberOfLines={1}>{names ? `Checking trains from ${names}` : 'Checking trains'}</Text>
    </Animated.View>
  );
}

function Figure({ n, unit, size, colour }: { n: number; unit: string; size: number; colour: string }) {
  return (
    <View style={st.fig}>
      <Text style={[type.display, { fontSize: size, lineHeight: size, color: colour }]}>{n}</Text>
      <Text style={[type.title, { fontSize: Math.max(12, Math.round(size * 0.36)), lineHeight: Math.max(13, Math.round(size * 0.36) + 1), color: colour, paddingBottom: 2 }]}>{unit}</Text>
    </View>
  );
}

// A route card. Every card carries what you need to decide; details live behind a tap.
// Cards only re-render when their own option or the clock changes.
const Card = memo(function Card({ o, axis, preference, top, sameTrain, wayForward, now, nowM, onPick, onRef }: {
  o: Option; axis: Axis; preference: Preference; top: boolean; sameTrain: boolean; wayForward: boolean;
  now: Date | null; nowM?: number; onPick: (o: Option) => void; onRef: (id: string, v: ComponentRef<typeof View> | null) => void;
}) {
  const t = useT();
  const fg = top ? t.onPlate : t.ink;
  const fg2 = top ? t.onPlate2 : t.ink2;
  const size = sameTrain ? 26 : top ? 40 : 34;
  const segs = useMemo(() => labelled(o, now ? nowM : undefined), [o, now, nowM]);
  const [leaveTop, leaveBig] = leaveOf(o, now);
  const tr = firstTrain(o);
  const what = sameTrain && tr ? `Same ${tr.line_name} train, from ${short(tr.from)}` : whatOf(o);
  const rule = sameTrain ? null : ruleOf(o, wayForward);
  const figures = o.kind === 'cycle_only'
    ? <Figure n={o.cycle_min} unit={'min\nall riding'} size={size} colour={fg} />
    : preference === 'fastest'
      ? <><Figure n={o.duration_min} unit={'min\ntotal'} size={size} colour={fg} /><Figure n={o.cycle_min} unit={'min\nriding'} size={size} colour={fg} /></>
      : <><Figure n={o.cycle_min} unit={'min\nriding'} size={size} colour={fg} /><Figure n={o.duration_min} unit={'min\ntotal'} size={size} colour={fg} /></>;
  return (
    <Animated.View entering={FadeIn.duration(200)} layout={LinearTransition.duration(220)}>
      <View ref={(v) => onRef(o.id, v)} collapsable={false}>
        <Pressable onPress={() => onPick(o)} accessibilityRole="button" accessibilityHint="Opens the route"
          accessibilityLabel={`${o.cycle_min} minutes riding, ${o.duration_min} minutes total. ${leaveTop} ${leaveBig}. ${what}.${rule ? ` ${rule}.` : ''}`}
          style={[st.card, sameTrain && st.compact, top ? { backgroundColor: t.plate } : { backgroundColor: t.card, borderColor: t.rule, borderWidth: StyleSheet.hairlineWidth }]}>
          <View style={st.head}>
            <View style={st.figs}>{figures}</View>
            <View style={st.leave}>
              <Text style={[type.bodyS, { color: fg2, textAlign: 'right' }]}>{leaveTop}</Text>
              <Text style={[type.display, { fontSize: sameTrain ? 17 : 20, lineHeight: sameTrain ? 19 : 22, color: fg, textAlign: 'right' }]}>{leaveBig}</Text>
            </View>
          </View>
          {!sameTrain && <View style={{ marginTop: 10 }}><JourneyBand segs={segs} axis={axis} onPlate={top} /></View>}
          {(o.kind === 'hybrid' || sameTrain) && <Text style={[type.bodyS, { color: top ? t.onPlate2 : t.ink, marginTop: sameTrain ? 4 : 6 }]} numberOfLines={2}>{what}</Text>}
          {!!rule && tr && (
            <View style={st.rule}>
              <FormSwatch form={formOf(o.status)} colour={legible(tr.colour ?? t.line, top ? t.plate : t.card)} ink={fg} />
              <Text style={[type.bodyS, { color: fg, flex: 1 }]} numberOfLines={2}>{rule}</Text>
            </View>
          )}
        </Pressable>
      </View>
    </Animated.View>
  );
});

export function Results({ title, sub, plan, error, loading, preference, onPreference, onBack, onTime, onOpen, onRetry, nowM, planningNow, active }: {
  title: string; sub: string; plan: PlanResponse | null; error: string | null; loading: boolean; preference: Preference;
  onPreference: (p: Preference) => void; onBack: () => void; onTime: () => void; onOpen: (o: Option) => void; onRetry: () => void;
  nowM?: number; planningNow: boolean; active: boolean;
}) {
  const t = useT();
  const insets = useSafeAreaInsets();
  const clockNow = useNow();
  const now = planningNow ? clockNow : null;

  const { list, wayForward } = useMemo(() => {
    if (!plan) return { list: [] as Option[], wayForward: false };
    const confirmed = plan.options.some((o) => o.kind === 'hybrid' && (o.status === 'allowed' || o.status === 'not_guaranteed'));
    const later = plan.earliest_legal[0];
    const wf = !!later && !confirmed && (preference === 'least_cycling' || preference === 'balanced');
    return { list: wf ? [later, ...plan.options] : [...plan.options, ...plan.earliest_legal], wayForward: wf };
  }, [plan, preference]);

  // A later row on the same train as an earlier one only differs in where you board,
  // so it shows compactly.
  const sameTrain = useMemo(() => {
    const seen = new Set<string>();
    return new Set(list.filter((o) => {
      const key = trainKey(o);
      if (!key) return false;
      const repeat = seen.has(key);
      seen.add(key);
      return repeat;
    }).map((o) => o.id));
  }, [list]);

  // One row per line and reason: the same blocked train reached from two stations is
  // one fact, not two options.
  const blocked = useMemo(() => {
    const seen = new Map<string, { o: Option; times: Set<string> }>();
    for (const o of plan?.blocked ?? []) {
      const r = reasonOf(o);
      const key = `${r.line}|${r.why}`;
      const entry = seen.get(key) ?? { o, times: new Set<string>() };
      [r.time, ...o.other_departures].filter(Boolean).forEach((x) => entry.times.add(x));
      seen.set(key, entry);
    }
    return [...seen.values()].slice(0, 2);
  }, [plan]);

  // Disruption is said once, at the top, not on every card.
  const notices = useMemo(() => [...new Set(list.flatMap((o) => o.warnings))].slice(0, 2), [list]);
  const progress = plan?.progress;
  const trains = list.filter((o) => o.kind === 'hybrid').length;
  const riding = list.some((o) => o.kind === 'cycle_only');
  const summary = trains
    ? `${trains} ${trains === 1 ? 'route' : 'routes'} with a train${riding ? ', and riding all the way' : ''}.`
    : progress && !progress.done ? 'Checking trains…' : 'No trains that take bikes for this trip.';

  const fitted = useMemo(() => axisFor(list, nowM), [list, nowM]);
  // Hold the clock steady for this trip. Trains arrive late, and rescaling every line
  // each time would make the whole list lurch.
  const trip = `${title}|${sub}`;
  const [clock, setClock] = useState<{ trip: string; axis: Axis } | null>(null);
  const axis = holdAxis(clock?.trip === trip ? clock.axis : null, fitted, 30);
  if (list.length && (clock?.trip !== trip || clock.axis !== axis)) setClock({ trip, axis });

  // Signature motion: the tapped card grows into the route, and shrinks back on return.
  const calm = useReducedMotion();
  const root = useRef<ComponentRef<typeof View>>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const rowRefs = useRef(new Map<string, ComponentRef<typeof View>>());
  const onRowRef = useCallback((id: string, v: ComponentRef<typeof View> | null) => {
    if (v) rowRefs.current.set(id, v); else rowRefs.current.delete(id);
  }, []);
  const growth = useSharedValue(0);
  const fade = useSharedValue(1);
  const [ghost, setGhost] = useState<{ id: string; from: Rect } | null>(null);

  const measure = (id: string, then: (r: Rect) => void, missing: () => void) => {
    const row = rowRefs.current.get(id);
    if (!row || !root.current) { missing(); return; }
    // Against this screen: Android window coordinates skip the status bar.
    root.current.measureInWindow((rx, ry) => row.measureInWindow((x, y, width, height) => then({ x: x - rx, y: y - ry, width, height })));
  };
  const open = (o: Option) => {
    trail('open_option', o.title);
    if (calm || ghost) { onOpen(o); return; }
    measure(o.id, (from) => {
      fade.set(1);
      growth.set(0);
      setGhost({ id: o.id, from });
      growth.set(withTiming(1, { duration: 300, easing: Easing.bezier(0.2, 0, 0, 1) }, (done) => { if (done) scheduleOnRN(onOpen, o); }));
    }, () => onOpen(o));
  };
  // Cards are memoised, so they hold one stable handler that calls the latest open.
  const latestOpen = useRef(open);
  useEffect(() => { latestOpen.current = open; });
  const onPick = useCallback((o: Option) => latestOpen.current(o), []);

  // Back from the route: the full-screen ghost shrinks into its card again.
  const ghostId = ghost?.id;
  useEffect(() => {
    if (!active || !ghostId) return;
    const clear = () => setGhost(null);
    measure(ghostId, (from) => {
      setGhost({ id: ghostId, from });
      growth.set(withTiming(0, { duration: 260, easing: Easing.bezier(0.3, 0, 0.8, 0.15) }));
      fade.set(withTiming(0, { duration: 300 }, (done) => { if (done) scheduleOnRN(clear); }));
    }, () => { fade.set(withTiming(0, { duration: 160 }, (done) => { if (done) scheduleOnRN(clear); })); });
  }, [active]); // eslint-disable-line react-hooks/exhaustive-deps

  const ghostStyle = useAnimatedStyle(() => {
    if (!ghost) return {};
    const at = (a: number, b: number) => interpolate(growth.get(), [0, 1], [a, b]);
    return { opacity: fade.get(), left: at(ghost.from.x, 0), top: at(ghost.from.y, 0), width: at(ghost.from.width, size.width),
      height: at(ghost.from.height, size.height), borderRadius: at(16, 0) };
  });

  const picker = <PreferenceBar value={preference} onChange={onPreference} bottom={insets.bottom} />;
  return (
    <View ref={root} collapsable={false} onLayout={(e) => setSize(e.nativeEvent.layout)} style={{ flex: 1, paddingTop: insets.top }}>
      <AppBar title={title} sub={sub} onBack={onBack} action={<IconButton name="schedule" label="Change time" onPress={onTime} />} />
      {!list.length && (
        <View style={[st.center, { paddingBottom: 80 + insets.bottom }]}>
          {error ? (
            <>
              <Text style={[type.title, { fontSize: 25, color: t.ink, textAlign: 'center' }]}>Couldn’t plan this one</Text>
              <Text style={[type.body, { color: t.ink2, textAlign: 'center', marginTop: 6, marginBottom: 16 }]}>{error}</Text>
              <Button label="Try again" onPress={onRetry} style={{ alignSelf: 'stretch' }} />
            </>
          ) : loading || !plan ? (
            <>
              <ActivityIndicator color={t.ink} size="large" />
              <Text style={[type.body, { color: t.ink2, marginTop: 12 }]}>Planning your ride…</Text>
            </>
          ) : (
            <Text style={[type.body, { color: t.ink2, textAlign: 'center' }]}>No options within your cycling limit. Raise it in Settings.</Text>
          )}
        </View>
      )}
      {!!list.length && (
        <ScrollView style={{ flex: 1 }} contentContainerStyle={{ paddingBottom: 96 + insets.bottom }}
          refreshControl={<RefreshControl refreshing={false} onRefresh={onRetry} colors={[t.act]} />}>
          <Text style={[type.bodyS, st.summary, { color: t.ink2 }]} accessibilityRole="header">
            <Text style={{ color: t.ink, fontFamily: 'Roboto_500Medium' }}>{SORTED[preference]}</Text> {summary}
          </Text>
          {notices.map((w) => <Notice key={w} text={w} style={{ paddingTop: 4, paddingBottom: 0 }} />)}
          {!!progress && !progress.done && <Progress completed={progress.completed} total={progress.total} pending={progress.pending} />}
          <AxisLabels axis={axis} style={{ marginHorizontal: 32, marginTop: 10, marginBottom: 4 }} />
          {list.map((o, i) => (
            <Card key={o.id} o={o} axis={axis} preference={preference} top={i === 0} sameTrain={sameTrain.has(o.id)}
              wayForward={wayForward && i === 0} now={now} nowM={nowM} onPick={onPick} onRef={onRowRef} />
          ))}
          {blocked.length > 0 && (
            // Shown so the rider knows the train exists, but faded: it is not a choice.
            <View style={st.blocked} accessibilityRole="summary">
              <Text style={[type.label, { color: t.ink2 }]}>Not possible with a bike</Text>
              {blocked.map(({ o, times }) => {
                const r = reasonOf(o);
                return (
                  <View key={o.id} style={[st.blockedRow, { borderColor: t.rule }]} accessible
                    accessibilityLabel={`${r.line}, ${[...times].sort().join(', ')}. Not allowed: ${r.why}`}>
                    <Icon name="block" size={18} color={t.ink2} />
                    <View style={{ flex: 1 }}>
                      <Text style={[type.bodyS, { color: t.ink2 }]} numberOfLines={1}>
                        {r.line} <Text style={{ textDecorationLine: 'line-through' }}>{[...times].sort().slice(0, 3).join('  ')}</Text>
                      </Text>
                      <Text style={[type.bodyS, { color: t.ink2 }]} numberOfLines={2}>{r.why}{ruleCredit(o)}</Text>
                    </View>
                  </View>
                );
              })}
            </View>
          )}
          {!!progress?.timed_out && <Text style={[type.bodyS, st.note, { color: t.ink2 }]}>{progress.timed_out} train searches took too long. Pull down to try again.</Text>}
          {!!plan?.meta.estimated_pairs && <Text style={[type.bodyS, st.note, { color: t.ink2 }]}>Train times estimated from a typical timetable for this day.</Text>}
          {!!plan?.meta.hidden_by_cycle_cap && <Text style={[type.bodyS, st.note, { color: t.ink2 }]}>{plan.meta.hidden_by_cycle_cap} hidden by your cycling limit.</Text>}
        </ScrollView>
      )}
      {picker}
      {ghost && <Animated.View pointerEvents="none" style={[{ position: 'absolute', backgroundColor: t.ground }, ghostStyle]} />}
    </View>
  );
}

const st = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 28 },
  summary: { marginHorizontal: 16, marginTop: 2 },
  card: { marginHorizontal: 16, marginTop: 8, paddingHorizontal: 16, paddingTop: 12, paddingBottom: 14, borderRadius: 16 },
  compact: { paddingTop: 10, paddingBottom: 10 },
  head: { flexDirection: 'row', alignItems: 'flex-start' },
  figs: { flexDirection: 'row', alignItems: 'flex-end', gap: 14, flexShrink: 1 },
  fig: { flexDirection: 'row', alignItems: 'flex-end', gap: 5 },
  leave: { marginLeft: 'auto', paddingLeft: 8 },
  rule: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 },
  blocked: { marginHorizontal: 32, marginTop: 18, opacity: 0.75 },
  blockedRow: { flexDirection: 'row', gap: 10, paddingVertical: 8, borderTopWidth: StyleSheet.hairlineWidth },
  prog: { marginHorizontal: 16, paddingTop: 10, gap: 6 },
  track: { height: 4, borderRadius: 2, overflow: 'hidden' },
  fill: { height: 4, transformOrigin: 'left' },
  note: { marginHorizontal: 32, marginTop: 12 },
});
