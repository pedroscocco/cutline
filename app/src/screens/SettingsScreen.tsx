import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import app from '../../app.json';
import { api } from '../api';
import { buildId, builtAt } from '../diagnostics';
import { AppBar, Chip, Icon } from '../components/ui';
import type { SavedPlace } from '../places';
import { DEFAULT_SERVER, RIDE_APPS, type RideApp, type Settings } from '../settings';
import { type, useT } from '../theme';

const CAPS: (number | null)[] = [null, 10, 15, 20, 30, 45];
const APPEARANCE: [Settings['appearance'], string, 'brightness-auto' | 'light-mode' | 'dark-mode'][] = [
  ['system', 'Match phone', 'brightness-auto'], ['light', 'Light', 'light-mode'], ['dark', 'Dark', 'dark-mode'],
];
const PACES: [number, string][] = [[0.9, 'Quick'], [1, 'Normal'], [1.1, 'Steady'], [1.2, 'Relaxed'], [1.35, 'Leisurely']];

function H({ children }: { children: string }) {
  const t = useT();
  return <Text style={[type.title, st.h, { color: t.ink }]}>{children}</Text>;
}

export function SettingsScreen({ settings, update, saved, onAddPlace, onEditPlace, onBack, onWhatsNew }: {
  settings: Settings; update: (p: Partial<Settings>) => void; saved: SavedPlace[];
  onAddPlace: () => void; onEditPlace: (p: SavedPlace) => void; onBack: () => void; onWhatsNew?: () => void;
}) {
  const t = useT();
  const insets = useSafeAreaInsets();
  const [url, setUrl] = useState(settings.serverUrl);
  const [check, setCheck] = useState<string | null>(null);
  const test = async () => {
    update({ serverUrl: url.trim() });
    setCheck('Checking…');
    try {
      const h = await api.health(url.trim());
      setCheck(h.ok ? `Connected. Rules ${h.rule_pack}` : 'Server is up, but the cycle router is not ready');
    } catch (e: any) { setCheck(e.message); }
  };
  return (
    <View style={{ flex: 1, paddingTop: insets.top }}>
      <AppBar title="Settings" onBack={onBack} />
      <ScrollView contentContainerStyle={{ paddingHorizontal: 16, paddingBottom: 40 + insets.bottom }} keyboardShouldPersistTaps="handled">
        <H>Saved places</H>
        {saved.map((p) => (
          <Pressable key={p.id} onPress={() => onEditPlace(p)} accessibilityRole="button" accessibilityLabel={`${p.name}, ${p.label}, edit`}
            style={[st.place, { borderColor: t.rule }]}>
            <Icon name={p.icon} />
            <View style={{ flex: 1 }}>
              <Text style={[type.labelL, { color: t.ink }]} numberOfLines={1}>{p.name}</Text>
              <Text style={[type.bodyS, { color: t.ink2 }]} numberOfLines={1}>{p.label}</Text>
            </View>
            <Icon name="edit" size={20} color={t.ink2} />
          </Pressable>
        ))}
        <View style={[st.row, { marginTop: 10 }]}><Chip label="Add a place" icon="add" onPress={onAddPlace} /></View>
        <H>Most cycling in total</H>
        <View style={st.row}>{CAPS.map((c) => <Chip key={String(c)} label={c === null ? 'No limit' : `${c} min`} on={settings.maxCycleMin === c} onPress={() => update({ maxCycleMin: c })} />)}</View>
        <H>Cycling pace</H>
        <View style={st.row}>{PACES.map(([p, l]) => <Chip key={p} label={l} on={settings.pace === p} onPress={() => update({ pace: p })} />)}</View>
        <Text style={[type.bodyS, { color: t.ink2, marginTop: 8 }]}>Scales every cycling time. Relaxed adds 20%, close to TfL’s own estimates.</Text>
        <H>Bike</H>
        <View style={st.row}>
          <Chip label="Standard bike" on={settings.bike === 'conventional'} onPress={() => update({ bike: 'conventional' })} />
          <Chip label="Non-folding e-bike" on={settings.bike === 'ebike'} onPress={() => update({ bike: 'ebike' })} />
        </View>
        <H>Ride with</H>
        <View style={st.row}>
          {(Object.keys(RIDE_APPS) as RideApp[]).map((a) => <Chip key={a} label={RIDE_APPS[a]} on={settings.rideApp === a} onPress={() => update({ rideApp: a })} />)}
        </View>
        <Text style={[type.bodyS, { color: t.ink2, marginTop: 8 }]}>Start ride hands the first ride to this app. Citymapper opens on its own pick of mode, so tap Cycle.</Text>
        <H>Appearance</H>
        <View style={st.row}>
          {APPEARANCE.map(([v, l, i]) => <Chip key={v} label={l} icon={i} on={settings.appearance === v} onPress={() => update({ appearance: v })} />)}
        </View>
        <H>Reports</H>
        <Text style={[type.bodyS, { color: t.ink2 }]}>See something off? Shake the phone, or tap with three fingers. You can draw on the screenshot and add a note.</Text>
        <H>Server</H>
        <TextInput value={url} onChangeText={setUrl} autoCapitalize="none" autoCorrect={false} keyboardType="url" accessibilityLabel="Server address"
          selectionColor={t.act} style={[type.body, st.input, { color: t.ink, backgroundColor: t.surface, borderColor: t.rule }]} />
        <View style={st.row}>
          <Chip label="Test connection" onPress={test} />
          <Chip label="Reset" onPress={() => { setUrl(DEFAULT_SERVER); update({ serverUrl: DEFAULT_SERVER }); setCheck(null); }} />
        </View>
        {!!check && <Text style={[type.bodyS, { color: t.ink, marginTop: 8 }]}>{check}</Text>}
        <H>About</H>
        {!!onWhatsNew && <View style={[st.row, { marginBottom: 10 }]}><Chip label="What’s new" icon="auto-awesome" onPress={onWhatsNew} /></View>}
        <Text style={[type.body, { color: t.ink }]} selectable>Cutline {app.expo.version}, build {buildId}</Text>
        {builtAt && <Text style={[type.bodyS, { color: t.ink2, marginTop: 4 }]}>Built {builtAt.toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</Text>}
      </ScrollView>
    </View>
  );
}

const st = StyleSheet.create({
  place: { flexDirection: 'row', alignItems: 'center', gap: 14, minHeight: 60, borderBottomWidth: StyleSheet.hairlineWidth },
  h: { fontSize: 22, lineHeight: 26, marginTop: 22, marginBottom: 10 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  input: { borderWidth: 1, borderRadius: 8, paddingHorizontal: 12, minHeight: 48, marginBottom: 10 },
});
