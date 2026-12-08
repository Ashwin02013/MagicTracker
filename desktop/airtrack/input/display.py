"""Rotate the computer's main display (what Windows calls Display orientation).

Windows: ChangeDisplaySettingsEx with DEVMODE.dmDisplayOrientation.
Linux (X11): xrandr --rotate. Wayland and macOS do not let apps rotate the screen.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from ctypes import Structure, c_int16, c_int32, c_uint16, c_uint32, sizeof
from typing import Optional, Protocol, Tuple

ORIENTATIONS = ("landscape", "portrait", "landscape-flipped", "portrait-flipped")
# Windows DMDO_* index of each name (same order as Settings > Display > Display orientation)
_WIN_INDEX = {name: i for i, name in enumerate(ORIENTATIONS)}
# xrandr rotation word for each name ("left" = rotated 90 degrees counter-clockwise, like Windows "Portrait")
_XRANDR = {"landscape": "normal", "portrait": "left", "landscape-flipped": "inverted", "portrait-flipped": "right"}
_XRANDR_BACK = {v: k for k, v in _XRANDR.items()}


class DisplayError(Exception):
    """A readable reason the orientation could not be read or changed."""


class DisplayControl(Protocol):
    def available(self) -> Tuple[bool, Optional[str]]: ...
    def get(self) -> str: ...
    def set(self, orientation: str) -> None: ...


# ---------------------------------------------------------------------------- Windows
class DEVMODEW(Structure):
    """Windows DEVMODEW, display variant. sizeof must be 220 (fixed-width types, no wchar_t)."""

    _fields_ = [
        ("dmDeviceName", c_uint16 * 32), ("dmSpecVersion", c_uint16), ("dmDriverVersion", c_uint16),
        ("dmSize", c_uint16), ("dmDriverExtra", c_uint16), ("dmFields", c_uint32),
        ("dmPositionX", c_int32), ("dmPositionY", c_int32),
        ("dmDisplayOrientation", c_uint32), ("dmDisplayFixedOutput", c_uint32),
        ("dmColor", c_int16), ("dmDuplex", c_int16), ("dmYResolution", c_int16), ("dmTTOption", c_int16),
        ("dmCollate", c_int16), ("dmFormName", c_uint16 * 32), ("dmLogPixels", c_uint16),
        ("dmBitsPerPel", c_uint32), ("dmPelsWidth", c_uint32), ("dmPelsHeight", c_uint32),
        ("dmDisplayFlags", c_uint32), ("dmDisplayFrequency", c_uint32), ("dmICMMethod", c_uint32),
        ("dmICMIntent", c_uint32), ("dmMediaType", c_uint32), ("dmDitherType", c_uint32),
        ("dmReserved1", c_uint32), ("dmReserved2", c_uint32), ("dmPanningWidth", c_uint32),
        ("dmPanningHeight", c_uint32),
    ]


DM_DISPLAYORIENTATION = 0x00000080
DM_PELSWIDTH = 0x00080000
DM_PELSHEIGHT = 0x00100000
ENUM_CURRENT_SETTINGS = 0xFFFFFFFF
CDS_UPDATEREGISTRY = 0x00000001
CDS_TEST = 0x00000002
_DISP_ERRORS = {
    -1: "Windows could not apply this orientation (needs a restart).",
    -2: "This display or its graphics driver does not support that orientation.",
    -3: "Windows could not save the setting.",
    -4: "The display driver refused the change.",
    -5: "Invalid display settings.",
}


class WindowsDisplay:
    def __init__(self):
        import ctypes
        from ctypes import POINTER, c_int, c_uint32, c_void_p, c_wchar_p

        self._u32 = ctypes.windll.user32  # type: ignore[attr-defined]
        # Pass the DEVMODE by pointer (ctypes would otherwise pass the struct by value and Windows
        # would fill in a throw-away copy).
        self._u32.EnumDisplaySettingsW.argtypes = [c_wchar_p, c_uint32, POINTER(DEVMODEW)]
        self._u32.EnumDisplaySettingsW.restype = c_int
        self._u32.ChangeDisplaySettingsExW.argtypes = [c_wchar_p, POINTER(DEVMODEW), c_void_p, c_uint32, c_void_p]
        self._u32.ChangeDisplaySettingsExW.restype = c_int

    def available(self) -> Tuple[bool, Optional[str]]:
        return True, None

    def _current(self) -> DEVMODEW:
        from ctypes import byref

        dm = DEVMODEW()
        dm.dmSize = sizeof(DEVMODEW)
        if not self._u32.EnumDisplaySettingsW(None, ENUM_CURRENT_SETTINGS, byref(dm)):
            raise DisplayError("Could not read the current display settings.")
        return dm

    def get(self) -> str:
        return ORIENTATIONS[self._current().dmDisplayOrientation & 3]

    def set(self, orientation: str) -> None:
        dm = self._current()
        want = _WIN_INDEX[orientation]
        if (dm.dmDisplayOrientation & 1) != (want & 1):  # landscape <-> portrait swaps width and height
            dm.dmPelsWidth, dm.dmPelsHeight = dm.dmPelsHeight, dm.dmPelsWidth
        dm.dmDisplayOrientation = want
        dm.dmFields |= DM_DISPLAYORIENTATION | DM_PELSWIDTH | DM_PELSHEIGHT
        from ctypes import byref

        res = self._u32.ChangeDisplaySettingsExW(None, byref(dm), None, CDS_TEST, None)
        if res == 0:
            res = self._u32.ChangeDisplaySettingsExW(None, byref(dm), None, CDS_UPDATEREGISTRY, None)
        if res != 0:
            raise DisplayError(_DISP_ERRORS.get(res, f"Windows refused the change (code {res})."))


# ---------------------------------------------------------------------------- Linux / X11
def parse_xrandr(text: str) -> Optional[Tuple[str, str]]:
    """(output name, rotation word) of the primary (else first) connected output."""
    first = None
    for line in text.splitlines():
        m = re.match(r"^(\S+) connected(?: primary)?(?: (\d+x\d+\+\d+\+\d+))?(?: (normal|left|inverted|right))?", line)
        if not m:
            continue
        item = (m.group(1), m.group(3) or "normal")
        if " primary" in line.split("(")[0]:
            return item
        first = first or item
    return first


class XrandrDisplay:
    def available(self) -> Tuple[bool, Optional[str]]:
        if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
            return False, "Wayland does not let apps rotate the screen. Use your desktop's Display settings."
        if not shutil.which("xrandr"):
            return False, "xrandr is not installed (Debian/Ubuntu: sudo apt install x11-xserver-utils)."
        if not os.environ.get("DISPLAY"):
            return False, "No X11 display found."
        return True, None

    def _query(self) -> Tuple[str, str]:
        try:
            out = subprocess.run(["xrandr", "--query"], capture_output=True, text=True, timeout=5).stdout
        except Exception as exc:
            raise DisplayError(f"xrandr failed: {exc}")
        found = parse_xrandr(out)
        if not found:
            raise DisplayError("No connected display found.")
        return found

    def get(self) -> str:
        return _XRANDR_BACK[self._query()[1]]

    def set(self, orientation: str) -> None:
        name, _ = self._query()
        r = subprocess.run(["xrandr", "--output", name, "--rotate", _XRANDR[orientation]],
                           capture_output=True, text=True, timeout=10)
        if r.returncode != 0:
            raise DisplayError((r.stderr or "xrandr refused the change").strip().splitlines()[-1])


class UnsupportedDisplay:
    def __init__(self, why: str):
        self.why = why

    def available(self) -> Tuple[bool, Optional[str]]:
        return False, self.why

    def get(self) -> str:
        raise DisplayError(self.why)

    def set(self, orientation: str) -> None:
        raise DisplayError(self.why)


def get_display() -> DisplayControl:
    if sys.platform == "win32":
        try:
            return WindowsDisplay()
        except Exception as exc:  # pragma: no cover
            return UnsupportedDisplay(f"Display control unavailable: {exc}")
    if sys.platform == "darwin":
        return UnsupportedDisplay("macOS has no built-in way to rotate the display from an app. Use System Settings > Displays.")
    return XrandrDisplay()
