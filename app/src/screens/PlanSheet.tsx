import DateTimePicker, { DateTimePickerAndroid } from '@react-native-community/datetimepicker';
import { memo, useMemo, useState } from 'react';
import { Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { GestureDetector, usePanGesture } from 'react-native-gesture-handler';
import Animated, { FadeIn, FadeOut, type SharedValue, SlideInDown, SlideOutDown, useAnimatedStyle, useSharedValue } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { scheduleOnRN } from 'react-native-worklets';

import { DAY_A, DAY_B, FormSwatch, WindowLine } from '../components/Line';
import { Button, Icon, IconButton } from '../components/ui';
import { bikesAt } from '../lines';
import { useBikeWindows } from '../query';
import { clock, dayLabel, type, useT, ymd } from '../theme';

const NO_BANS: { from: string; to: string }[] = [];
const THUMB = 30;
const STEP = 5;
const LAST = DAY_B - STEP; // the line ends at midnight, which belongs to tomorrow

const snap = (m: number) => {
  'worklet';
  return Math.min(LAST, Math.max(DAY_A, Math.round(m / STEP) * STEP));
};

const placeOf = (m: number) => (snap(m) - DAY_A) / (DAY_B - DAY_A);

/**
 * The time slider's moving part. The drag runs on the UI thread and is measured against
 * the slider itself, so the thumb can't jump. It must not re-render during a drag: that
 * would rebuild the gesture and stall the very thread moving the thumb. So it takes the
 * thumb's position as a shared value, never the time.
 */
const Scrub = memo(function Scrub({ place, bans, onChange }: {
  place: SharedValue<number>; bans: { from: string; to: string }[]; onChange: (m: number) => void;
}) {
  const t = useT();
  const width = useSharedValue(0);
  const sent = useSharedValue(-1);
  const told = useSharedValue(0);

  // React re-renders the sheet to show the new time, so it hears at most every 90 ms
  // and always at the end.
  const report = (m: number, force: boolean) => {
    'worklet';
    const now = Date.now();
    if (m === sent.get() || (!force && now - told.get() < 90)) return;
    sent.set(m);
    told.set(now);
    scheduleOnRN(onChange, m);
  };
  const move = (x: number, force = false) => {
    'worklet';
    const w = width.get();
    if (w === 0) return;
    const f = Math.min(1, Math.max(0, x / w));
    place.set(f);
    report(snap(DAY_A + f * (DAY_B - DAY_A)), force);
  };
  const pan = usePanGesture({
    minDistance: 0, // claim the touch at once, so the sheet can't take it mid-drag
    onBegin: (e) => { 'worklet'; move(e.x, true); },
    onUpdate: (e) => { 'worklet'; move(e.x); },
    onFinalize: () => { 'worklet'; report(snap(DAY_A + place.get() * (DAY_B - DAY_A)), true); },
  });
  const thumb = useAnimatedStyle(() => ({ transform: [{ translateX: place.get() * width.get() - THUMB / 2 }] }));
  return (
    <GestureDetector gesture={pan}>
      <Animated.View style={st.scrub} onLayout={(e) => width.set(e.nativeEvent.layout.width)}>
        <View style={st.line} pointerEvents="none"><WindowLine bans={bans} colour={t.ink} /></View>
        <Animated.View pointerEvents="none" style={[st.thumb, { backgroundColor: t.act, borderColor: t.surface }, thumb]} />
      </Animated.View>
    </GestureDetector>
  );
});

const DayChip = memo(function DayChip({ day, name, on, serverUrl, onPress }: {
  day: Date; name: string; on: boolean; serverUrl: string; onPress: (d: Date) => void;
}) {
  const t = useT();
  const bans = useBikeWindows(serverUrl, day).data?.no_bikes ?? NO_BANS;
  return (
    <Pressable onPress={() => onPress(day)} accessibilityRole="button" accessibilityState={{ selected: on }} accessibilityLabel={dayLabel(day)}
      style={[st.day, { backgroundColor: on ? t.act : 'transparent', borderColor: on ? t.act : t.rule }]}>
      <Text style={[type.label, { color: on ? t.onAct : t.ink }]}>{name}</Text>
      <View style={{ marginTop: 8 }}><WindowLine bans={bans} colour={on ? t.onAct : t.ink} ticks={false} height={8} /></View>
    </Pressable>
  );
});

export function PlanSheet({ value, serverUrl, onClose, onPick }: {
  value: Date | null; serverUrl: string; onClose: () => void; onPick: (d: Date | null) => void;
}) {
  const t = useT();
  const insets = useSafeAreaInsets();
  const days = useMemo(() => {
    // Today, tomorrow, the coming weekend, then the next days: four distinct, in order.
    const base = new Date(); base.setHours(0, 0, 0, 0);
    const at = (n: number) => { const d = new Date(base); d.setDate(d.getDate() + n); return d; };
    const toSat = (6 - base.getDay() + 7) % 7;
    const want = [0, 1, toSat, toSat + 1];
    for (let n = 2; new Set(want).size < 4; n++) want.push(n);
    return [...new Set(want)].sort((x, y) => x - y).slice(0, 4).map(at);
  }, []);

  const initial = value ?? new Date();
  const [day, setDay] = useState<Date>(() => { const d = new Date(initial); d.setHours(0, 0, 0, 0); return d; });
  const [minute, setMinute] = useState(initial.getHours() * 60 + initial.getMinutes());
  const place = useSharedValue(placeOf(minute));
  // A time from the native picker or TalkBack moves the thumb too.
  const setTime = (m: number) => { setMinute(m); place.set(placeOf(m)); };
  const [iosTime, setIosTime] = useState(false);

  const bans = useBikeWindows(serverUrl, day).data?.no_bikes ?? NO_BANS;
  const { inside: ban, next } = bikesAt(bans, minute);
  const date = day.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
  const words: [string, string] = ban
    ? [`No Overground bikes until ${ban.to}`, date]
    : [next ? `Overground bikes OK until ${next.from}` : 'Overground bikes OK', date];

  const openDate = () => DateTimePickerAndroid.open({ value: day, mode: 'date', minimumDate: new Date(), onChange: (e, d) => {
    if (e.type === 'set' && d) {
      const x = new Date(d); x.setHours(0, 0, 0, 0); setDay(x);
    }
  } });
  const pickerDate = () => { const d = new Date(day); d.setHours(Math.floor(minute / 60), minute % 60); return d; };
  const openTime = () => {
    if (Platform.OS !== 'android') { setIosTime((v) => !v); return; }
    DateTimePickerAndroid.open({ value: pickerDate(), mode: 'time', is24Hour: true, onChange: (e, d) => {
      if (e.type === 'set' && d) setTime(d.getHours() * 60 + d.getMinutes());
    } });
  };
  const confirm = () => { onPick(pickerDate()); };
  const isSame = (a: Date, b: Date) => ymd(a) === ymd(b);
  const label = isSame(day, new Date()) ? 'today' : day.toLocaleDateString('en-GB', { weekday: 'short' });

  return (
    <>
      <Animated.View entering={FadeIn.duration(200)} exiting={FadeOut.duration(160)} style={[StyleSheet.absoluteFill, { backgroundColor: t.scrim }]}>
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} accessibilityLabel="Close" />
      </Animated.View>
      <Animated.View entering={SlideInDown.duration(260)} exiting={SlideOutDown.duration(200)} style={[st.sheet, { backgroundColor: t.surface, paddingBottom: insets.bottom + 16 }]}>
        <View style={[st.grab, { backgroundColor: t.ink2 }]} />
        <ScrollView keyboardShouldPersistTaps="handled">
          <View style={st.head}>
            <Text style={[type.display, { fontSize: 34, lineHeight: 38, color: t.ink, flex: 1 }]}>When are you leaving?</Text>
            <IconButton name="close" label="Close" onPress={onClose} />
          </View>
          <View style={st.days}>
            {days.map((d, i) => (
              <DayChip key={ymd(d)} day={d} on={ymd(d) === ymd(day)} serverUrl={serverUrl} onPress={setDay}
                name={i === 0 ? 'Today' : d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric' }).replace(',', '')} />
            ))}
            {Platform.OS === 'android' && (
              <Pressable onPress={openDate} accessibilityRole="button" accessibilityLabel="Pick a date" style={[st.cal, { borderColor: t.rule }]}><Icon name="calendar-month" /></Pressable>
            )}
          </View>
          <Pressable onPress={openTime} accessibilityRole="button" accessibilityLabel={`Time ${clock(minute)}, change`} style={[st.plate, { backgroundColor: t.plate }]}>
            <Text style={[type.display, { fontSize: 84, lineHeight: 84, color: t.onPlate }]}>{clock(minute)}</Text>
            <View style={st.say}>
              <FormSwatch form={ban ? 'cut' : 'solid'} colour={t.linePlate} ink={t.onPlate} />
              <View style={{ flex: 1 }}>
                <Text style={[type.body, { color: t.onPlate }]}>{words[0]}</Text>
                <Text style={[type.bodyS, { color: t.onPlate2 }]}>{words[1]}</Text>
              </View>
            </View>
          </Pressable>
          {iosTime && Platform.OS === 'ios' && <DateTimePicker value={pickerDate()} mode="time" display="spinner" onChange={(_, d) => d && setTime(d.getHours() * 60 + d.getMinutes())} />}
          <View accessible accessibilityRole="adjustable" accessibilityLabel="Time of day" accessibilityValue={{ text: clock(minute) }}
            accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
            onAccessibilityAction={(e) => setTime(snap(minute + (e.nativeEvent.actionName === 'increment' ? 15 : -15)))}>
            <Scrub place={place} bans={bans} onChange={setMinute} />
          </View>
          <View style={st.tk} pointerEvents="none">
            {[360, 840, 1320].map((m) => <Text key={m} style={[type.label, { color: t.ink2, position: 'absolute', left: `${((m - DAY_A) / (DAY_B - DAY_A)) * 100}%`, transform: [{ translateX: -18 }] }]}>{clock(m)}</Text>)}
          </View>
        </ScrollView>
        <Button label={`Show routes for ${label} ${clock(minute)}`} icon="arrow-forward" onPress={confirm} style={{ marginTop: 12 }} />
        <Button label="Leave now" onPress={() => onPick(null)} style={{ marginTop: 8, backgroundColor: 'transparent', borderWidth: 1.5, borderColor: t.ink2, height: 48 }} textColor={t.ink} />
      </Animated.View>
    </>
  );
}

const st = StyleSheet.create({
  sheet: { position: 'absolute', left: 0, right: 0, bottom: 0, maxHeight: '92%', borderTopLeftRadius: 28, borderTopRightRadius: 28, paddingHorizontal: 20, paddingTop: 10 },
  grab: { width: 36, height: 4, borderRadius: 2, alignSelf: 'center', marginBottom: 10, opacity: 0.6 },
  head: { flexDirection: 'row', alignItems: 'center' },
  days: { flexDirection: 'row', gap: 8, marginTop: 12, marginBottom: 16 },
  day: { flex: 1, height: 66, borderRadius: 10, borderWidth: 1.5, paddingTop: 9, paddingHorizontal: 8 },
  cal: { width: 52, height: 66, borderRadius: 10, borderWidth: 1.5, alignItems: 'center', justifyContent: 'center' },
  plate: { paddingHorizontal: 16, paddingVertical: 14, borderRadius: 18 },
  say: { flexDirection: 'row', gap: 10, marginTop: 8 },
  scrub: { height: 48, marginTop: 14, marginHorizontal: 15, justifyContent: 'center' },
  line: { position: 'absolute', left: 0, right: 0, top: 8 },
  thumb: { position: 'absolute', left: 0, top: 2, width: THUMB, height: THUMB, borderRadius: THUMB / 2, borderWidth: 4 },
  tk: { height: 20, marginHorizontal: 15 },
});
