#!/usr/bin/env bash
# Serve the app to Expo Go on your phone over Tailscale (works away from home).
# Open Expo Go on the phone and scan the QR code, or enter exp://<tailscale-ip>:8081
set -euo pipefail
cd "$(dirname "$0")/.."
TS_IP="${TS_IP:-$(tailscale ip -4 2>/dev/null | head -1)}"
export REACT_NATIVE_PACKAGER_HOSTNAME="$TS_IP"
export EXPO_PUBLIC_API_URL="${EXPO_PUBLIC_API_URL:-http://$TS_IP:8787}"
echo "Expo Go URL: exp://$TS_IP:8081   API: $EXPO_PUBLIC_API_URL"
exec npx expo start --port 8081
