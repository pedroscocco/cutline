import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useState } from 'react';

import type { Place, Preference } from './api';

export type RideApp = 'citymapper' | 'google';
export const RIDE_APPS: Record<RideApp, string> = { citymapper: 'Citymapper', google: 'Google Maps' };

export interface Settings {
  serverUrl: string;
  pace: number; // 1.0 = router default, 1.2 = 20% slower
  maxCycleMin: number | null;
  bike: 'conventional' | 'ebike';
  preference: Preference;
  appearance: 'system' | 'light' | 'dark';
  rideApp: RideApp;
  // Legacy: Home and Work before saved places moved to the server. Migrated, then cleared.
  home: Place | null;
  work: Place | null;
  recents: Place[];
  /** The newest What's new entry the rider has closed. */
  whatsNewSeen: string | null;
}

// Mac mini on the tailnet, over Tailscale HTTPS. Override in Settings (e.g. http://10.0.2.2:8787
// in the emulator under Expo Go; release builds only allow HTTPS).
export const DEFAULT_SERVER = process.env.EXPO_PUBLIC_API_URL ?? 'https://pedros-mac-mini.tailda9556.ts.net:8788';

const DEFAULTS: Settings = {
  serverUrl: DEFAULT_SERVER,
  pace: 1.0,
  maxCycleMin: null,
  bike: 'conventional',
  preference: 'least_cycling',
  appearance: 'system',
  rideApp: 'citymapper',
  home: null,
  work: null,
  recents: [],
  whatsNewSeen: null,
};

const KEY = 'cutline.settings.v2';

export function useSettings() {
  const [settings, setSettings] = useState<Settings>(DEFAULTS);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    AsyncStorage.getItem(KEY)
      .then((raw) => raw && setSettings({ ...DEFAULTS, ...JSON.parse(raw) }))
      .finally(() => setLoaded(true));
  }, []);

  const update = (patch: Partial<Settings>) => {
    setSettings((prev) => {
      const next = { ...prev, ...patch };
      // Only persist the server URL if the user changed it from the build default.
      const { serverUrl, ...rest } = next;
      AsyncStorage.setItem(KEY, JSON.stringify(serverUrl === DEFAULT_SERVER ? rest : next));
      return next;
    });
  };

  return { settings, update, loaded };
}
