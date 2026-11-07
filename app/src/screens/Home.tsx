import { useEffect, useState } from 'react';
import { AppState, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { LineStatus, Place } from '../api';
import { DAY_A, DAY_B, Mark, WindowLine } from '../components/Line';
import { Icon, IconButton } from '../components/ui';
import { bikesAt } from '../lines';
import { useBikeWindows, useLineStatus } from '../query';
import { asPlace, type SavedPlace } from '../places';
import type { Settings } from '../settings';
import { short, type, useT } from '../theme';

const OVERGROUND = ['liberty', 'lioness', 'mildmay', 'suffragette', 'weaver', 'windrush'];
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

// Worked out from the windows and the current time, never from a cached status.
function headline(bans: { from: string; to: string }[], minute: number) {
  const { inside, next } = bikesAt(bans, minute);
  if (inside) return `Bikes back at ${inside.to}`;
  if (next) return `Bikes OK until ${next.from}`;
  return bans.length ? 'Bikes OK tonight' : 'Bikes OK all day';
}

/** The current time, kept fresh so the headline can't outlive the moment it describes. */
function useNow() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const beat = () => setNow(new Date());
    const timer = setInterval(beat, 30000);
    const sub = AppState.addEventListener('change', (s) => { if (s === 'active') beat(); });
    return () => { clearInterval(timer); sub.remove(); };
  }, []);
  return now;
}

function checked(iso: string | null) {
  if (!iso) return '';
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
}

export function Home({ settings, saved, here, locating, onWhereTo, onPickFrom, onLater, onSettings, onPlace, onAddPlace, onEditPlace }: {
  settings: Settings; saved: SavedPlace[]; here: Place | null; locating: boolean; onWhereTo: () => void; onPickFrom: () => void; onLater: () => void; onSettings: () => void;
  onPlace: (p: Place) => void; onAddPlace: () => void; onEditPlace: (p: SavedPlace) => void;
}) {
  const t = useT();
  const insets = useSafeAreaInsets();
  const { fontScale } = useWindowDimensions();
  const d = useNow();
  const windows = useBikeWindows(settings.serverUrl, d);
  const status = useLineStatus(settings.serverUrl, OVERGROUND);
  const w = windows.data;
  // Show what we know: an error only matters when there is nothing to show.
  const failed = !w && windows.isError ? windows.error.message : null;
  const bad = Object.entries(status.data?.lines ?? {}).filter(([, s]: [string, LineStatus]) => s.severity !== 10);
  const alert = bad.length ? `${cap(bad[0][0])}: ${bad[0][1].status.toLowerCase()}${bad.length > 1 ? ` (+${bad.length - 1} more)` : ''}` : null;
  const nowM = d.getHours() * 60 + d.getMinutes();
  const pct = ((Math.max(nowM, DAY_A) - DAY_A) / (DAY_B - DAY_A)) * 100;
  const peak = (a: number, b: number) => ((a + b) / 2 - DAY_A) / (DAY_B - DAY_A) * 100;
  const chip = (p: SavedPlace) => (
    <Pressable key={p.id} onPress={() => onPlace(asPlace(p))} onLongPress={() => onEditPlace(p)} accessibilityRole="button"
      accessibilityLabel={`${p.name}, ${p.label}`} accessibilityHint="Long press to edit"
      style={[st.save, { backgroundColor: t.surface, borderColor: t.ink }]}>
      <Icon name={p.icon} size={22} />
      <Text style={[type.labelL, { color: t.ink, flexShrink: 0 }]} numberOfLines={1}>{p.name}</Text>
    </Pressable>
  );

  return (
    <View style={{ flex: 1 }}>
      <View style={[st.field, { backgroundColor: t.orange, paddingTop: insets.top }]}>
        <View style={st.brand}>
          <Mark width={92} dots="#101216" />
          <IconButton name="settings" label="Settings" onPress={onSettings} color="#101216" />
        </View>
        {failed ? (
          <>
            <Text style={[type.display, st.h, { color: t.onOrange, fontSize: 44, lineHeight: 46 }]}>Can’t reach Cutline</Text>
            <Text style={[type.body, st.sub, { color: t.onOrange }]}>{failed}</Text>
          </>
        ) : (
          <>
            <Text style={[type.display, st.h, { color: t.onOrange }]} numberOfLines={2}>{w ? headline(w.no_bikes, nowM) : ' '}</Text>
            <Text style={[type.bodyS, st.sub, { color: t.onOrange }]}>
              {w ? `London Overground. TfL rules, checked ${checked(w.source.checked)}` : 'Checking today’s bike windows…'}
            </Text>
            <View style={{ marginHorizontal: 20 }}>
              <WindowLine bans={w?.no_bikes ?? []} now={nowM >= DAY_A ? nowM : undefined} colour="#101216" />
              <View style={st.tk}>
                {(w?.no_bikes ?? []).map((b) => {
                  const [ah, am] = b.from.split(':').map(Number); const [bh, bm] = b.to.split(':').map(Number);
                  const p = peak(ah * 60 + am, bh * 60 + bm);
                  // Drop a Peak label that would touch Now; the gap in the line still shows the peak.
                  return Math.abs(p - pct) < 12 * fontScale ? null : <Text key={b.from} style={[type.label, st.tkT, { left: `${p}%`, color: t.onOrange }]}>Peak</Text>;
                })}
                <Text style={[type.label, st.tkT, { left: `${pct}%`, color: t.onOrange }, pct < 5 && { transform: [] }]}>Now</Text>
              </View>
            </View>
            {/* Height is reserved so a late status doesn't shove the page down. */}
            <View style={st.alert}>{!!alert && <Animated.View entering={FadeIn.duration(200)} style={st.alertIn}><Icon name="info-outline" size={20} color="#101216" /><Text style={[type.bodyS, { color: t.onOrange, flex: 1 }]} numberOfLines={1}>{alert}</Text></Animated.View>}</View>
          </>
        )}
      </View>

      <ScrollView style={{ flex: 1 }} contentContainerStyle={{ paddingTop: 14 }} keyboardShouldPersistTaps="handled">
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={st.saves} keyboardShouldPersistTaps="handled">
          {saved.map(chip)}
          <Pressable onPress={onAddPlace} accessibilityRole="button" style={[st.save, { borderColor: t.ink2 }]}>
            <Icon name="add" size={22} />
            <Text style={[type.labelL, { color: t.ink, flexShrink: 0 }]}>{saved.length ? 'Add' : 'Add a place'}</Text>
          </Pressable>
        </ScrollView>
        {settings.recents.slice(0, 3).map((p) => (
          <Pressable key={`${p.label}${p.lat}`} onPress={() => onPlace(p)} accessibilityRole="button" style={[st.rec, { borderColor: t.rule }]}>
            <Icon name="history" />
            <Text style={[type.labelL, { color: t.ink, flex: 1 }]} numberOfLines={1}>{short(p.label)}</Text>
          </Pressable>
        ))}
      </ScrollView>

      <View style={[st.dock, { paddingBottom: insets.bottom + 12 }]}>
        <Pressable onPress={onPickFrom} accessibilityRole="button" accessibilityLabel="Change start" style={st.from}>
          <Icon name="my-location" size={18} />
          <Text style={[type.bodyS, { color: t.ink }]} numberOfLines={1}>{here ? `From ${here.label === 'Current location' ? 'current location' : here.label}` : locating ? 'From current location' : 'Choose a start'}</Text>
        </Pressable>
        <Pressable onPress={onWhereTo} accessibilityRole="search" accessibilityLabel="Where to?" style={[st.search, { backgroundColor: t.surface, borderColor: t.ink }]}>
          <Icon name="search" />
          <Text style={[type.title, { color: t.ink, fontSize: 27, flex: 1 }]}>Where to?</Text>
        </Pressable>
        <View style={[st.seg, { borderColor: t.ink2 }]}>
          <View style={[st.segI, { backgroundColor: t.act }]} accessibilityState={{ selected: true }}><Text style={[type.labelL, { color: t.onAct }]}>Now</Text></View>
          <Pressable onPress={onLater} accessibilityRole="button" style={st.segI}><Icon name="schedule" size={20} /><Text style={[type.labelL, { color: t.ink }]}>Later</Text></Pressable>
        </View>
      </View>
    </View>
  );
}

const st = StyleSheet.create({
  field: { paddingBottom: 18 },
  brand: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingLeft: 20, paddingRight: 4, paddingTop: 2 },
  h: { fontSize: 58, lineHeight: 58, paddingHorizontal: 20, paddingTop: 4 },
  sub: { paddingHorizontal: 20, paddingTop: 6, paddingBottom: 14 },
  tk: { height: 19, marginTop: 6 },
  tkT: { position: 'absolute', transform: [{ translateX: -14 }] },
  alert: { minHeight: 22, marginHorizontal: 20, marginTop: 10 },
  alertIn: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  saves: { flexDirection: 'row', gap: 8, paddingHorizontal: 16, paddingBottom: 6 },
  save: { minHeight: 48, paddingHorizontal: 14, flexDirection: 'row', alignItems: 'center', gap: 8, borderRadius: 8, borderWidth: 1.5 },
  rec: { flexDirection: 'row', alignItems: 'center', gap: 14, minHeight: 56, marginHorizontal: 20, borderBottomWidth: StyleSheet.hairlineWidth },
  dock: { paddingHorizontal: 12, paddingTop: 8 },
  from: { flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 40, paddingHorizontal: 6 },
  search: { height: 68, borderRadius: 34, borderWidth: 2.5, flexDirection: 'row', alignItems: 'center', gap: 12, paddingHorizontal: 22 },
  seg: { flexDirection: 'row', marginTop: 10, height: 48, borderRadius: 24, borderWidth: 1.5, overflow: 'hidden' },
  segI: { flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8 },
});
