# ADR 0011: Standalone Android app with over-the-air updates from the Mac mini

- **Status:** Accepted
- **Date:** 2026-11-15

## Context

Until now the phone ran Cutline inside Expo Go, loading JavaScript from the Metro bundler
on the Mac mini. That meant keeping Metro running, reopening Expo Go after each change,
and a phone proxy to make Expo Go notice new builds. The owner wants a real app on the
phone that still picks up changes without being reinstalled.

## Decision

**A sideloaded release APK.** `app/scripts/build-apk.sh` runs `expo prebuild` and Gradle
on the Mac mini, then copies the APK to `engine/.cache/app-updates/cutline.apk`. Phones
download it from `/v1/app-updates/cutline.apk`. There is no EAS Build and no Play Store.
The APK is signed with a key kept on the Mac mini: `~/.cutline/android/cutline-release.jks`,
with its password in the Keychain (service `cutline-android-keystore`). If that key is lost,
riders must uninstall the app before they can install an update.

**Updates served from the engine.** The app uses `expo-updates` pointed at
`/v1/app-updates/manifest`, and the engine implements the Expo Updates protocol (v1). The
`publish_app_update` op runs `expo export` and stores the bundle and assets under
`engine/.cache/app-updates/<runtime>/`. The app checks for an update when it launches and
whenever it comes back to the front, and reloads into a new one (`src/freshness.ts`). We
did not use EAS Update because it needs an Expo account and puts our code on Expo's
servers. The phone needs the Mac mini anyway, so serving updates from it adds no new
dependency.

**Runtime version is a fingerprint** of the native code (`runtimeVersion.policy:
fingerprint`, tuned in `app/fingerprint.config.js`). An update only reaches APKs whose
native code matches it. Adding a native library, changing a plugin or upgrading Expo
changes the fingerprint, so those changes need a new APK. Until one is installed, phones
keep the last update that matches their APK.

**HTTPS through Tailscale.** `tailscale serve --bg --https=8788 http://127.0.0.1:8787`
publishes the engine at `https://pedros-mac-mini.tailda9556.ts.net:8788` with a MagicDNS
name and a real certificate, and only inside the tailnet. This is now the app's default
server, because release builds don't allow plain HTTP. The plain address
`http://100.99.26.117:8787` still works for Expo Go overrides and other local tools.
Requests that come through `tailscale serve` carry `Tailscale-User-Login`, so they count as
tailnet traffic under ADR 0004's access policy.

**Maps.** We keep `react-native-maps`: Google Maps on Android, Apple Maps on iOS (iOS
needs no key). Expo Go supplied its own Google key; the APK needs ours. A separate key,
"Cutline Android app", is restricted to Maps SDK for Android and to package
`com.pedroscocco.cutline` signed with the release or the debug certificate. It lives in
`app/.env.local` (`GOOGLE_MAPS_ANDROID_API_KEY`, gitignored) and is read by `app.config.ts`.
The server's Places key stays server-side. We also looked at `expo-maps`, which uses the
same native map engines. It doesn't run in Expo Go, and its API is still settling, so it
offers us nothing yet.

## Consequences

- To ship a JavaScript change: `cutline ops call publish_app_update --json '{"message": "..."}'`.
- To ship a native change: `app/scripts/build-apk.sh`, then install the APK on the phone
  again from the link.
- Metro and Expo Go keep working for development. The Metro service now passes the
  HTTPS server URL as well.
- iOS would need an Apple developer account to install; the same update server would
  serve it (`expo-platform: ios`).
