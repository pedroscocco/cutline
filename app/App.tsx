import { Roboto_400Regular, Roboto_500Medium, Roboto_700Bold } from '@expo-google-fonts/roboto';
import { useFonts } from 'expo-font';
import * as Haptics from 'expo-haptics';
import * as Location from 'expo-location';
import { StatusBar } from 'expo-status-bar';
import { useIsRestoring } from '@tanstack/react-query';
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react';
import { BackHandler, StyleSheet, useColorScheme, useWindowDimensions, View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { captureScreen } from 'react-native-view-shot';

import type { Option, Place, PlanRequest } from './src/api';
import { persistOptions, queryClient, usePlan } from './src/query';
import { type Capture, ReportSheet } from './src/report/ReportSheet';
import { trail, trailSnapshot } from './src/report/trail';
import { useShake } from './src/report/useShake';
import { Home } from './src/screens/Home';
import { PlanSheet } from './src/screens/PlanSheet';
import { Results } from './src/screens/Results';
import { Route } from './src/screens/Route';
import { Search } from './src/screens/Search';
import { SettingsScreen } from './src/screens/SettingsScreen';
import { useSettings } from './src/settings';
import { dark, dayLabel, light, localIso, short, ThemeContext, useT } from './src/theme';

type Screen = 'home' | 'search' | 'results' | 'route' | 'settings';
type Picking = 'to' | 'from' | 'home' | 'work';

export default function App() {
  const scheme = useColorScheme();
  const palette = scheme === 'dark' ? dark : light;
  const [fonts] = useFonts({
    Roboto_400Regular, Roboto_500Medium, Roboto_700Bold,
    'ArchivoCondensed-ExtraBold': require('./assets/fonts/ArchivoCondensed-ExtraBold.ttf'),
    'ArchivoCondensed-Bold': require('./assets/fonts/ArchivoCondensed-Bold.ttf'),
  });
  return (
    <GestureHandlerRootView style={{ flex: 1, backgroundColor: palette.ground }}>
      <SafeAreaProvider>
        <PersistQueryClientProvider client={queryClient} persistOptions={persistOptions}>
          <ThemeContext.Provider value={palette}>
            <StatusBar style={scheme === 'dark' ? 'light' : 'dark'} />
            <View style={{ flex: 1, backgroundColor: palette.ground }}>{fonts && <Main />}</View>
          </ThemeContext.Provider>
        </PersistQueryClientProvider>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}

// Screens under the top one stay mounted, so going back is instant and keeps its
// scroll position instead of rebuilding the page.
function Layer({ on, children }: { on: boolean; children: ReactNode }) {
  const t = useT();
  return <View style={[StyleSheet.absoluteFill, { backgroundColor: t.ground, display: on ? 'flex' : 'none' }]}>{children}</View>;
}

function Main() {
  const { settings, update, loaded } = useSettings();
  const size = useWindowDimensions();
  const [stack, setStack] = useState<Screen[]>(['home']);
  const screen = stack[stack.length - 1];
  const push = (s: Screen) => setStack((st) => [...st, s]);
  const pop = useCallback(() => setStack((st) => (st.length > 1 ? st.slice(0, -1) : st)), []);

  const restoring = useIsRestoring();
  const [here, setHere] = useState<Place | null>(null);
  const [locating, setLocating] = useState(true);
  const [from, setFrom] = useState<Place | null>(null);
  const [to, setTo] = useState<Place | null>(null);
  const [when, setWhen] = useState<Date | null>(null);
  const [route, setRoute] = useState<Option | null>(null);
  const [picking, setPicking] = useState<Picking>('to');
  const [sheet, setSheet] = useState(false);
  const [report, setReport] = useState<Capture | null>(null);

  const locate = useCallback(async () => {
    setLocating(true);
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      trail('location_permission', status);
      if (status !== 'granted') return;
      const pos = (await Location.getLastKnownPositionAsync({ maxAge: 600000 }))
        ?? (await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }));
      if (!pos) { trail('location_failed', 'no position'); return; }
      const p = { label: 'Current location', lat: pos.coords.latitude, lon: pos.coords.longitude };
      setHere(p);
      setFrom((f) => f ?? p);
    } catch (e: any) {
      trail('location_failed', e?.message);
    } finally {
      setLocating(false);
    }
  }, []);
  useEffect(() => { locate(); }, [locate]);

  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (sheet) { setSheet(false); return true; }
      if (stack.length > 1) { pop(); return true; }
      return false;
    });
    return () => sub.remove();
  }, [sheet, stack, pop]);

  const req = useMemo<PlanRequest | null>(() => (to && from && loaded ? {
    from, to, depart_at: when ? localIso(when) : null, preference: settings.preference,
    max_cycle_min: settings.maxCycleMin, pace: settings.pace, bike: settings.bike,
  } : null), [from, to, when, loaded, settings.preference, settings.maxCycleMin, settings.pace, settings.bike]);
  const { plan, loading, error: planError, refresh } = usePlan(settings.serverUrl, req);
  const error = to && loaded && !from && !locating
    ? 'Still finding your location. Allow location access, or go back and tap the start to choose one.'
    : planError;

  useEffect(() => { trail('screen', screen); }, [screen]);
  useEffect(() => { trail(sheet ? 'plan_sheet_open' : 'plan_sheet_closed'); }, [sheet]);
  useEffect(() => { trail('preference', settings.preference); }, [settings.preference]);
  useEffect(() => { if (error) trail('error', error); }, [error]);
  const planDone = !!plan?.progress?.done;
  const optionCount = plan?.options.length;
  useEffect(() => { if (planDone) trail('plan_done', `${optionCount} options`); }, [planDone, optionCount]);

  const go = (p: Place) => {
    trail('destination', p.type);
    setTo(p);
    if (planError) refresh(); // asking again after a failure must try again
    if (!from) locate();
    update({ recents: [p, ...settings.recents.filter((r) => r.label !== p.label)].slice(0, 5) });
    setStack(['home', 'results']);
  };
  const pick = (p: Place) => {
    if (picking === 'to') go(p);
    else if (picking === 'from') { setFrom(p); pop(); }
    else { update({ [picking]: p }); pop(); }
  };
  const openSearch = (k: Picking) => { setPicking(k); push('search'); };

  const quick = useMemo(() => {
    const out: { place: Place; icon: 'my-location' | 'home' | 'work' | 'history' }[] = [];
    if (here && picking !== 'to') out.push({ place: here, icon: 'my-location' });
    if (settings.home) out.push({ place: settings.home, icon: 'home' });
    if (settings.work) out.push({ place: settings.work, icon: 'work' });
    settings.recents.forEach((r) => out.push({ place: r, icon: 'history' }));
    return out;
  }, [here, picking, settings.home, settings.work, settings.recents]);

  // The moment the rider is asking about: drawn as the start of the wait rail.
  const nowForAxis = useMemo(() => {
    const d = when ?? new Date();
    return d.getHours() * 60 + d.getMinutes();
  }, [when, plan?.progress?.job_id]);
  const sub = when ? `${dayLabel(when)}, ${localIso(when).slice(11)}` : `${dayLabel(new Date())}, now`;

  // Shake, or tap with three fingers, to report what's on screen. The screenshot comes
  // first, before anything of ours covers it.
  const closeReport = useCallback(() => setReport(null), []);
  const startReport = async () => {
    if (report) return;
    const at = new Date().toISOString();
    const actions = trailSnapshot();
    const image = await captureScreen({ format: 'jpg', quality: 0.7, result: 'base64', handleGLSurfaceViewOnAndroid: true }).catch(() => null);
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium).catch(() => {});
    setReport({ image, at, screen: sheet ? 'plan sheet' : screen, actions });
  };
  useShake(startReport, !report);

  // Paint Home once, complete, rather than filling it in piece by piece.
  if (!loaded || restoring) return null;

  return (
    <View style={{ flex: 1 }} onTouchStart={(e) => {
      const { pageX, pageY, touches } = e.nativeEvent;
      trail('touch', `${Math.round((pageX / size.width) * 100)}%,${Math.round((pageY / size.height) * 100)}%`);
      if (touches.length >= 3) startReport();
    }}>
      <View style={StyleSheet.absoluteFill} importantForAccessibility={report ? 'no-hide-descendants' : 'auto'} accessibilityElementsHidden={!!report}>
      <Layer on={screen === 'home'}>
        <Home settings={settings} here={from} locating={locating} onSettings={() => push('settings')}
          onWhereTo={() => openSearch('to')} onPickFrom={() => openSearch('from')} onLater={() => setSheet(true)}
          onPlace={go} onSave={openSearch} onClear={(k) => update({ [k]: null })} />
      </Layer>
      {stack.includes('results') && (
        <Layer on={screen === 'results'}>
          <Results title={`${from?.label === 'Current location' ? 'Here' : short(from?.label ?? 'Start')} to ${to ? short(to.label) : ''}`} sub={sub} plan={plan} error={error}
            loading={loading || (locating && !from)} preference={settings.preference} onPreference={(p) => update({ preference: p })}
            onBack={pop} onTime={() => setSheet(true)} onRetry={from ? refresh : locate} nowM={nowForAxis}
            onOpen={(o) => { setRoute(o); push('route'); }} />
        </Layer>
      )}
      {stack.includes('route') && route && from && to && (
        <Layer on={screen === 'route'}><Route option={route} from={from} to={to} onBack={pop} /></Layer>
      )}
      {stack.includes('search') && (
        <Layer on={screen === 'search'}>
          <Search title={picking === 'to' ? 'Where to?' : picking === 'from' ? 'Start from' : `Set ${picking}`} serverUrl={settings.serverUrl}
            quick={quick} onPick={pick} onBack={pop} />
        </Layer>
      )}
      {stack.includes('settings') && (
        <Layer on={screen === 'settings'}><SettingsScreen settings={settings} update={update} onBack={pop} /></Layer>
      )}
      {sheet && (
        <PlanSheet value={when} serverUrl={settings.serverUrl} onClose={() => setSheet(false)}
          onPick={(d) => { setWhen(d); setSheet(false); if (screen === 'home') openSearch('to'); }} />
      )}
      </View>
      {report && <ReportSheet capture={report} serverUrl={settings.serverUrl} onClose={closeReport} />}
    </View>
  );
}
