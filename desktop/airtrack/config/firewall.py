"""Windows Firewall rule so a phone can reach MagicTracker on Wi-Fi, a phone hotspot or USB tethering.

Windows usually labels a phone-hotspot / USB-tethering network "Public", and the firewall then blocks
incoming connections there. We allow this one TCP port from the local subnet only, on every profile.
Needs one administrator (UAC) approval.
"""
from __future__ import annotations

import subprocess
import sys
from typing import List

RULE = "MagicTracker"


def supported() -> bool:
    return sys.platform == "win32"


def _run(args: List[str]) -> subprocess.CompletedProcess:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(args, capture_output=True, text=True, timeout=10, creationflags=flags)


def is_open(port: int) -> bool:
    """True if our allow rule exists for this port on all profiles (private AND public)."""
    if not supported():
        return True
    try:
        r = _run(["netsh", "advfirewall", "firewall", "show", "rule", f"name={RULE}"])
    except Exception:
        return True  # can't tell: don't nag
    out = r.stdout or ""
    return r.returncode == 0 and str(port) in out and "Public" in out


def command_line(port: int, program: str = "") -> str:
    """The cmd.exe /c line run elevated: drop stale/blocking rules, add the allow rule."""
    parts = [f'netsh advfirewall firewall delete rule name="{RULE}"']
    if program:  # a dismissed "Allow access" prompt leaves a Block rule for the program, which beats Allow
        parts.append(f'netsh advfirewall firewall delete rule name=all dir=in program="{program}"')
    parts.append(
        f'netsh advfirewall firewall add rule name="{RULE}" dir=in action=allow protocol=TCP '
        f"localport={port} profile=any remoteip=LocalSubnet"
    )
    return " & ".join(parts)


def allow(port: int) -> bool:
    """Ask Windows (UAC prompt) to add the rule. True if the prompt was shown (not that it was accepted)."""
    if not supported():
        return False
    try:
        import ctypes

        program = sys.executable if getattr(sys, "frozen", False) else ""
        args = f'/c {command_line(port, program)}'
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", args, None, 0)  # type: ignore[attr-defined]
        return int(rc) > 32
    except Exception:
        return False
