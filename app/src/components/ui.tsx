import { MaterialIcons } from '@expo/vector-icons';
import type { ComponentProps, ReactNode } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View, type ViewStyle } from 'react-native';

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

export function AppBar({ title, sub, onBack, action }: { title: string; sub?: string; onBack: () => void; action?: ReactNode }) {
  const t = useT();
  return (
    <View style={s.bar}>
      <IconButton name="arrow-back" label="Back" onPress={onBack} />
      <View style={{ flex: 1, paddingLeft: 4 }}>
        <Text style={[type.labelL, { color: t.ink }]} numberOfLines={1}>{title}</Text>
        {!!sub && <Text style={[type.bodyS, { color: t.ink2 }]} numberOfLines={1}>{sub}</Text>}
      </View>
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

export function PreferenceChips({ value, onChange }: { value: Preference; onChange: (p: Preference) => void }) {
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flexGrow: 0 }} contentContainerStyle={s.chips}>
      {PREFERENCES.map(([id, label]) => <Chip key={id} label={label} on={value === id} onPress={() => onChange(id)} />)}
    </ScrollView>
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
  const span = axis.b - axis.a;
  return (
    <View style={[{ flexDirection: 'row', height: 19 }, style]} accessibilityElementsHidden importantForAccessibility="no">
      {axis.ticks.map((m) => {
        const pct = ((m - axis.a) / span) * 100;
        const pos: ViewStyle = pct > 90 ? { right: `${100 - pct}%` } : pct < 8 ? { left: `${pct}%` } : { left: `${pct}%`, transform: [{ translateX: -18 }] };
        return <Text key={m} style={[type.label, { color: t.ink2, position: 'absolute' }, pos]}>{clock(m)}</Text>;
      })}
    </View>
  );
}

const s = StyleSheet.create({
  ib: { width: 48, height: 48, alignItems: 'center', justifyContent: 'center' },
  bar: { flexDirection: 'row', alignItems: 'center', minHeight: 64, paddingHorizontal: 4 },
  chips: { paddingHorizontal: 12, paddingBottom: 10, gap: 8 },
  chip: { minHeight: 48, paddingHorizontal: 14, flexDirection: 'row', alignItems: 'center', gap: 8, borderRadius: 8, borderWidth: 1.5 },
  btn: { height: 58, borderRadius: 29, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8 },
});
