import { useState } from 'react';
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import Animated, { FadeIn, FadeOut, SlideInDown, SlideOutDown } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { WhatsNewEntry } from '../api';
import { Mark } from '../components/Line';
import { Button, Icon, IconButton } from '../components/ui';
import { type, useT } from '../theme';

const STATUS: Record<string, string> = { done: 'Fixed', in_progress: 'Being worked on', new: 'Received', wont_fix: 'Not changing' };

function day(iso: string) {
  return new Date(`${iso}T12:00:00`).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
}

/**
 * What changed, newest first. Opens by itself once per new entry; the arrows step back
 * through earlier ones. When an entry fixes something the rider reported, their own
 * words are shown with it, so they know the report landed.
 */
export function WhatsNew({ entries, serverUrl, onClose }: { entries: WhatsNewEntry[]; serverUrl: string; onClose: () => void }) {
  const t = useT();
  const insets = useSafeAreaInsets();
  const [i, setI] = useState(0);
  const e = entries[i];
  if (!e) return null;
  const base = serverUrl.replace(/\/$/, '');
  return (
    <>
      <Animated.View entering={FadeIn.duration(200)} exiting={FadeOut.duration(160)} style={[StyleSheet.absoluteFill, { backgroundColor: t.scrim }]}>
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} accessibilityLabel="Close" />
      </Animated.View>
      <Animated.View entering={SlideInDown.duration(260)} exiting={SlideOutDown.duration(200)}
        style={[st.sheet, { backgroundColor: t.surface, paddingBottom: insets.bottom + 16 }]} accessibilityViewIsModal>
        <View style={[st.grab, { backgroundColor: t.ink2 }]} />
        <View style={st.head}>
          <View style={{ flex: 1 }}>
            <Text style={[type.display, { fontSize: 34, lineHeight: 38, color: t.ink }]} accessibilityRole="header">What’s new</Text>
            <Text style={[type.label, { color: t.ink2 }]}>{day(e.date)}{entries.length > 1 ? `  ·  ${i + 1} of ${entries.length}` : ''}</Text>
          </View>
          <IconButton name="close" label="Close" onPress={onClose} />
        </View>
        <ScrollView style={{ flexGrow: 0 }} contentContainerStyle={{ paddingTop: 14 }}>
          <View style={[st.frame, { borderColor: t.rule, backgroundColor: t.ground }]}>
            {e.image_url
              ? <Image source={{ uri: `${base}${e.image_url}` }} style={st.img} resizeMode="cover" accessibilityIgnoresInvertColors
                  accessibilityLabel={`Screenshot: ${e.title}`} />
              : <View style={[st.img, st.mark]}><Mark width={150} dots={t.orange} solid={t.ink} /></View>}
          </View>
          <Text style={[type.title, { fontSize: 25, lineHeight: 28, color: t.ink, marginTop: 16 }]}>{e.title}</Text>
          {e.points.map((p) => (
            <View key={p} style={st.point}>
              <View style={[st.bullet, { backgroundColor: t.ink2 }]} />
              <Text style={[type.body, { color: t.ink, flex: 1 }]}>{p}</Text>
            </View>
          ))}
          {e.reports.map((r) => (
            <View key={r.id} style={[st.report, { borderColor: t.rule }]}>
              <Icon name={r.status === 'done' ? 'check-circle' : 'schedule'} size={20} color={r.status === 'done' ? t.act : t.ink2} />
              <View style={{ flex: 1 }}>
                <Text style={[type.label, { color: t.ink }]}>You reported this on {day(r.filed)}. {STATUS[r.status] ?? r.status}.</Text>
                {!!r.note && <Text style={[type.bodyS, { color: t.ink2 }]} numberOfLines={3}>“{r.note}”</Text>}
              </View>
            </View>
          ))}
        </ScrollView>
        <View style={st.foot}>
          <IconButton name="chevron-left" label="Earlier change" onPress={() => setI((x) => Math.min(entries.length - 1, x + 1))}
            color={i < entries.length - 1 ? t.ink : t.rule} />
          <IconButton name="chevron-right" label="Later change" onPress={() => setI((x) => Math.max(0, x - 1))}
            color={i > 0 ? t.ink : t.rule} />
          <Button label="Got it" onPress={onClose} style={{ flex: 1, marginLeft: 8 }} />
        </View>
      </Animated.View>
    </>
  );
}

const st = StyleSheet.create({
  sheet: { position: 'absolute', left: 0, right: 0, bottom: 0, maxHeight: '92%', borderTopLeftRadius: 28, borderTopRightRadius: 28, paddingHorizontal: 20, paddingTop: 10 },
  grab: { width: 36, height: 4, borderRadius: 2, alignSelf: 'center', marginBottom: 10, opacity: 0.6 },
  head: { flexDirection: 'row', alignItems: 'flex-start' },
  frame: { borderWidth: StyleSheet.hairlineWidth, borderRadius: 18, overflow: 'hidden' },
  img: { width: '100%', aspectRatio: 2 },
  mark: { alignItems: 'center', justifyContent: 'center' },
  point: { flexDirection: 'row', gap: 12, marginTop: 10, paddingRight: 4 },
  bullet: { width: 6, height: 6, borderRadius: 3, marginTop: 8 },
  report: { flexDirection: 'row', gap: 12, marginTop: 16, paddingTop: 12, borderTopWidth: StyleSheet.hairlineWidth },
  foot: { flexDirection: 'row', alignItems: 'center', marginTop: 14 },
});
