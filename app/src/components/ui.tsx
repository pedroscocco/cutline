import { MaterialIcons } from '@expo/vector-icons';
import { type ComponentProps, type ReactNode, useState } from 'react';
import { Pressable, StyleSheet, Text, useWindowDimensions, View, type ViewStyle } from 'react-native';

import type { Axis } from '../lines';
import { clock, PREFERENCES, type, useT } from '../theme';
import type { Preference } from '../api';

export type IconName = ComponentProps<typeof MaterialIcons>['name'];
export function Icon({ name, size = 24, color }: { name: IconName; size?: number; color?: string }) {
  const t = useT();
  return <MaterialIcons name={name} size={size} color={color ?? t.ink} />;
}

export function IconButton({ name, label, onPress, color }: { name: IconName; label: string; onPress: () => void; color?: string }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label} style={s.ib} android_ripple={{ borderless: true, radius: 24 }}>
      <Icon name={name} color={color} />
    </Pressable>
  );
}

export function AppBar({ title, sub, onBack, action, onTitle, titleOpen, titleLabel }: {
  title: string; sub?: string; onBack: () => void; action?: ReactNode;
  /** Makes the title a button, with a chevron showing whether what it opens is open. */
  onTitle?: () => void; titleOpen?: boolean; titleLabel?: string;
}) {
  const t = useT();
  const text = (
    <View style={{ flex: 1 }}>
      <Text style={[type.labelL, { color: t.ink }]} numberOfLines={1}>{title}</Text>
      {!!sub && <Text style={[type.bodyS, { color: t.ink2 }]} numberOfLines={1}>{sub}</Text>}
    </View>
  );
  return (
    <View style={s.bar}>
      <IconButton name="arrow-back" label="Back" onPress={onBack} />
      {onTitle ? (
        <Pressable onPress={onTitle} accessibilityRole="button" accessibilityLabel={titleLabel ?? title}
          accessibilityState={{ expanded: !!titleOpen }} style={s.title} android_ripple={{ color: t.rule }}>
          {text}
          <Icon name={titleOpen ? 'expand-less' : 'expand-more'} size={22} color={t.ink2} />
        </Pressable>
      ) : <View style={{ flex: 1, paddingLeft: 4 }}>{text}</View>}
      {action}
    </View>
  );
}

export function Chip({ label, on, onPress, icon }: { label: string; on?: boolean; onPress: () => void; icon?: IconName }) {
  const t = useT();
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: !!on }}
      style={[s.chip, { borderColor: on ? t.act : t.ink2, backgroundColor: on ? t.act : 'transparent' }]}>
      {icon && <Icon name={icon} size={18} color={on ? t.onAct : t.ink} />}
      <Text style={[type.label, { color: on ? t.onAct : t.ink }]}>{label}</Text>
    </Pressable>
  );
}

const PREF_ICONS: Record<Preference, IconName> = {
  least_cycling: 'event-seat', fastest: 'bolt', fewest_changes: 'swap-horiz', balanced: 'balance',
};

/** How the list is sorted, at the bottom in thumb reach. */
export function PreferenceBar({ value, onChange, bottom }: { value: Preference; onChange: (p: Preference) => void; bottom: number }) {
  const t = useT();
  return (
    <View style={[s.pbar, { backgroundColor: t.ground, borderColor: t.rule, paddingBottom: bottom + 8 }]} accessibilityRole="tablist">
      {PREFERENCES.map(([id, label]) => {
        const on = value === id;
        return (
          <Pressable key={id} onPress={() => onChange(id)} accessibilityRole="tab" accessibilityState={{ selected: on }} accessibilityLabel={`Sort by ${label.toLowerCase()}`}
            style={[s.pseg, on && { backgroundColor: t.act }]}>
            <Icon name={PREF_ICONS[id]} size={22} color={on ? t.onAct : t.ink} />
            <Text style={[type.label, { color: on ? t.onAct : t.ink, fontSize: 12, lineHeight: 15 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

/** A notice that shows two lines and opens to the whole text. */
export function Notice({ text, style }: { text: string; style?: ViewStyle }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  return (
    <Pressable onPress={() => setOpen((v) => !v)} accessibilityRole="button" accessibilityHint="Shows the whole notice" style={[s.warn, style]}>
      <Icon name="info-outline" size={20} />
      <Text style={[type.bodyS, { color: t.ink, flex: 1 }]} numberOfLines={open ? undefined : 2}>{text}</Text>
      <Icon name={open ? 'expand-less' : 'expand-more'} size={20} />
    </Pressable>
  );
}

export function Button({ label, icon, onPress, go, style, disabled, textColor }: { label: string; icon?: IconName; onPress: () => void; go?: boolean; style?: ViewStyle; disabled?: boolean; textColor?: string }) {
  const t = useT();
  const fg = textColor ?? t.onAct;
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button"
      style={[s.btn, { backgroundColor: t.act, opacity: disabled ? 0.5 : 1 }, style]}>
      <Text style={[type.action, { color: fg, flexShrink: 1 }]} numberOfLines={1} adjustsFontSizeToFit>{label}</Text>
      {icon && <Icon name={icon} size={22} color={fg} />}
    </Pressable>
  );
}

export function AxisLabels({ axis, style }: { axis: Axis; style?: ViewStyle }) {
  const t = useT();
  const { fontScale } = useWindowDimensions();
  const span = axis.b - axis.a;
  // Larger text needs fewer times along the axis, or they run into each other.
  const ticks = fontScale > 1.15 && axis.ticks.length > 4 ? axis.ticks.filter((_, i) => i % 2 === 0) : axis.ticks;
  return (
    <View style={[{ flexDirection: 'row', height: 19 }, style]} accessibilityElementsHidden importantForAccessibility="no">
      {ticks.map((m) => {
        const pct = ((m - axis.a) / span) * 100;
        const pos: ViewStyle = pct > 90 ? { right: `${100 - pct}%` } : pct < 8 ? { left: `${pct}%` } : { left: `${pct}%`, transform: [{ translateX: -18 }] };
        return <Text key={m} style={[type.label, { color: t.ink2, position: 'absolute' }, pos]}>{clock(m)}</Text>;
      })}
    </View>
  );
}

const s = StyleSheet.create({
  pbar: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', gap: 6, paddingHorizontal: 10, paddingTop: 8, borderTopWidth: StyleSheet.hairlineWidth },
  pseg: { flex: 1, minHeight: 56, alignItems: 'center', justifyContent: 'center', gap: 2, borderRadius: 14, paddingHorizontal: 2 },
  warn: { flexDirection: 'row', alignItems: 'flex-start', gap: 8, paddingHorizontal: 16, paddingVertical: 8 },
  ib: { width: 48, height: 48, alignItems: 'center', justifyContent: 'center' },
  bar: { flexDirection: 'row', alignItems: 'center', minHeight: 64, paddingHorizontal: 4 },
  title: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 4, minHeight: 56, paddingLeft: 4, paddingRight: 8, borderRadius: 12 },
  chip: { minHeight: 48, paddingHorizontal: 14, flexDirection: 'row', alignItems: 'center', gap: 8, borderRadius: 8, borderWidth: 1.5 },
  btn: { height: 58, borderRadius: 29, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8 },
});
