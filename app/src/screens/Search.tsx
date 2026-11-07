import { useEffect, useState } from 'react';
import { ActivityIndicator, FlatList, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api, type Place } from '../api';
import { usePlaces } from '../query';
import { Icon, IconButton } from '../components/ui';
import { short, type, useT } from '../theme';

const newSession = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`;
const iconFor = (t?: string) => (t === 'Station' ? 'train' : t === 'Postcode' ? 'markunread-mailbox' : 'place');

export function Search({ title, serverUrl, quick, onPick, onBack }: {
  title: string; serverUrl: string; quick: { place: Place; icon: 'my-location' | 'home' | 'work' | 'history' }[];
  onPick: (p: Place) => void; onBack: () => void;
}) {
  const t = useT();
  const insets = useSafeAreaInsets();
  const [q, setQ] = useState('');
  const [text, setText] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [resolving, setResolving] = useState(false);
  const [session] = useState(newSession);

  useEffect(() => {
    const timer = setTimeout(() => setText(q.trim()), 250);
    return () => clearTimeout(timer);
  }, [q]);

  const places = usePlaces(serverUrl, text, session);
  const hits = places.data?.results ?? [];
  const credit = places.data?.attribution ?? null;
  const error = err ?? (places.isError ? places.error.message : null);
  // A spinner only when there is nothing yet: on every keystroke it would flicker.
  const busy = q.trim().length >= 2 && hits.length === 0 && (places.isFetching || q.trim() !== text);

  const choose = async (p: Place) => {
    if (p.lat !== null && p.lat !== undefined) { onPick(p); return; }
    setResolving(true); setErr(null);
    try {
      const d = await api.resolvePlace(serverUrl, p.place_id!, session);
      onPick({ ...p, lat: d.lat, lon: d.lon, sub: d.sub ?? p.sub });
    } catch (e: any) { setErr(e.message); } finally { setResolving(false); }
  };
  const empty = q.trim().length < 2;
  const row = (p: Place, icon: any, sub?: string) => (
    <Pressable onPress={() => choose(p)} disabled={resolving} accessibilityRole="button" accessibilityLabel={sub ? `${p.label}, ${sub}` : p.label} style={[st.row, { borderColor: t.rule }]}>
      <Icon name={icon} />
      <View style={{ flex: 1 }}>
        <Text style={[type.labelL, { color: t.ink }]} numberOfLines={1}>{p.label}</Text>
        {!!sub && <Text style={[type.bodyS, { color: t.ink2 }]} numberOfLines={1}>{sub}</Text>}
      </View>
    </Pressable>
  );

  return (
    <View style={{ flex: 1, paddingTop: insets.top }}>
      <View style={st.bar}>
        <IconButton name="arrow-back" label="Back" onPress={onBack} />
        <TextInput autoFocus value={q} onChangeText={setQ} placeholder={title} placeholderTextColor={t.ink2} returnKeyType="search"
          accessibilityLabel={title} selectionColor={t.act} cursorColor={t.act}
          style={[type.title, { flex: 1, fontSize: 25, color: t.ink, paddingVertical: 8 }]} />
        {busy ? <View style={{ width: 48, alignItems: 'center' }}><ActivityIndicator color={t.ink} /></View>
          : q ? <IconButton name="close" label="Clear" onPress={() => setQ('')} /> : null}
      </View>
      {error && <Text style={[type.body, { color: t.ink, padding: 20 }]}>{error}</Text>}
      {empty ? (
        <FlatList keyboardShouldPersistTaps="handled" data={quick} keyExtractor={(i) => i.icon + i.place.label}
          renderItem={({ item }) => row({ ...item.place, label: short(item.place.label) }, item.icon)} />
      ) : (
        <FlatList keyboardShouldPersistTaps="handled" data={hits} keyExtractor={(p, i) => `${p.label}${i}`}
          renderItem={({ item }) => row(item, iconFor(item.type), item.sub)}
          ListFooterComponent={credit && hits.length ? <Text style={[type.bodyS, { color: t.ink2, padding: 20 }]}>{credit}</Text> : undefined}
          ListEmptyComponent={!busy && !error ? <Text style={[type.body, { color: t.ink2, padding: 20 }]}>No matches in Greater London. Try a street, station, postcode or place name.</Text> : undefined} />
      )}
    </View>
  );
}

const st = StyleSheet.create({
  bar: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: 4, minHeight: 64 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 14, minHeight: 60, marginHorizontal: 20, borderBottomWidth: StyleSheet.hairlineWidth },
});
