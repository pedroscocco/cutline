#!/usr/bin/env bash
# Screenshot an HTML file with headless Chrome.
# usage: design/tools/shot.sh <file.html> <out.png> [width] [height]
set -euo pipefail
in="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
w="${3:-1600}"; h="${4:-1100}"
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --hide-scrollbars \
  --force-device-scale-factor=2 --window-size="$w,$h" --virtual-time-budget=3000 \
  --screenshot="$2" "file://$in" >/dev/null 2>&1
echo "$2"
