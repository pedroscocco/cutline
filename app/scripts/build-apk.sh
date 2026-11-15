#!/usr/bin/env bash
# Build the standalone Android APK and put it where phones download it (ADR 0011):
#   https://pedros-mac-mini.tailda9556.ts.net:8788/v1/app-updates/cutline.apk
#
# Needed only when the native code changes (the runtime version moves); everything
# else ships over the air with `cutline ops call publish_app_update`.
#
# Signing key: ~/.cutline/android/cutline-release.jks, password in the Keychain
# (service cutline-android-keystore). Losing it means riders must uninstall to update.
# Maps key: GOOGLE_MAPS_ANDROID_API_KEY in app/.env.local.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:/opt/homebrew/opt/openjdk@17/bin:/opt/homebrew/bin:/usr/bin:/bin"
export JAVA_HOME="${JAVA_HOME:-/opt/homebrew/opt/openjdk@17}"
export ANDROID_HOME="${ANDROID_HOME:-/opt/homebrew/share/android-commandlinetools}"
export GIT_CONFIG_GLOBAL=/dev/null CI=1

KEYSTORE="$HOME/.cutline/android/cutline-release.jks"
PW="$(security find-generic-password -a "$USER" -s cutline-android-keystore -w)"
grep -q '^GOOGLE_MAPS_ANDROID_API_KEY=.' .env.local || { echo "GOOGLE_MAPS_ANDROID_API_KEY missing from app/.env.local" >&2; exit 1; }

BUILD_ID="$(git rev-parse --short HEAD)"
[ -n "$(git status --porcelain -- .)" ] && BUILD_ID="$BUILD_ID-local"
BUILT_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
export EXPO_PUBLIC_BUILD_ID="$BUILD_ID" EXPO_PUBLIC_BUILT_AT="$BUILT_AT"
RUNTIME="$(node node_modules/expo-updates/bin/cli.js runtimeversion:resolve --platform android | python3 -c 'import json,sys; print(json.load(sys.stdin)["runtimeVersion"])')"

npx expo prebuild --platform android --clean --no-install
(cd android && ./gradlew --no-daemon -q assembleRelease \
  -Pandroid.injected.signing.store.file="$KEYSTORE" \
  -Pandroid.injected.signing.store.password="$PW" \
  -Pandroid.injected.signing.key.alias=cutline \
  -Pandroid.injected.signing.key.password="$PW")

OUT=../engine/.cache/app-updates
mkdir -p "$OUT"
cp android/app/build/outputs/apk/release/app-release.apk "$OUT/cutline.apk"
printf '{"runtime": "%s", "build": "%s", "built_at": "%s", "size_mb": %s}\n' "$RUNTIME" "$BUILD_ID" "$BUILT_AT" \
  "$(du -m "$OUT/cutline.apk" | cut -f1)" > "$OUT/apk.json"
echo "APK $BUILD_ID (runtime ${RUNTIME:0:12}) -> engine/.cache/app-updates/cutline.apk"
