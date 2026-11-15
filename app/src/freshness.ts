// Keep the phone on the newest JavaScript, on launch and on every return to the app.
// Standalone APK: ask the Mac mini for an over-the-air update (ADR 0011), download it
// and reload into it. Expo Go keeps the app alive in the background and never fetches a
// new build itself, so there we ask the bundler which build it serves instead.
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Updates from 'expo-updates';
import { useEffect } from 'react';
import { AppState } from 'react-native';

import { buildId } from './diagnostics';
import { trail } from './report/trail';

const URL = process.env.EXPO_PUBLIC_BUILD_URL;
const TRIED = 'cutline.reloadedFor';
const mine = `${buildId}@${process.env.EXPO_PUBLIC_BUILT_AT ?? ''}`;

async function checkStandalone() {
  try {
    const found = await Updates.checkForUpdateAsync();
    if (!found.isAvailable) return;
    const got = await Updates.fetchUpdateAsync();
    const id = got.manifest && 'id' in got.manifest ? String(got.manifest.id) : 'new';
    // One try per update, so a failed reload can't loop.
    if (!got.isNew || (await AsyncStorage.getItem(TRIED)) === id) return;
    await AsyncStorage.setItem(TRIED, id);
    trail('reload_for_update', `${buildId} -> ${id}`);
    await Updates.reloadAsync();
  } catch {
    // Off the tailnet or nothing published: keep running what we have.
  }
}

async function check() {
  if (__DEV__) return;
  // Only the Expo Go bundler sets URL; a standalone build has none.
  if (!URL) return Updates.isEnabled ? checkStandalone() : undefined;
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 4000);
  try {
    const r = await fetch(URL, { signal: ctl.signal, cache: 'no-store' });
    const { build, built_at } = await r.json();
    const served = `${build}@${built_at ?? ''}`;
    if (served === mine) return;
    // One try per served build, so a reload that lands on a cached copy can't loop.
    if ((await AsyncStorage.getItem(TRIED)) === served) return;
    await AsyncStorage.setItem(TRIED, served);
    trail('reload_for_update', `${buildId} -> ${build}`);
    await Updates.reloadAsync();
  } catch {
    // Off the tailnet or the bundler is restarting: keep running what we have.
  } finally {
    clearTimeout(timer);
  }
}

export function useLatestBuild() {
  useEffect(() => {
    check();
    const sub = AppState.addEventListener('change', (s) => { if (s === 'active') check(); });
    return () => sub.remove();
  }, []);
}
