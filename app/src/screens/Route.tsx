import { useCallback, useEffect, useMemo, useRef } from 'react';
import { Linking, Pressable, ScrollView, StyleSheet, Text, useColorScheme, View } from 'react-native';
import MapView, { Marker, Polyline } from 'react-native-maps';
import Animated, { Easing, interpolate, useAnimatedStyle, useReducedMotion, useSharedValue, withDelay, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { CycleLeg, Option, Place, StationLeg, TrainLeg } from '../api';
import { FormSwatch, JourneyLine } from '../components/Line';
import { Button, Icon, IconButton, Notice } from '../components/ui';
import { axisFor, formOf, segmentsOf } from '../lines';
import { trail } from '../report/trail';
import { clock, hhmm, legible, mins, short, textOn, type, useT } from '../theme';
import { RIDE_APPS, type RideApp } from '../settings';
import { statusWords } from './Results';

// Muted basemaps so the route is the only colour on the map.
// Road-number shields (A41, M1…) sit on top of the route and add nothing to it.
const hide = [{ featureType: 'poi', stylers: [{ visibility: 'off' }] }, { featureType: 'transit', stylers: [{ visibility: 'off' }] },
  { featureType: 'road', elementType: 'labels.icon', stylers: [{ visibility: 'off' }] }];
const STEEL_STYLE = [{ stylers: [{ saturation: -80 }] }, ...hide, { featureType: 'water', stylers: [{ color: '#BCCBD8' }] }, { featureType: 'landscape', stylers: [{ color: '#E6E9EC' }] }];
const NIGHT_STYLE = [{ elementType: 'geometry', stylers: [{ color: '#20242A' }] }, { elementType: 'labels.text.fill', stylers: [{ color: '#BDC3CB' }] }, { elementType: 'labels.text.stroke', stylers: [{ color: '#20242A' }] }, { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#383D45' }] }, ...hide, { featureType: 'water', stylers: [{ color: '#111C26' }] }];

const facts = (l: StationLeg) => {
  const f = l.facilities?.facts;
  if (!f) return null;
  const n = (k: string) => Number(f[k] ?? 0);
  const bits = [n('lifts') > 0 && `${n('lifts')} lifts`, n('escalators') > 0 && `${n('escalators')} escalators`].filter(Boolean);
  return bits.length ? bits.join(', ') : null;
};

function liveText(live: NonNullable<TrainLeg['live']>) {
  const late = live.late_min;
  const when = late == null || !live.expected ? 'delayed, no estimate yet'
    : late >= 2 ? `${late} min late, due ${hhmm(live.expected)}` : late <= -2 ? `due ${hhmm(live.expected)}` : 'on time';
  const plat = live.platform && !/unknown/i.test(live.platform) ? `, ${live.platform.replace(/^Platform /, 'platform ')}` : '';
  return `Live: ${when}${plat}.`;
}

function headline(tr: TrainLeg, o: Option) {
  const d = tr.bike_rule?.decision;
  if (d === 'allowed') return 'Bikes allowed';
  if (d === 'allowed_but_not_guaranteed') return 'Allowed, space not guaranteed';
  return statusWords(o);
}

export function Route({ option: o, from, to, rideApp, onBack }: { option: Option; from: Place; to: Place; rideApp: RideApp; onBack: () => void }) {
  const t = useT();
  const insets = useSafeAreaInsets();
  const map = useRef<MapView>(null);
  const scheme = useColorScheme();

  // Signature motion: the journey line turns 90 degrees and becomes the spine.
  const calm = useReducedMotion();
  const reveal = useSharedValue(calm ? 1 : 0);
  const fade = useSharedValue(calm ? 1 : 0);
  const cover = useSharedValue(1);
  useEffect(() => {
    if (calm) return;
    reveal.set(withTiming(1, { duration: 320, easing: Easing.bezier(0.2, 0, 0, 1) }));
    fade.set(withDelay(320, withTiming(1, { duration: 140 })));
  }, [calm, reveal, fade]);
  const turnStyle = useAnimatedStyle(() => ({ opacity: 1 - fade.value, transform: [{ rotate: `${interpolate(reveal.value, [0, 1], [0, 90])}deg` }] }));
  const spineStyle = useAnimatedStyle(() => ({ opacity: fade.value }));
  const coverStyle = useAnimatedStyle(() => ({ opacity: cover.value }));

  // Hide the map's black and unstyled first paint behind its own ground colour.
  const showMap = useCallback(() => { cover.set(withTiming(0, { duration: calm ? 0 : 160 })); }, [cover, calm]);
  useEffect(() => {
    const fallback = setTimeout(showMap, 2500);
    return () => clearTimeout(fallback);
  }, [showMap]);

  const routes = useMemo(() => o.legs.filter((l): l is CycleLeg | TrainLeg => 'polyline' in l && l.polyline.length > 1), [o]);
  const pts = useMemo(() => routes.flatMap((l) => l.polyline.map(([latitude, longitude]) => ({ latitude, longitude }))), [routes]);
  // The same line drawn on the results, in the same forms: never a stand-in bar.
  const turnSegs = useMemo(() => segmentsOf(o), [o]);
  const turnAxis = useMemo(() => axisFor([o]), [o]);
  const firstCycle = o.legs.find((l): l is CycleLeg => l.type === 'cycle');
  const openMaps = () => {
    trail('open_maps', rideApp);
    const end = firstCycle?.polyline[firstCycle.polyline.length - 1] ?? [to.lat, to.lon];
    const dest = `${end[0]},${end[1]}`;
    const name = encodeURIComponent(firstCycle?.to ?? short(to.label));
    // Documented links only. google.navigation: is Google's private scheme: other apps that
    // claim it (Citymapper does) read the whole thing as a search for the text.
    if (rideApp === 'citymapper') {
      // Citymapper's launch link has no mode, so it opens on its own pick; Cycle is one tap.
      const q = `endcoord=${dest}&endname=${name}`;
      Linking.openURL(`citymapper://directions?${q}`).catch(() => Linking.openURL(`https://citymapper.com/directions?${q}`));
    } else {
      Linking.openURL(`https://www.google.com/maps/dir/?api=1&destination=${dest}&travelmode=bicycling&dir_action=navigate`);
    }
  };
  // Running clock for steps the plan doesn't time-stamp directly.
  const clocks = useMemo(() => {
    const out: number[] = [];
    let m = mins(o.leave_by);
    for (const l of o.legs) {
      if (l.type === 'train') { out.push(mins(l.depart)); m = mins(l.arrive); }
      else { out.push(m); m += l.minutes; }
    }
    return out;
  }, [o]);

  return (
    <View style={{ flex: 1 }}>
      <View style={[st.map, { backgroundColor: t.mapGround }]}>
        <MapView ref={map} style={StyleSheet.absoluteFill} toolbarEnabled={false} rotateEnabled={false} customMapStyle={scheme === 'dark' ? NIGHT_STYLE : STEEL_STYLE}
          onMapReady={() => pts.length > 1 && map.current?.fitToCoordinates(pts, { edgePadding: { top: 70, right: 30, bottom: 30, left: 30 }, animated: false })}
          onMapLoaded={showMap}>
          {routes.map((l, i) => (
            <Polyline key={i} coordinates={l.polyline.map(([latitude, longitude]) => ({ latitude, longitude }))}
              strokeColor={l.type === 'cycle' ? t.ride : t.line} strokeWidth={l.type === 'cycle' ? 5 : 7} lineDashPattern={l.type === 'cycle' ? [2, 12] : undefined} lineCap="round" />
          ))}
          <Marker coordinate={{ latitude: from.lat, longitude: from.lon }} anchor={{ x: 0.5, y: 0.5 }} title="Start"><View style={[st.term, { backgroundColor: t.ride, borderColor: '#fff' }]} /></Marker>
          <Marker coordinate={{ latitude: to.lat, longitude: to.lon }} anchor={{ x: 0.5, y: 0.5 }} title={short(to.label)}><View style={[st.term, { backgroundColor: '#fff', borderColor: '#101216' }]} /></Marker>
        </MapView>
        <Animated.View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: t.mapGround }, coverStyle]} />
        <View style={[st.back, { top: insets.top + 6, backgroundColor: t.surface }]}><IconButton name="arrow-back" label="Back" onPress={onBack} /></View>
      </View>
      <ScrollView style={{ flex: 1 }} contentContainerStyle={{ paddingBottom: 96 + insets.bottom }}>
        <View style={[st.plate, { backgroundColor: t.plate }]}>
          <View>
            <Text style={[type.title, { fontSize: 20, lineHeight: 22, color: t.onPlate }]}>Leave by</Text>
            <Text style={[type.display, { fontSize: 68, lineHeight: 70, color: t.onPlate }]}>{hhmm(o.leave_by)}</Text>
          </View>
          <View style={{ marginLeft: 'auto' }}>
            <Text style={[type.bodyS, st.r, { color: t.onPlate2 }]}>Arrive <Text style={{ color: t.onPlate }}>{hhmm(o.arrive)}</Text></Text>
            <Text style={[type.bodyS, st.r, { color: t.onPlate }]}>{o.cycle_min} min <Text style={{ color: t.onPlate2 }}>riding</Text></Text>
            <Text style={[type.bodyS, st.r, { color: t.onPlate }]}>{o.duration_min} min <Text style={{ color: t.onPlate2 }}>total</Text></Text>
          </View>
        </View>
        {o.warnings.map((w) => <Notice key={w} text={w} />)}
        <View>
        {!calm && (
          <Animated.View pointerEvents="none" style={[st.turn, turnStyle]}>
            <JourneyLine segs={turnSegs} axis={turnAxis} height={12} />
          </Animated.View>
        )}
        <Animated.View style={[st.spine, spineStyle]}>
          {o.legs.map((l, i) => {
            const at = clocks[i];
            if (l.type === 'cycle') {
              if (l.minutes < 0.5) return null;
              return <Step key={i} time={clock(at)} gut="ride"><Text style={[type.labelL, { color: t.ink }]}>Ride {Math.round(l.minutes)} min to {l.to === 'Destination' ? short(to.label) : short(l.to)}</Text><Text style={[type.bodyS, { color: t.ink2 }]}>{l.km} km</Text></Step>;
            }
            if (l.type === 'station') {
              if (l.kind === 'wait') return null;
              const label = l.kind === 'enter' ? 'Into the station' : l.kind === 'exit' ? 'Out of the station' : `Change at ${short(l.station)}`;
              const f = facts(l);
              return <Step key={i} time={clock(at)} gut="station"><Text style={[type.labelL, { color: t.ink }]}>{label}</Text>{!!f && <Text style={[type.bodyS, { color: t.ink2 }]}>{f}</Text>}</Step>;
            }
            const rule = l.bike_rule;
            const src = rule?.sources[0];
            return (
              <Step key={i} time={hhmm(l.depart)} gut="train" colour={legible(l.colour, t.ground)}>
                <View style={st.lt}><View style={[st.lchip, { backgroundColor: l.colour }]}><Text style={[type.label, { color: textOn(l.colour) }]}>{l.line_name}</Text></View><Text style={[type.labelL, { color: t.ink, flexShrink: 1 }]}>to {short(l.to)}</Text></View>
                <Text style={[type.bodyS, { color: t.ink2 }]}>{l.stops} stops{l.direction ? `, towards ${short(l.direction)}` : ''}. Off at {hhmm(l.arrive)}{l.estimated ? ' (estimated)' : ''}.</Text>
                {!!l.live && <Text style={[type.bodyS, { color: l.live.late_min == null || l.live.late_min >= 3 ? t.ink : t.ink2 }]}>{liveText(l.live)}</Text>}
                <View style={st.perm}>
                  <FormSwatch form={formOf(o.status)} colour={legible(l.colour, t.ground)} ink={t.ink} />
                  <View style={{ flex: 1 }}>
                    <Text style={[type.labelL, { color: t.ink }]}>{headline(l, o)}</Text>
                    {!!rule?.summary && <Text style={[type.bodyS, { color: t.ink2 }]}>{rule.best_guess_reason ?? rule.summary}</Text>}
                  </View>
                </View>
                {src && (
                  <Pressable onPress={() => Linking.openURL(src.url)} accessibilityRole="link" style={st.src}>
                    <Text style={[type.bodyS, { color: t.act, textDecorationLine: 'underline', flex: 1 }]}>{src.title}{src.checked ? `, checked ${src.checked}` : ''}</Text>
                    <Icon name="chevron-right" size={18} color={t.act} />
                  </Pressable>
                )}
              </Step>
            );
          })}
          <Step time={hhmm(o.arrive)} gut="end"><Text style={[type.labelL, { color: t.ink }]}>Arrive at {short(to.label)}</Text></Step>
          <Text style={[type.bodyS, { color: t.ink2, marginTop: 10 }]}>Cycle routes © OpenStreetMap contributors. Timetables: Network Rail and TfL. Live trains: National Rail and TfL. Lifts and step-free access don’t mean bikes are allowed.</Text>
        </Animated.View>
        </View>
      </ScrollView>
      <View style={[st.dock, { backgroundColor: t.ground, paddingBottom: insets.bottom + 12 }]}>
        <Button label={`Start ride in ${RIDE_APPS[rideApp]}`} icon="open-in-new" onPress={openMaps} />
      </View>
    </View>
  );
}

function Step({ time, gut, colour, children }: { time: string; gut: 'ride' | 'train' | 'station' | 'end'; colour?: string; children: React.ReactNode }) {
  const t = useT();
  return (
    <View style={st.st}>
      <Text style={[type.label, st.tm, { color: t.ink }]} numberOfLines={1}>{time}</Text>
      <View style={st.gut}>
        {gut === 'train' && <View style={[st.gTr, { backgroundColor: colour }]} />}
        {gut === 'station' && <View style={[st.gSt, { backgroundColor: t.rule }]} />}
        {gut === 'end' && <View style={[st.endDot, { borderColor: t.ink }]} />}
        {gut === 'ride' && <View style={st.gRide}>{Array.from({ length: 5 }, (_, i) => <View key={i} style={[st.dot, { backgroundColor: t.ride }]} />)}</View>}
      </View>
      <View style={{ flex: 1, paddingBottom: 12 }}>{children}</View>
    </View>
  );
}

const st = StyleSheet.create({
  map: { height: 196 },
  back: { position: 'absolute', left: 12, width: 48, height: 48, borderRadius: 24, elevation: 3 },
  plate: { flexDirection: 'row', alignItems: 'center', marginTop: 10, marginHorizontal: 12, paddingHorizontal: 16, paddingVertical: 12, borderRadius: 18 },
  r: { textAlign: 'right' },
  warn: { flexDirection: 'row', gap: 8, marginHorizontal: 20, marginTop: 6, minHeight: 48, alignItems: 'center' },
  spine: { paddingHorizontal: 16, paddingTop: 14 },
  // Starts on the train gutter (spine padding + time column + gap) and pivots at its left end.
  turn: { position: 'absolute', zIndex: 1, left: 100, top: 8, width: 320, height: 12, transformOrigin: '0% 50%' },
  st: { flexDirection: 'row', gap: 6 },
  tm: { width: 64, textAlign: 'right' },
  gut: { width: 28, alignItems: 'center' },
  gTr: { flex: 1, width: 12, borderRadius: 2, marginBottom: 2 },
  gSt: { flex: 1, width: 2 },
  gRide: { flex: 1, justifyContent: 'space-evenly', overflow: 'hidden' },
  dot: { width: 6, height: 6, borderRadius: 3 },
  endDot: { width: 14, height: 14, borderRadius: 7, borderWidth: 3, marginTop: 3 },
  term: { width: 16, height: 16, borderRadius: 8, borderWidth: 3 },
  dock: { position: 'absolute', left: 0, right: 0, bottom: 0, paddingHorizontal: 12, paddingTop: 8 },
  lt: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  lchip: { paddingHorizontal: 7, paddingVertical: 1, borderRadius: 4 },
  perm: { flexDirection: 'row', gap: 10, marginTop: 8 },
  src: { flexDirection: 'row', alignItems: 'center', minHeight: 48 },
});
