#!/usr/bin/env bash
# Run GraphHopper, the Cutline API and the Expo bundler as login services on this Mac.
# Remove with: engine/scripts/install-launchd.sh uninstall
set -euo pipefail
ENGINE="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(cd "$ENGINE/.." && pwd)"
LA="$HOME/Library/LaunchAgents"
mkdir -p "$LA" "$ENGINE/.cache/logs"
names=(com.cutline.graphhopper com.cutline.api com.cutline.metro)
cmds=("$ENGINE/graphhopper/run.sh" "$ENGINE/scripts/serve-api.sh" "$REPO/app/scripts/serve-metro.sh")
dirs=("$ENGINE" "$ENGINE" "$REPO/app")
for i in 0 1 2; do
  launchctl bootout "gui/$(id -u)/${names[$i]}" 2>/dev/null || true
  rm -f "$LA/${names[$i]}.plist"
done
[ "${1:-}" = "uninstall" ] && { echo "Removed Cutline launch agents."; exit 0; }
for i in 0 1 2; do
  cat > "$LA/${names[$i]}.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>${names[$i]}</string>
  <key>ProgramArguments</key><array><string>${cmds[$i]}</string></array>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/opt/openjdk@17/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin</string></dict>
  <key>WorkingDirectory</key><string>${dirs[$i]}</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$ENGINE/.cache/logs/${names[$i]}.log</string>
  <key>StandardErrorPath</key><string>$ENGINE/.cache/logs/${names[$i]}.log</string>
</dict></plist>
PLIST
  launchctl bootstrap "gui/$(id -u)" "$LA/${names[$i]}.plist"
done
echo "Installed. Logs: $ENGINE/.cache/logs/"
