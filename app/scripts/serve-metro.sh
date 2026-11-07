#!/usr/bin/env bash
# Expo bundler for phones on the tailnet (run by launchd; no terminal needed).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin"
TS_IP="${TS_IP:-100.99.26.117}"
export REACT_NATIVE_PACKAGER_HOSTNAME="$TS_IP" EXPO_PUBLIC_API_URL="http://$TS_IP:8787" CI=1
# Production bundle: far smoother on the phone. The proxy makes new builds reach Expo Go.
PUBLIC_PORT=8081 METRO_PORT=8082 node scripts/phone-proxy.cjs &
PROXY=$!
./node_modules/.bin/expo start --port 8082 --no-dev --minify </dev/null &
METRO=$!
trap 'kill $PROXY $METRO 2>/dev/null' EXIT TERM INT
wait $METRO
