"""Cross-platform laptop battery reading (None when there is no battery)."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Optional


def parse_pmset(text: str) -> Optional[dict]:
    m = re.search(r"(\d{1,3})%;\s*([A-Za-z ]+)", text)
    if not m:
        return None
    pct = int(m.group(1))
    state = m.group(2).strip().lower()
    return {"pct": pct, "charging": state.startswith("charging") or state.startswith("charged") or "finishing" in state}


def _linux(root: Path = Path("/sys/class/power_supply")) -> Optional[dict]:
    try:
        for d in sorted(root.iterdir()):
            if (d / "type").read_text().strip() != "Battery":
                continue
            pct = int((d / "capacity").read_text().strip())
            status = (d / "status").read_text().strip().lower()
            return {"pct": max(0, min(100, pct)), "charging": status in ("charging", "full")}
    except (OSError, ValueError):
        pass
    return None


def battery_status() -> Optional[dict]:
    if sys.platform == "win32":
        from .winapi import battery_status as win

        return win()
    if sys.platform == "darwin":
        try:
            out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=3).stdout
            return parse_pmset(out)
        except Exception:
            return None
    return _linux()
