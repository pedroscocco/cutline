import * as Haptics from 'expo-haptics';
import { type ComponentRef, memo, useCallback, useEffect, useRef, useState } from 'react';
import { Alert, BackHandler, Image, KeyboardAvoidingView, Pressable, ScrollView, StyleSheet, Text, TextInput, useWindowDimensions, View } from 'react-native';
import { GestureDetector, usePanGesture } from 'react-native-gesture-handler';
import Animated, { FadeIn, FadeOut } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Path } from 'react-native-svg';
import { captureRef } from 'react-native-view-shot';

import { api } from '../api';
import { AppBar, Button, Chip, IconButton } from '../components/ui';
import { diagnosticId, diagnosticSession, flushDiagnostics } from '../diagnostics';
import { type, useT } from '../theme';
import type { Step } from './trail';

export type Capture = { image: string | null; at: string; screen: string; actions: Step[] };
type Point = [number, number];

const INK = '#FF1744'; // reports only; it must read over every colour in the app
const KINDS = [['looks_wrong', 'Looks wrong'], ['bug', 'Bug'], ['remove', 'Remove this'], ['add', 'Add this']] as const;

const pathOf = (s: Point[]) => {
  const [first, ...rest] = s;
  if (!first) return '';
  const line = rest.length ? rest : [[first[0] + 0.1, first[1]]];
  return `M${first[0]} ${first[1]}${line.map((p) => `L${p[0]} ${p[1]}`).join('')}`;
};

// Takes the finger only. Kept apart from the drawing so it doesn't re-render, and
// rebuild its gesture, on every point of a stroke.
const Pad = memo(function Pad({ onStart, onMove, onEnd }: { onStart: (p: Point) => void; onMove: (p: Point) => void; onEnd: () => void }) {
  const pan = usePanGesture({
    runOnJS: true,
    minDistance: 0,
    onBegin: (e) => onStart([e.x, e.y]),
    onUpdate: (e) => onMove([e.x, e.y]),
    onFinalize: () => onEnd(),
  });
  return <GestureDetector gesture={pan}><View style={StyleSheet.absoluteFill} accessibilityLabel="Draw on the screenshot" /></GestureDetector>;
});

export function ReportSheet({ capture, serverUrl, onClose }: { capture: Capture; serverUrl: string; onClose: () => void }) {
  const t = useT();
  const insets = useSafeAreaInsets();
  const { width: w, height: h } = useWindowDimensions();
  const [strokes, setStrokes] = useState<Point[][]>([]);
  const [kind, setKind] = useState<(typeof KINDS)[number][0]>('looks_wrong');
  const [note, setNote] = useState('');
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [reportId] = useState(diagnosticId); // the same id on retries, so nothing files twice
  const surface = useRef<ComponentRef<typeof View>>(null);
  const scroll = useRef<ComponentRef<typeof ScrollView>>(null);
  const drawing = useRef<Point[]>([]);
  const [size] = useState(() => {
    // Fixed once: strokes are in these coordinates, so the keyboard mustn't resize it.
    const height = Math.round(h * 0.56);
    return { height, width: Math.min(Math.round((height * w) / h), w - 24) };
  });

  // Each update carries its own copy: React may run it after the finger has lifted.
  const [onStart] = useState(() => (p: Point) => {
    const stroke = [p];
    drawing.current = stroke;
    setStrokes((s) => [...s, stroke]);
  });
  const [onMove] = useState(() => (p: Point) => {
    if (!drawing.current.length) return;
    const stroke = [...drawing.current, p];
    drawing.current = stroke;
    setStrokes((s) => [...s.slice(0, -1), stroke]);
  });
  const [onEnd] = useState(() => () => { drawing.current = []; });

  const dirty = strokes.length > 0 || note.trim().length > 0;
  const leave = useCallback(() => {
    if (!dirty) { onClose(); return; }
    Alert.alert('Discard this report?', undefined, [
      { text: 'Keep editing', style: 'cancel' },
      { text: 'Discard', style: 'destructive', onPress: onClose },
    ]);
  }, [dirty, onClose]);
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => { leave(); return true; });
    return () => sub.remove();
  }, [leave]);

  const send = async () => {
    setSending(true);
    setProblem(null);
    try {
      const marked = strokes.length ? await captureRef(surface, { format: 'jpg', quality: 0.8, result: 'base64' }) : null;
      await flushDiagnostics(); // so the server has this session's events to join against
      await api.submitReport(serverUrl, {
        report_id: reportId, occurred_at: capture.at, kind, note: note.trim(), screen: capture.screen, session: diagnosticSession,
        actions: capture.actions, screenshot: capture.image, marked,
      });
      await Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      onClose();
    } catch (e: any) {
      setProblem(e?.message ?? 'Could not send this report.');
      setSending(false);
    }
  };

  return (
    <Animated.View entering={FadeIn.duration(160)} exiting={FadeOut.duration(120)} style={[StyleSheet.absoluteFill, { backgroundColor: t.ground, paddingTop: insets.top }]}>
      <AppBar title="Report" sub={capture.screen} onBack={leave} action={strokes.length ? <IconButton name="undo" label="Undo the last mark" onPress={() => setStrokes((s) => s.slice(0, -1))} /> : undefined} />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView ref={scroll} keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingHorizontal: 12, paddingBottom: insets.bottom + 16 }}>
          <View style={{ alignItems: 'center' }}>
            <View ref={surface} collapsable={false} style={[size, st.surface, { backgroundColor: t.surface, borderColor: t.rule }]}>
              {capture.image
                ? <Image source={{ uri: `data:image/jpeg;base64,${capture.image}` }} style={StyleSheet.absoluteFill} resizeMode="stretch" accessibilityIgnoresInvertColors />
                : <Text style={[type.bodyS, { color: t.ink2, padding: 16 }]}>The screenshot didn’t work this time. The note and the action log still send.</Text>}
              <Svg width={size.width} height={size.height} style={StyleSheet.absoluteFill} pointerEvents="none">
                {strokes.flatMap((s, i) => [
                  <Path key={`h${i}`} d={pathOf(s)} stroke="#FFFFFF" strokeWidth={7} strokeLinecap="round" strokeLinejoin="round" fill="none" />,
                  <Path key={`s${i}`} d={pathOf(s)} stroke={INK} strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" fill="none" />,
                ])}
              </Svg>
              <Pad onStart={onStart} onMove={onMove} onEnd={onEnd} />
            </View>
          </View>
          <Text style={[type.bodyS, st.hint, { color: t.ink2 }]}>Draw around what you mean.</Text>
          <View style={st.kinds}>{KINDS.map(([k, label]) => <Chip key={k} label={label} on={kind === k} onPress={() => setKind(k)} />)}</View>
          <TextInput value={note} onChangeText={setNote} multiline placeholder="What's wrong, or what would you like?" placeholderTextColor={t.ink2}
            accessibilityLabel="Your note" selectionColor={t.act} onFocus={() => setTimeout(() => scroll.current?.scrollToEnd({ animated: true }), 250)}
            style={[type.body, st.note, { color: t.ink, backgroundColor: t.surface, borderColor: t.rule }]} />
          {!!problem && <Pressable onPress={send} accessibilityRole="button"><Text style={[type.bodyS, st.hint, { color: t.ink }]}>{problem} Tap to try again.</Text></Pressable>}
          <Button label={sending ? 'Sending…' : 'Send report'} icon="send" onPress={send} disabled={sending} style={{ marginTop: 12 }} />
        </ScrollView>
      </KeyboardAvoidingView>
    </Animated.View>
  );
}

const st = StyleSheet.create({
  surface: { borderWidth: 1, borderRadius: 10, overflow: 'hidden' },
  hint: { textAlign: 'center', marginTop: 8 },
  kinds: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, justifyContent: 'center', marginTop: 10 },
  note: { minHeight: 72, marginTop: 12, padding: 12, borderWidth: 1, borderRadius: 10, textAlignVertical: 'top' },
});
