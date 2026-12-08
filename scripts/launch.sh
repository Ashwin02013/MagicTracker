#!/usr/bin/env bash
# Start MagicTracker on macOS / Linux. Extra options are passed on, e.g. --no-gui or --port 8800
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESK="$HERE/../desktop"
if [ ! -x "$DESK/.venv/bin/python" ]; then
  echo "Not installed yet. Run scripts/install-linux.sh (Linux) or scripts/install-macos.sh (macOS) first."; exit 1
fi
cd "$DESK"
exec "$DESK/.venv/bin/python" -m airtrack "$@"
