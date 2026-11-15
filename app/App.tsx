import { Roboto_400Regular, Roboto_500Medium, Roboto_700Bold } from '@expo-google-fonts/roboto';
import { useFonts } from 'expo-font';
import * as Haptics from 'expo-haptics';
import * as Location from 'expo-location';
import { StatusBar } from 'expo-status-bar';
import { useIsRestoring } from '@tanstack/react-query';
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Appearance, AppState, BackHandler, StyleSheet, useColorScheme, useWindowDimensions, View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import Animated, { FadeIn, FadeOut } from 'react-native-reanimated';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { captureScreen } from 'react-native-view-shot';

import type { Option, Place, PlanRequest } from './src/api';
import { persistOptions, queryClient, usePlan, useWhatsNew } from './src/query';
import { useLatestBuild } from './src/freshness';
import { asPlace, type Draft, type PlaceIcon, type SavedPlace, usePlaceEdits, useSavedPlaces } from './src/places';
import { type Capture, ReportSheet } from './src/report/ReportSheet';
import { trail, trailSnapshot } from './src/report/trail';
import { useShake } from './src/report/useShake';
import { Home } from './src/screens/Home';
import { PlaceEditor } from './src/screens/PlaceEditor';
import { PlanSheet } from './src/screens/PlanSheet';
import { Results } from './src/screens/Results';
import { WhatsNew } from './src/screens/WhatsNew';
import { Route } from './src/screens/Route';
import { Search } from './src/screens/Search';
import { SettingsScreen } from './src/screens/SettingsScreen';
import { useSettings } from './src/settings';
import { dark, dayLabel, light, localIso, short, ThemeContext, useT } from './src/theme';

type Screen = 'home' | 'search' | 'results' | 'route' | 'settings';
type Picking = 'to' | 'from' | 'place';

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

// GPS wobble shouldn't re-plan; a real move should.
const MOVED_M = 150;
function metres(a: { lat: number; lon: number }, b: { lat: number; lon: number }) {
  const x = (b.lon - a.lon) * Math.cos(((a.lat + b.lat) / 2) * Math.PI / 180) * 111320;
  const y = (b.lat - a.lat) * 110540;
  return Math.hypot(x, y);
}

function Main() {
  useLatestBuild();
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
  const saved = useSavedPlaces(settings.serverUrl);
  const places = useMemo(() => saved.data ?? [], [saved.data]);
  const edits = usePlaceEdits(settings.serverUrl);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [sheet, setSheet] = useState(false);
  const [report, setReport] = useState<Capture | null>(null);
  // What's new: opens by itself once per new entry, and from Settings any time.
  const news = useWhatsNew(settings.serverUrl);
  const [newsOpen, setNewsOpen] = useState(false);
  const latestNews = news.data?.latest ?? null;
  useEffect(() => {
    if (loaded && latestNews && latestNews !== settings.whatsNewSeen) { setNewsOpen(true); trail('whats_new_shown', latestNews); }
  }, [loaded, latestNews]); // eslint-disable-line react-hooks/exhaustive-deps
  const closeNews = () => { setNewsOpen(false); if (latestNews) update({ whatsNewSeen: latestNews }); };

  // Where the rider is now. A recent fix answers fast; a fresh one follows and wins if the
  // rider has moved. Runs at launch, on return to the app, on every new plan and on pull
  // to refresh, so "Here" never sticks at the place the app was opened.
  const hereRef = useRef<Place | null>(null);
  const finding = useRef<Promise<boolean> | null>(null);
  const place = useCallback((lat: number, lon: number) => {
    const old = hereRef.current;
    if (old && metres(old, { lat, lon }) < MOVED_M) return false;
    const p = { label: 'Current location', lat, lon };
    hereRef.current = p;
    setHere(p);
    // Only follow the rider if the start is their location, not a place they picked.
    setFrom((f) => (!f || f.label === 'Current location' ? p : f));
    if (old) trail('location_moved', `${Math.round(metres(old, p))} m`);
    return !!old;
  }, []);
  const locate = useCallback((): Promise<boolean> => {
    if (finding.current) return finding.current;
    const run = (async () => {
      setLocating(true);
      let moved = false;
      try {
        const { status } = await Location.requestForegroundPermissionsAsync();
        trail('location_permission', status);
        if (status !== 'granted') return false;
        const recent = await Location.getLastKnownPositionAsync({ maxAge: 60000 });
        if (recent) moved = place(recent.coords.latitude, recent.coords.longitude) || moved;
        // A fresh fix can hang without ever failing, which would leave a spinner forever.
        const fresh = await Promise.race([
          Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High }),
          new Promise<null>((resolve) => setTimeout(() => resolve(null), 15000)),
        ]);
        if (fresh) moved = place(fresh.coords.latitude, fresh.coords.longitude) || moved;
        else if (!recent) trail('location_failed', 'no position');
      } catch (e: any) {
        trail('location_failed', e?.message);
      } finally {
        setLocating(false);
        finding.current = null;
      }
      return moved;
    })();
    finding.current = run;
    return run;
  }, [place]);
  useEffect(() => {
    locate();
    const sub = AppState.addEventListener('change', (s) => { if (s === 'active') locate(); });
    return () => sub.remove();
  }, [locate]);

  // Light, dark or the phone's choice. Set app-wide so the map, keyboard and status bar follow.
  useEffect(() => {
    if (loaded) Appearance.setColorScheme(settings.appearance === 'system' ? 'auto' : settings.appearance);
  }, [loaded, settings.appearance]);

  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (newsOpen) { closeNews(); return true; }
      if (draft && screen !== 'search') { setDraft(null); return true; }
      if (sheet) { setSheet(false); return true; }
      if (stack.length > 1) { pop(); return true; }
      return false;
    });
    return () => sub.remove();
  }, [sheet, stack, pop, draft, screen, newsOpen]); // eslint-disable-line react-hooks/exhaustive-deps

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
    locate(); // the rider may have moved since the last plan
    update({ recents: [p, ...settings.recents.filter((r) => r.label !== p.label)].slice(0, 5) });
    setStack(['home', 'results']);
  };
  const pick = (p: Place) => {
    if (picking === 'to') go(p);
    else if (picking === 'from') { setFrom(p); pop(); }
    else { setDraft((d) => d && { ...d, place: p, name: d.name || short(p.label) }); pop(); }
  };
  const openSearch = (k: Picking) => { setPicking(k); push('search'); };

  const quick = useMemo(() => {
    const out: { place: Place; icon: SavedPlace['icon'] | 'my-location' | 'history' }[] = [];
    if (here && picking !== 'to') out.push({ place: here, icon: 'my-location' });
    if (picking !== 'place') places.forEach((p) => out.push({ place: asPlace(p), icon: p.icon }));
    settings.recents.forEach((r) => out.push({ place: r, icon: 'history' }));
    return out;
  }, [here, picking, places, settings.recents]);

  // Home and Work used to live on the phone. Move them to the server once.
  const legacy: Draft[] = [];
  if (settings.home) legacy.push({ name: 'Home', icon: 'home', place: settings.home });
  if (settings.work) legacy.push({ name: 'Work', icon: 'work', place: settings.work });
  const moving = legacy.length > 0 && saved.isSuccess;
  const migrated = useRef(false);
  useEffect(() => {
    if (!moving || migrated.current) return;
    migrated.current = true; // once per launch; on failure the old ones stay and it retries next launch
    const taken = new Set(places.map((p) => p.name.toLowerCase()));
    (async () => {
      for (const d of legacy) if (!taken.has(d.name.toLowerCase())) await edits.save.mutateAsync(d);
      update({ home: null, work: null });
      trail('places_moved', `${legacy.length}`);
    })().catch((e) => { trail('places_move_failed', e?.message); migrated.current = false; });
  }, [moving]); // eslint-disable-line react-hooks/exhaustive-deps

  // The editor first; its Where row opens the picker when the rider asks for it.
  const addPlace = () => setDraft({ name: '', icon: 'star', place: null });
  const editPlace = (p: SavedPlace) => setDraft({ id: p.id, name: p.name, icon: p.icon, place: { label: p.label, sub: p.sub ?? undefined, lat: p.lat, lon: p.lon } });
  const savePlace = () => draft && edits.save.mutate(draft, { onSuccess: () => { trail('place_saved', draft.icon); setDraft(null); } });
  const removePlace = () => draft?.id && edits.remove.mutate(draft.id, { onSuccess: () => { trail('place_removed'); setDraft(null); } });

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
        <Home settings={settings} saved={places} here={from} locating={locating} onSettings={() => push('settings')}
          onWhereTo={() => openSearch('to')} onPickFrom={() => openSearch('from')} onLater={() => setSheet(true)}
          onPlace={go} onAddPlace={addPlace} onEditPlace={editPlace} />
      </Layer>
      {stack.includes('results') && (
        // Stays visible under the route, so the route can fade in over it.
        <Layer on={screen === 'results' || screen === 'route'}>
          <Results title={`${from?.label === 'Current location' ? 'Here' : short(from?.label ?? 'Start')} to ${to ? (to.label === 'Current location' ? 'here' : short(to.label)) : ''}`} sub={sub} plan={plan} error={error}
            loading={loading || (locating && !from)} preference={settings.preference} onPreference={(p) => update({ preference: p })}
            onBack={pop} onTime={() => setSheet(true)} onRetry={async () => { if (!(await locate())) refresh(); }} nowM={nowForAxis} planningNow={when === null}
            onOpen={(o) => { setRoute(o); push('route'); }}
            trip={{
              from: from ? (from.label === 'Current location' ? 'Current location' : from.label) : 'Choose a start',
              to: to?.label ?? '', onPickFrom: () => openSearch('from'), onPickTo: () => openSearch('to'),
              onSwap: () => { if (!from || !to) return; trail('trip_swapped'); setFrom(to); setTo(from); },
            }} />
        </Layer>
      )}
      {stack.includes('route') && route && from && to && (
        <Animated.View entering={FadeIn.duration(220)} exiting={FadeOut.duration(160)} style={StyleSheet.absoluteFill}>
          <Layer on={screen === 'route'}><Route option={route} from={from} to={to} rideApp={settings.rideApp} onBack={pop} /></Layer>
        </Animated.View>
      )}
      {stack.includes('search') && (
        <Layer on={screen === 'search'}>
          <Search title={picking === 'to' ? 'Where to?' : picking === 'from' ? 'Start from' : 'Find the place'} serverUrl={settings.serverUrl}
            quick={quick} onPick={pick} onBack={pop} />
        </Layer>
      )}
      {stack.includes('settings') && (
        <Layer on={screen === 'settings'}><SettingsScreen settings={settings} update={update} saved={places} onAddPlace={addPlace} onEditPlace={editPlace} onBack={pop}
          onWhatsNew={news.data?.entries.length ? () => setNewsOpen(true) : undefined} /></Layer>
      )}
      {sheet && (
        <PlanSheet value={when} serverUrl={settings.serverUrl} onClose={() => setSheet(false)}
          onPick={(d) => { setWhen(d); setSheet(false); if (screen === 'home') openSearch('to'); }} />
      )}
      {draft && screen !== 'search' && (
        <PlaceEditor draft={draft} busy={edits.save.isPending || edits.remove.isPending}
          error={(edits.save.error ?? edits.remove.error)?.message ?? null} onChange={setDraft}
          onPickLocation={() => openSearch('place')} onSave={savePlace} onDelete={draft.id ? removePlace : undefined}
          onClose={() => { edits.save.reset(); edits.remove.reset(); setDraft(null); }} />
      )}
      {newsOpen && !!news.data?.entries.length && <WhatsNew entries={news.data.entries} serverUrl={settings.serverUrl} onClose={closeNews} />}
      </View>
      {report && <ReportSheet capture={report} serverUrl={settings.serverUrl} onClose={closeReport} />}
    </View>
  );
}
