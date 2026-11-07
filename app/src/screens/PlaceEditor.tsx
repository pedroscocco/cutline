import { Alert, KeyboardAvoidingView, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import Animated, { FadeIn, FadeOut, SlideInDown, SlideOutDown } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Button, Icon, IconButton } from '../components/ui';
import { type Draft, PLACE_ICONS } from '../places';
import { type, useT } from '../theme';

export function PlaceEditor({ draft, busy, error, onChange, onPickLocation, onSave, onDelete, onClose }: {
  draft: Draft; busy: boolean; error: string | null; onChange: (d: Draft) => void; onPickLocation: () => void;
  onSave: () => void; onDelete?: () => void; onClose: () => void;
}) {
  const t = useT();
  const insets = useSafeAreaInsets();
  const ready = draft.name.trim().length > 0 && !!draft.place && !busy;
  const confirmDelete = () => Alert.alert(`Remove ${draft.name}?`, undefined, [
    { text: 'Keep it', style: 'cancel' },
    { text: 'Remove', style: 'destructive', onPress: onDelete },
  ]);
  return (
    <>
      <Animated.View entering={FadeIn.duration(200)} exiting={FadeOut.duration(160)} style={[StyleSheet.absoluteFill, { backgroundColor: t.scrim }]}>
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} accessibilityLabel="Close" />
      </Animated.View>
      <KeyboardAvoidingView behavior="padding" style={st.dock} pointerEvents="box-none">
        <Animated.View entering={SlideInDown.duration(260)} exiting={SlideOutDown.duration(200)}
          style={[st.sheet, { backgroundColor: t.surface, paddingBottom: insets.bottom + 16 }]}>
          <View style={[st.grab, { backgroundColor: t.ink2 }]} />
          <ScrollView keyboardShouldPersistTaps="handled">
            <View style={st.head}>
              <Text style={[type.display, { fontSize: 30, lineHeight: 34, color: t.ink, flex: 1 }]}>{draft.id ? 'Edit place' : 'Save a place'}</Text>
              <IconButton name="close" label="Close" onPress={onClose} />
            </View>
            <Text style={[type.label, st.label, { color: t.ink2 }]}>Name</Text>
            <TextInput value={draft.name} onChangeText={(name) => onChange({ ...draft, name })} placeholder="Work, Gym, Mum's…" placeholderTextColor={t.ink2}
              maxLength={40} accessibilityLabel="Name" selectionColor={t.act}
              style={[type.labelL, st.input, { color: t.ink, borderColor: t.rule, backgroundColor: t.ground }]} />
            <Text style={[type.label, st.label, { color: t.ink2 }]}>Where</Text>
            <Pressable onPress={onPickLocation} accessibilityRole="button" accessibilityLabel={draft.place ? `Location ${draft.place.label}, change` : 'Choose a location'}
              style={[st.where, { borderColor: t.rule, backgroundColor: t.ground }]}>
              <Icon name="place" size={22} />
              <View style={{ flex: 1 }}>
                <Text style={[type.labelL, { color: t.ink }]} numberOfLines={1}>{draft.place ? draft.place.label : 'Choose a location'}</Text>
                {!!draft.place?.sub && <Text style={[type.bodyS, { color: t.ink2 }]} numberOfLines={1}>{draft.place.sub}</Text>}
              </View>
              <Text style={[type.label, { color: t.act }]}>{draft.place ? 'Change' : 'Find'}</Text>
            </Pressable>
            <Text style={[type.label, st.label, { color: t.ink2 }]}>Icon</Text>
            <View style={st.icons}>
              {PLACE_ICONS.map((name) => {
                const on = draft.icon === name;
                return (
                  <Pressable key={name} onPress={() => onChange({ ...draft, icon: name })} accessibilityRole="radio" accessibilityState={{ selected: on }}
                    accessibilityLabel={name.replace(/-/g, ' ')} style={[st.icon, { backgroundColor: on ? t.act : 'transparent', borderColor: on ? t.act : t.rule }]}>
                    <Icon name={name} size={24} color={on ? t.onAct : t.ink} />
                  </Pressable>
                );
              })}
            </View>
            {!!error && <Text style={[type.bodyS, { color: t.ink, marginTop: 12 }]}>{error}</Text>}
            <Button label={busy ? 'Saving…' : 'Save place'} onPress={onSave} disabled={!ready} style={{ marginTop: 16 }} />
            {!!onDelete && (
              <Pressable onPress={confirmDelete} accessibilityRole="button" style={st.delete}>
                <Text style={[type.labelL, { color: t.ink2 }]}>Remove this place</Text>
              </Pressable>
            )}
          </ScrollView>
        </Animated.View>
      </KeyboardAvoidingView>
    </>
  );
}

const st = StyleSheet.create({
  dock: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, justifyContent: 'flex-end' },
  sheet: { maxHeight: '92%', borderTopLeftRadius: 28, borderTopRightRadius: 28, paddingHorizontal: 20, paddingTop: 10 },
  grab: { width: 36, height: 4, borderRadius: 2, alignSelf: 'center', marginBottom: 10, opacity: 0.6 },
  head: { flexDirection: 'row', alignItems: 'center' },
  label: { marginTop: 14, marginBottom: 6 },
  input: { minHeight: 52, borderWidth: 1, borderRadius: 10, paddingHorizontal: 14 },
  where: { minHeight: 56, borderWidth: 1, borderRadius: 10, paddingHorizontal: 14, flexDirection: 'row', alignItems: 'center', gap: 12 },
  icons: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  icon: { width: 52, height: 52, borderRadius: 10, borderWidth: 1.5, alignItems: 'center', justifyContent: 'center' },
  delete: { minHeight: 48, alignItems: 'center', justifyContent: 'center', marginTop: 6 },
});
