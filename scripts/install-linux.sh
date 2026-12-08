#!/usr/bin/env bash
# MagicTracker installer for Linux (X11 and Wayland). Run from anywhere: bash scripts/install-linux.sh
set -e
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESK="$HERE/../desktop"
PORT=8765

echo "== MagicTracker setup (Linux) =="
if ! command -v python3 >/dev/null; then
  echo "python3 is missing. Install it first (Debian/Ubuntu: sudo apt install python3 python3-venv python3-tk)."; exit 1
fi
python3 - <<'PY' || { echo "Python 3.10 or newer is required."; exit 1; }
import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)
PY
if ! python3 -c "import venv, ensurepip" 2>/dev/null; then
  echo "python3-venv is missing. Debian/Ubuntu: sudo apt install python3-venv"; exit 1
fi
if ! python3 -c "import tkinter" 2>/dev/null; then
  echo "NOTE: tkinter is missing, so the window will not open (the headless mode still works)."
  echo "      Debian/Ubuntu: sudo apt install python3-tk   Fedora: sudo dnf install python3-tkinter   Arch: sudo pacman -S tk"
fi

echo "-- Creating virtual environment and installing packages"
python3 -m venv "$DESK/.venv"
"$DESK/.venv/bin/python" -m pip install --quiet --upgrade pip
"$DESK/.venv/bin/python" -m pip install --quiet -r "$DESK/requirements.txt"

echo "-- Allowing MagicTracker to create a virtual mouse and keyboard (needs sudo, once)"
RULE='KERNEL=="uinput", MODE="0660", GROUP="input", OPTIONS+="static_node=uinput"'
sudo sh -c "echo '$RULE' > /etc/udev/rules.d/99-airtrack-uinput.rules"
sudo sh -c "echo uinput > /etc/modules-load.d/airtrack-uinput.conf"
sudo modprobe uinput || true
sudo udevadm control --reload-rules && sudo udevadm trigger || true
if ! id -nG "$USER" | tr ' ' '\n' | grep -qx input; then
  sudo usermod -aG input "$USER"
  NEED_RELOGIN=1
fi

echo "-- Firewall: allowing TCP $PORT on the local network"
if command -v ufw >/dev/null && sudo ufw status 2>/dev/null | grep -q "Status: active"; then
  sudo ufw allow from 192.168.0.0/16 to any port $PORT proto tcp || true
  sudo ufw allow from 172.16.0.0/12 to any port $PORT proto tcp || true
  sudo ufw allow from 10.0.0.0/8 to any port $PORT proto tcp || true
elif command -v firewall-cmd >/dev/null && sudo firewall-cmd --state >/dev/null 2>&1; then
  sudo firewall-cmd --permanent --add-port=$PORT/tcp || true
  sudo firewall-cmd --reload || true
else
  echo "   (no active ufw/firewalld found, nothing to do)"
fi

chmod +x "$HERE/launch.sh" 2>/dev/null || true
echo
echo "Done. Start MagicTracker with:  bash scripts/launch.sh"
if [ -n "$NEED_RELOGIN" ]; then
  echo "IMPORTANT: you were added to the 'input' group. Log out and back in once before the first launch."
fi
