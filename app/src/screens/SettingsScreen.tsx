import { useState } from 'react';
import { ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api } from '../api';
import { AppBar, Chip } from '../components/ui';
import { DEFAULT_SERVER, type Settings } from '../settings';
import { type, useT } from '../theme';

const CAPS: (number | null)[] = [null, 10, 15, 20, 30, 45];
const PACES: [number, string][] = [[0.9, 'Quick'], [1, 'Normal'], [1.1, 'Steady'], [1.2, 'Relaxed'], [1.35, 'Leisurely']];

function H({ children }: { children: string }) {
  const t = useT();
  return <Text style={[type.title, st.h, { color: t.ink }]}>{children}</Text>;
}

export function SettingsScreen({ settings, update, onBack }: { settings: Settings; update: (p: Partial<Settings>) => void; onBack: () => void }) {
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
      </ScrollView>
    </View>
  );
}

const st = StyleSheet.create({
  h: { fontSize: 22, lineHeight: 26, marginTop: 22, marginBottom: 10 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  input: { borderWidth: 1, borderRadius: 8, paddingHorizontal: 12, minHeight: 48, marginBottom: 10 },
});
