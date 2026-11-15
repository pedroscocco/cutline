// app.json plus what depends on the machine building the app (ADR 0011).
// GOOGLE_MAPS_ANDROID_API_KEY comes from app/.env.local (gitignored). The key is
// restricted to this app's package and signing certificates, so it can ship in the APK.
import type { ConfigContext, ExpoConfig } from 'expo/config';

// The Mac mini over Tailscale HTTPS (MagicDNS). Phones need to be on the tailnet.
export const SERVER = process.env.EXPO_PUBLIC_API_URL ?? 'https://pedros-mac-mini.tailda9556.ts.net:8788';

export default ({ config }: ConfigContext): ExpoConfig => ({
  ...(config as ExpoConfig),
  // A fingerprint of the native code: an over-the-air update only reaches APKs it can run on.
  runtimeVersion: { policy: 'fingerprint' },
  updates: {
    url: `${SERVER}/v1/app-updates/manifest`,
    // Launch straight away with what's on the phone; a new update downloads in the
    // background and applies on the next launch (or when the app comes back to the front).
    checkAutomatically: 'ON_LOAD',
    fallbackToCacheTimeout: 0,
  },
  android: {
    ...config.android,
    config: { ...config.android?.config, googleMaps: { apiKey: process.env.GOOGLE_MAPS_ANDROID_API_KEY } },
  },
});
