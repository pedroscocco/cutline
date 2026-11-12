// Expo Go keeps the app alive in the background, so reopening it resumes the old
// JavaScript and never fetches a new build. On launch and on every return to the app,
// ask the bundler which build it serves; if it isn't this one, reload into it.
// Remove with the phone proxy once the app ships as a standalone APK.
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Updates from 'expo-updates';
import { useEffect } from 'react';
import { AppState } from 'react-native';

import { buildId } from './diagnostics';
import { trail } from './report/trail';

const URL = process.env.EXPO_PUBLIC_BUILD_URL;
const TRIED = 'cutline.reloadedFor';
const mine = `${buildId}@${process.env.EXPO_PUBLIC_BUILT_AT ?? ''}`;

async function check() {
  if (!URL || __DEV__) return;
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
