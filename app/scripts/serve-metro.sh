#!/usr/bin/env bash
# Expo bundler for phones on the tailnet (run by launchd; no terminal needed).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin"
TS_IP="${TS_IP:-100.99.26.117}"
# Which build the phone is running, shown in Settings and sent with reports.
# The commit, marked -local if the app has uncommitted changes, and when this bundler started.
# launchd jobs may not read ~/.gitconfig (macOS privacy), which makes git abort, so skip it.
export GIT_CONFIG_GLOBAL=/dev/null
BUILD_ID="$(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
[ -n "$(git status --porcelain -- . 2>/dev/null)" ] && BUILD_ID="$BUILD_ID-local"
export EXPO_PUBLIC_BUILD_ID="$BUILD_ID" EXPO_PUBLIC_BUILT_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
# Where the app asks whether a newer build is being served (see phone-proxy.cjs).
export EXPO_PUBLIC_BUILD_URL="http://${TS_IP:-100.99.26.117}:8081/cutline-build"
export REACT_NATIVE_PACKAGER_HOSTNAME="$TS_IP" EXPO_PUBLIC_API_URL="${EXPO_PUBLIC_API_URL:-https://pedros-mac-mini.tailda9556.ts.net:8788}" CI=1
# Production bundle: far smoother on the phone. The proxy makes new builds reach Expo Go.
PUBLIC_PORT=8081 METRO_PORT=8082 node scripts/phone-proxy.cjs &
PROXY=$!
./node_modules/.bin/expo start --port 8082 --no-dev --minify </dev/null &
METRO=$!
trap 'kill $PROXY $METRO 2>/dev/null' EXIT TERM INT
wait $METRO
