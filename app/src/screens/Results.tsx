import { type ComponentRef, memo, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import Animated, { Easing, FadeIn, FadeOut, interpolate, LinearTransition, useAnimatedStyle, useReducedMotion, useSharedValue, withSequence, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { scheduleOnRN } from 'react-native-worklets';

import type { Option, PlanResponse, Preference, TrainLeg } from '../api';
import { FormSwatch, JourneyLine } from '../components/Line';
import { AppBar, AxisLabels, Button, Icon, IconButton, PreferenceChips } from '../components/ui';
import { trail } from '../report/trail';
import { axisFor, formOf, holdAxis, type Axis, segmentsOf } from '../lines';
import { hhmm, legible, mins, short, type, useT } from '../theme';

type Rect = { x: number; y: number; width: number; height: number };
type Ghost = { option: Option; from: Rect; to: Rect; lineFrom: number; lineTo: number; lineX: number; lineW: number };

// A row's journey line sits this far above the row's bottom edge (padding + line).
const ROW_LINE_FROM_BOTTOM = 24;

const firstTrain = (o: Option) => o.legs.find((l): l is TrainLeg => l.type === 'train');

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

function sayLines(o: Option, wayForward: boolean): [string, string] {
  const tr = firstTrain(o);
  if (!tr) return ['Ride all the way', `${o.cycle_km} km`];
  const from = `${hhmm(tr.depart)} from ${short(tr.from)}`;
  if (wayForward) return [`First ${tr.line_name} that takes bikes, ${hhmm(tr.depart)}`, `From ${short(tr.from)}. Earlier trains don't allow bikes.`];
  if (o.status === 'allowed') return [`Bikes allowed on the ${tr.line_name}`, from];
  if (o.status === 'not_guaranteed') return ['Allowed, space not guaranteed', `${tr.line_name} ${from}. Staff may refuse a busy train.`];
  return [statusWords(o), `${tr.line_name} ${from}`];
}

// Compare arrivals, not durations: a later train can be shorter yet get you there later.
function versus(o: Option, ride?: Option | null) {
  if (o.kind !== 'hybrid' || !ride) return null;
  return `Riding from ${hhmm(ride.leave_by)} arrives ${hhmm(ride.arrive)}.`;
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

// Rows only re-render when their own option or the clock changes, so a new train
// arriving doesn't repaint the whole list.
const OptionRow = memo(function OptionRow({ o, axis, preference, hidden, onPick, onRef }: {
  o: Option; axis: Axis; preference: Preference; hidden: boolean;
  onPick: (o: Option) => void; onRef: (id: string, v: ComponentRef<typeof View> | null) => void;
}) {
  const t = useT();
  const segs = useMemo(() => segmentsOf(o), [o]);
  const tr = firstTrain(o);
  const d = !tr ? `Ride all the way, ${o.cycle_km} km`
    : o.status === 'allowed' ? `${tr.line_name}, ${hhmm(tr.depart)} from ${short(tr.from)}`
    : `${statusWords(o)}. ${tr.line_name} ${hhmm(tr.depart)} from ${short(tr.from)}`;
  return (
    <Animated.View entering={FadeIn.duration(200)} layout={LinearTransition.duration(220)} style={{ opacity: hidden ? 0 : 1, backgroundColor: t.ground }}>
      <View ref={(v) => onRef(o.id, v)} collapsable={false}>
        <Pressable onPress={() => onPick(o)} accessibilityRole="button" accessibilityLabel={`${o.cycle_min} minutes riding, ${o.duration_min} minutes total, arrive ${hhmm(o.arrive)}. ${d}`} style={[st.opt, { borderColor: t.rule }]}>
          <View style={st.l1}>
            {o.kind === 'cycle_only' ? <RowFigure n={o.cycle_min} unit="min all riding" /> : (
              <>
                <RowFigure n={preference === 'fastest' ? o.duration_min : o.cycle_min} unit={preference === 'fastest' ? 'total' : 'riding'} />
                <RowFigure n={preference === 'fastest' ? o.cycle_min : o.duration_min} unit={preference === 'fastest' ? 'riding' : 'total'} />
              </>
            )}
            <Text style={[type.bodyS, { color: t.ink, marginLeft: 'auto' }]}>Arrive {hhmm(o.arrive)}</Text>
          </View>
          <Text style={[type.bodyS, { color: t.ink2, marginBottom: 8 }]} numberOfLines={2}>{d}</Text>
          <JourneyLine segs={segs} axis={axis} height={12} />
        </Pressable>
      </View>
    </Animated.View>
  );
});

function Figure({ n, unit }: { n: number; unit: string }) {
  const t = useT();
  return (
    <View style={st.fig}>
      <Text style={[type.display, st.num, { color: t.onPlate }]}>{n}</Text>
      <Text style={[type.title, st.lab, { color: t.onPlate }]}>{unit}</Text>
    </View>
  );
}

export function Results({ title, sub, plan, error, loading, preference, onPreference, onBack, onTime, onOpen, onRetry, nowM }: {
  title: string; sub: string; plan: PlanResponse | null; error: string | null; loading: boolean; preference: Preference;
  onPreference: (p: Preference) => void; onBack: () => void; onTime: () => void; onOpen: (o: Option) => void; onRetry: () => void; nowM?: number;
}) {
  const t = useT();
  const insets = useSafeAreaInsets();
  // A pick belongs to one plan and preference; a new search starts from the top option.
  const pickKey = `${plan?.progress?.job_id}|${preference}`;
  const [pickedFor, setPicked] = useState<{ key: string; id: string } | null>(null);
  const picked = pickedFor?.key === pickKey ? pickedFor.id : null;

  const { hero, rows, wayForward } = useMemo(() => {
    if (!plan) return { hero: null, rows: [] as Option[], wayForward: false };
    const confirmed = plan.options.some((o) => o.kind === 'hybrid' && (o.status === 'allowed' || o.status === 'not_guaranteed'));
    const later = plan.earliest_legal[0];
    const wf = !!later && !confirmed && (preference === 'least_cycling' || preference === 'balanced');
    const all = wf ? [later, ...plan.options] : [...plan.options, ...plan.earliest_legal];
    const chosen = all.find((o) => o.id === picked) ?? all[0] ?? null;
    return { hero: chosen, rows: all.filter((o) => o !== chosen), wayForward: wf && chosen === later };
  }, [plan, picked, preference]);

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
  const progress = plan?.progress;
  const fitted = useMemo(() => axisFor([...(hero ? [hero] : []), ...rows], nowM), [hero, rows, nowM]);
  // Hold the clock steady for this trip. Trains arrive late, and rescaling every line
  // each time would make the whole list lurch.
  const trip = `${title}|${sub}`;
  const [clock, setClock] = useState<{ trip: string; axis: Axis } | null>(null);
  const axis = holdAxis(clock?.trip === trip ? clock.axis : null, fitted, 30);
  if (hero && (clock?.trip !== trip || clock.axis !== axis)) setClock({ trip, axis });
  // Signature motion: the tapped row grows into the plate, carrying its line with it.
  const calm = useReducedMotion();
  const scroll = useRef<ComponentRef<typeof ScrollView>>(null);
  const scrollY = useRef(0);
  const root = useRef<ComponentRef<typeof View>>(null);
  const plateRef = useRef<ComponentRef<typeof View>>(null);
  const plateLine = useRef<ComponentRef<typeof View>>(null);
  const rowRefs = useRef(new Map<string, ComponentRef<typeof View>>());
  const onRowRef = useCallback((id: string, v: ComponentRef<typeof View> | null) => {
    if (v) rowRefs.current.set(id, v); else rowRefs.current.delete(id);
  }, []);
  const growth = useSharedValue(0);
  const ghostOpacity = useSharedValue(1);
  const [ghost, setGhost] = useState<Ghost | null>(null);
  const land = (id: string) => {
    setPicked({ key: pickKey, id });
    ghostOpacity.set(withTiming(0, { duration: 130 }, (done) => { if (done) scheduleOnRN(setGhost, null); }));
  };
  const pick = (o: Option) => {
    trail('pick_option', o.title);
    const row = rowRefs.current.get(o.id);
    if (calm || ghost || !row || !plateRef.current) { setPicked({ key: pickKey, id: o.id }); return; }
    // Measured against this screen: Android window coordinates skip the status bar.
    root.current?.measureInWindow((rx, ry) => {
      row.measureInWindow((x, y, width, height) => {
        plateRef.current?.measureInWindow((px, py, pw, ph) => {
          plateLine.current?.measureInWindow((lx, ly, lw) => {
            growth.set(0);
            ghostOpacity.set(1);
            setGhost({
              option: o,
              from: { x: x - rx, y: y - ry, width, height },
              to: { x: px - rx, y: py - ry + scrollY.current, width: pw, height: ph },
              lineFrom: y - ry + height - ROW_LINE_FROM_BOTTOM, lineTo: ly - ry + scrollY.current, lineX: lx - rx, lineW: lw,
            });
            scroll.current?.scrollTo({ y: 0, animated: true });
            growth.set(withTiming(1, { duration: 340, easing: Easing.bezier(0.3, 0, 0, 1) }, (done) => { if (done) scheduleOnRN(land, o.id); }));
          });
        });
      });
    });
  };
  // The row list is memoised, so it holds one stable handler that calls the latest pick.
  const latestPick = useRef(pick);
  useEffect(() => { latestPick.current = pick; });
  const onPick = useCallback((o: Option) => latestPick.current(o), []);

  const ghostBox = useAnimatedStyle(() => {
    if (!ghost) return {};
    const at = (a: number, b: number) => interpolate(growth.get(), [0, 1], [a, b]);
    return { opacity: ghostOpacity.get(), left: at(ghost.from.x, ghost.to.x), top: at(ghost.from.y, ghost.to.y),
      width: at(ghost.from.width, ghost.to.width), height: at(ghost.from.height, ghost.to.height), borderRadius: at(4, 18) };
  });
  const ghostRide = useAnimatedStyle(() => {
    if (!ghost) return {};
    return { opacity: ghostOpacity.get(), top: interpolate(growth.get(), [0, 1], [ghost.lineFrom, ghost.lineTo]) };
  });
  // When the answer changes the plate dips and recovers. It never goes fully blank.
  const heroId = hero?.id;
  const plateFade = useSharedValue(1);
  useEffect(() => {
    plateFade.set(withSequence(withTiming(0.4, { duration: 0 }), withTiming(1, { duration: 200 })));
  }, [heroId, plateFade]);
  const plateContent = useAnimatedStyle(() => ({ opacity: plateFade.get() }));

  const [line1, line2] = hero ? sayLines(hero, wayForward) : ['', ''];
  const heroForm = hero ? formOf(hero.status) : 'solid';
  const waitSeg = wayForward && nowM !== undefined && hero ? [{ kind: 'wait' as const, from: nowM, to: mins(hero.leave_by) }] : [];

  return (
    <View ref={root} collapsable={false} style={{ flex: 1, paddingTop: insets.top }}>
      <AppBar title={title} sub={sub} onBack={onBack} action={<IconButton name="schedule" label="Change time" onPress={onTime} />} />
      <PreferenceChips value={preference} onChange={onPreference} />
      {!hero && (
        <View style={st.center}>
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
      {hero && (
        <ScrollView ref={scroll} style={{ flex: 1 }} contentContainerStyle={{ paddingBottom: 96 + insets.bottom }}
          onScroll={(e) => { scrollY.current = e.nativeEvent.contentOffset.y; }} scrollEventThrottle={32}
          refreshControl={<RefreshControl refreshing={false} onRefresh={onRetry} colors={[t.act]} />}>
          <AxisLabels axis={axis} style={{ marginHorizontal: 28, marginBottom: 6 }} />
          <Animated.View ref={plateRef} layout={LinearTransition.duration(220)} collapsable={false} style={[st.plate, { backgroundColor: t.plate }]} accessibilityLabel={`${hero.cycle_min} minutes riding, ${hero.duration_min} minutes total. Leave ${hhmm(hero.leave_by)}, arrive ${hhmm(hero.arrive)}. ${line1}. ${line2}`}>
            <Animated.View style={plateContent}>
            <View style={st.top}>
              {hero.kind === 'cycle_only' ? <Figure n={hero.cycle_min} unit={'min\nall riding'} /> : (
                <>
                  <Figure n={preference === 'fastest' ? hero.duration_min : hero.cycle_min} unit={preference === 'fastest' ? 'min\ntotal' : 'min\nriding'} />
                  <Figure n={preference === 'fastest' ? hero.cycle_min : hero.duration_min} unit={preference === 'fastest' ? 'min\nriding' : 'min\ntotal'} />
                </>
              )}
            </View>
            <Text style={[type.body, { color: t.onPlate2, marginTop: 8 }]}>
              Leave <Text style={{ color: t.onPlate, fontFamily: 'Roboto_500Medium' }}>{hhmm(hero.leave_by)}</Text>, arrive <Text style={{ color: t.onPlate, fontFamily: 'Roboto_500Medium' }}>{hhmm(hero.arrive)}</Text>
            </Text>
            {!!versus(hero, plan?.cycle_only) && <Text style={[type.bodyS, { color: t.onPlate2 }]}>{versus(hero, plan?.cycle_only)}</Text>}
            <View ref={plateLine} collapsable={false} style={{ marginVertical: 14 }}><JourneyLine segs={[...waitSeg, ...segmentsOf(hero)]} axis={axis} onPlate now={wayForward ? nowM : undefined} /></View>
            <View style={st.say}>
              <FormSwatch form={hero.kind === 'cycle_only' ? 'ride' : heroForm} colour={hero.kind === 'cycle_only' ? t.ridePlate : legible(firstTrain(hero)?.colour ?? t.linePlate, t.plate)} ink={t.onPlate} />
              <View style={{ flex: 1 }}>
                <Text style={[type.body, { color: t.onPlate }]}>{line1}</Text>
                <Text style={[type.bodyS, { color: t.onPlate2 }]}>{hero.kind === 'cycle_only' && progress && !progress.done ? `${line2}. Trains still being checked.` : line2}</Text>
                {hero.warnings.slice(0, 2).map((w) => <Text key={w} style={[type.bodyS, { color: t.onPlate2, marginTop: 4 }]} numberOfLines={2}>{w}</Text>)}
              </View>
            </View>
            </Animated.View>
          </Animated.View>
          {!!progress && !progress.done && <Progress completed={progress.completed} total={progress.total} pending={progress.pending} />}
          {rows.map((o) => <OptionRow key={o.id} o={o} axis={axis} preference={preference} hidden={ghost?.option.id === o.id} onPick={onPick} onRef={onRowRef} />)}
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
          {!!progress?.done && !!plan && !plan.options.some((o) => o.kind === 'hybrid') && !plan.earliest_legal.length && <Text style={[type.bodyS, st.note, { color: t.ink2 }]}>No useful trains that take bikes for this trip.</Text>}
          {!!plan?.meta.estimated_pairs && <Text style={[type.bodyS, st.note, { color: t.ink2 }]}>Train times estimated from a typical timetable for this day.</Text>}
          {!!plan?.meta.hidden_by_cycle_cap && <Text style={[type.bodyS, st.note, { color: t.ink2 }]}>{plan.meta.hidden_by_cycle_cap} hidden by your cycling limit.</Text>}
        </ScrollView>
      )}
      {ghost && <Animated.View pointerEvents="none" style={[{ position: 'absolute', backgroundColor: t.plate }, ghostBox]} />}
      {ghost && (
        <Animated.View pointerEvents="none" style={[{ position: 'absolute', left: ghost.lineX, width: ghost.lineW }, ghostRide]}>
          <JourneyLine segs={segmentsOf(ghost.option)} axis={axis} onPlate />
        </Animated.View>
      )}
      {hero && (
        <View style={[st.dock, { backgroundColor: t.ground, paddingBottom: insets.bottom + 12 }]}>
          <Button label="See the route" icon="arrow-forward" onPress={() => onOpen(hero)} />
        </View>
      )}
    </View>
  );
}

function RowFigure({ n, unit }: { n: number; unit: string }) {
  const t = useT();
  return (
    <View style={st.rf}>
      <Text style={[type.display, { fontSize: 32, lineHeight: 34, color: t.ink }]}>{n}</Text>
      <Text style={[type.label, { color: t.ink }]}>{unit}</Text>
    </View>
  );
}

const st = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 28 },
  plate: { marginHorizontal: 12, paddingHorizontal: 16, paddingTop: 14, paddingBottom: 16, borderRadius: 18 },
  top: { flexDirection: 'row', alignItems: 'flex-end', gap: 22 },
  fig: { flexDirection: 'row', alignItems: 'flex-end', gap: 7 },
  num: { fontSize: 84, lineHeight: 84 },
  lab: { fontSize: 20, lineHeight: 21, paddingBottom: 6 },
  say: { flexDirection: 'row', gap: 10 },
  blocked: { marginHorizontal: 28, marginTop: 18, opacity: 0.75 },
  blockedRow: { flexDirection: 'row', gap: 10, paddingVertical: 8, borderTopWidth: StyleSheet.hairlineWidth },
  opt: { marginHorizontal: 28, paddingTop: 10, paddingBottom: 12, borderBottomWidth: StyleSheet.hairlineWidth },
  l1: { flexDirection: 'row', alignItems: 'baseline', gap: 6 },
  dock: { position: 'absolute', left: 0, right: 0, bottom: 0, paddingHorizontal: 12, paddingTop: 8 },
  rf: { flexDirection: 'row', alignItems: 'baseline', gap: 4, marginRight: 8 },
  prog: { marginHorizontal: 28, paddingTop: 12, paddingBottom: 6, gap: 6 },
  track: { height: 4, borderRadius: 2, overflow: 'hidden' },
  fill: { height: 4, transformOrigin: 'left' },
  note: { marginHorizontal: 28, marginTop: 12 },
});
