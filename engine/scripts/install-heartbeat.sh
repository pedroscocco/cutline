#!/usr/bin/env bash
# Check the in-app reports inbox every 5 minutes and ping the agent when something is new.
# Needs CUTLINE_REPORTS_WEBHOOK in engine/.env.local. Remove with: install-heartbeat.sh uninstall
set -euo pipefail
ENGINE="$(cd "$(dirname "$0")/.." && pwd)"
NAME=com.cutline.report-heartbeat
PLIST="$HOME/Library/LaunchAgents/$NAME.plist"
mkdir -p "$(dirname "$PLIST")" "$ENGINE/.cache/logs"
launchctl bootout "gui/$(id -u)/$NAME" 2>/dev/null || true
rm -f "$PLIST"
[ "${1:-}" = "uninstall" ] && { echo "Removed the report heartbeat."; exit 0; }
cat > "$PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$NAME</string>
  <key>ProgramArguments</key><array><string>$ENGINE/scripts/report-heartbeat.py</string></array>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/bin:/bin</string></dict>
  <key>WorkingDirectory</key><string>$ENGINE</string>
  <key>StartInterval</key><integer>300</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$ENGINE/.cache/logs/$NAME.log</string>
  <key>StandardErrorPath</key><string>$ENGINE/.cache/logs/$NAME.log</string>
</dict></plist>
PLIST
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Installed. Log: $ENGINE/.cache/logs/$NAME.log"
