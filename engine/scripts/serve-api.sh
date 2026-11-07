#!/usr/bin/env bash
# Cutline API on :8787 (all interfaces: localhost, LAN, Tailscale).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
exec uv run uvicorn cutline.api:app --host 0.0.0.0 --port 8787
