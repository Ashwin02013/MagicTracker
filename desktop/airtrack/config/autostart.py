"""Start-at-login for Windows (Run registry key), macOS (LaunchAgent) and Linux (XDG autostart)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "MagicTracker"
MAC_LABEL = "com.airtrack.companion"

_ROOT = Path(__file__).resolve().parents[2]  # the desktop/ folder


def supported() -> bool:
    return sys.platform == "win32" or sys.platform == "darwin" or sys.platform.startswith("linux")


def label() -> str:
    if sys.platform == "win32":
        return "Start with Windows"
    if sys.platform == "darwin":
        return "Start at login"
    return "Start at login"


def _frozen() -> bool:
    """True when running as the packaged MagicTracker.exe (PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def _command() -> str:
    if _frozen():
        return f'"{sys.executable}" --minimized'
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    interpreter = pythonw if pythonw.exists() else exe
    launcher = _ROOT / "run_airtrack.pyw"
    return f'"{interpreter}" "{launcher}" --minimized'


def _argv() -> list:
    if _frozen():
        return [sys.executable, "--minimized"]
    return [sys.executable, "-m", "airtrack", "--minimized"]


def mac_plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{MAC_LABEL}.plist"


def linux_desktop_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "autostart" / "airtrack.desktop"


def mac_plist_text() -> str:
    from xml.sax.saxutils import escape

    args = "".join(f"    <string>{escape(a)}</string>\n" for a in _argv())
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0"><dict>\n'
        f"  <key>Label</key><string>{MAC_LABEL}</string>\n"
        f"  <key>ProgramArguments</key><array>\n{args}  </array>\n"
        f"  <key>WorkingDirectory</key><string>{escape(str(_ROOT))}</string>\n"
        "  <key>RunAtLoad</key><true/>\n"
        "</dict></plist>\n"
    )


def linux_desktop_text() -> str:
    cmd = " ".join('"' + a.replace('"', '\\"') + '"' for a in _argv())
    return (
        "[Desktop Entry]\nType=Application\nName=MagicTracker\nComment=Phone as a wireless trackpad\n"
        f"Path={_ROOT}\nExec={cmd}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n"
    )


def is_enabled() -> bool:
    if sys.platform == "win32":
        import winreg  # type: ignore

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, VALUE_NAME)
                return True
        except OSError:
            return False
    if sys.platform == "darwin":
        return mac_plist_path().exists()
    if sys.platform.startswith("linux"):
        return linux_desktop_path().exists()
    return False


def set_enabled(enabled: bool) -> None:
    if not supported():
        raise OSError("Start at login is not available on this system")
    if sys.platform == "win32":
        import winreg  # type: ignore

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, _command())
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
        return
    path, text = (mac_plist_path(), mac_plist_text()) if sys.platform == "darwin" else (linux_desktop_path(), linux_desktop_text())
    if enabled:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    else:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
