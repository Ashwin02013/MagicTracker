#!/usr/bin/env bash
# MagicTracker installer for macOS. Run from anywhere: bash scripts/install-macos.sh
set -e
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESK="$HERE/../desktop"

echo "== MagicTracker setup (macOS) =="
if ! command -v python3 >/dev/null; then
  echo "python3 is missing. Install it from https://www.python.org/downloads/ (includes the window toolkit),"
  echo "or run: xcode-select --install   or   brew install python python-tk"; exit 1
fi
python3 - <<'PY' || { echo "Python 3.10 or newer is required (https://www.python.org/downloads/)."; exit 1; }
import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)
PY
if ! python3 -c "import tkinter" 2>/dev/null; then
  echo "NOTE: tkinter is missing, so the window will not open. Homebrew: brew install python-tk"
  echo "      (or install Python from python.org). Headless mode still works: scripts/launch.sh --no-gui"
fi

echo "-- Creating virtual environment and installing packages"
python3 -m venv "$DESK/.venv"
"$DESK/.venv/bin/python" -m pip install --quiet --upgrade pip
"$DESK/.venv/bin/python" -m pip install --quiet -r "$DESK/requirements.txt"
chmod +x "$HERE/launch.sh" 2>/dev/null || true

echo
echo "Done. Start MagicTracker with:  bash scripts/launch.sh"
echo
echo "First launch: macOS asks for permissions. Allow both:"
echo "  1. System Settings > Privacy & Security > Accessibility: turn ON your Terminal (or Python)."
echo "     Without it the mouse and keyboard cannot be controlled."
echo "  2. 'Do you want Python to accept incoming network connections?': click Allow."
echo "After turning Accessibility on, quit MagicTracker and start it again."
