"""Real Windows input injection through user32!SendInput (ctypes only).

The structures use fixed-width ctypes types (not wintypes.LONG, which is 8 bytes
on LP64 platforms) so their layout matches Windows exactly: sizeof(INPUT) is 40
on 64-bit Windows and 28 on 32-bit Windows.
"""
from __future__ import annotations

import ctypes
import sys
from ctypes import POINTER, Structure, Union, c_int32, c_size_t, c_uint16, c_uint32, sizeof

from .keys import EXTENDED

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

MAPVK_VK_TO_VSC = 0


class MOUSEINPUT(Structure):
    _fields_ = [
        ("dx", c_int32),
        ("dy", c_int32),
        ("mouseData", c_uint32),
        ("dwFlags", c_uint32),
        ("time", c_uint32),
        ("dwExtraInfo", c_size_t),  # ULONG_PTR
    ]


class KEYBDINPUT(Structure):
    _fields_ = [
        ("wVk", c_uint16),
        ("wScan", c_uint16),
        ("dwFlags", c_uint32),
        ("time", c_uint32),
        ("dwExtraInfo", c_size_t),
    ]


class HARDWAREINPUT(Structure):
    _fields_ = [("uMsg", c_uint32), ("wParamL", c_uint16), ("wParamH", c_uint16)]


class _INPUTUNION(Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", c_uint32), ("u", _INPUTUNION)]


_BUTTON_FLAGS = {
    "l": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
    "r": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
    "m": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
}


def mouse_input(dx=0, dy=0, data=0, flags=0) -> INPUT:
    i = INPUT(type=INPUT_MOUSE)
    i.mi = MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0)
    return i


def key_input(vk=0, scan=0, flags=0) -> INPUT:
    i = INPUT(type=INPUT_KEYBOARD)
    i.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    return i


class WindowsInput:
    """Injects real input events. Only constructible on Windows."""

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise OSError("WindowsInput requires Windows")
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)  # type: ignore[attr-defined]
        self._user32.SendInput.argtypes = [c_uint32, POINTER(INPUT), ctypes.c_int]
        self._user32.SendInput.restype = c_uint32
        self._user32.MapVirtualKeyW.argtypes = [c_uint32, c_uint32]
        self._user32.MapVirtualKeyW.restype = c_uint32
        self._scan_cache: dict[int, int] = {}

    def _send(self, *inputs: INPUT) -> None:
        n = len(inputs)
        arr = (INPUT * n)(*inputs)
        sent = self._user32.SendInput(n, arr, sizeof(INPUT))
        if sent != n:
            # Typically UIPI: the foreground window is elevated and we are not.
            raise OSError(f"SendInput injected {sent}/{n} events (err {ctypes.get_last_error()})")

    def move_relative(self, dx: int, dy: int) -> None:
        if dx or dy:
            self._send(mouse_input(dx, dy, 0, MOUSEEVENTF_MOVE))

    def mouse_button(self, button: str, down: bool) -> None:
        d, u = _BUTTON_FLAGS[button]
        self._send(mouse_input(flags=d if down else u))

    def wheel(self, vertical: int, horizontal: int) -> None:
        evs = []
        if vertical:
            evs.append(mouse_input(data=vertical, flags=MOUSEEVENTF_WHEEL))
        if horizontal:
            evs.append(mouse_input(data=horizontal, flags=MOUSEEVENTF_HWHEEL))
        if evs:
            self._send(*evs)

    def key(self, vk: int, down: bool) -> None:
        scan = self._scan_cache.get(vk)
        if scan is None:
            scan = self._scan_cache[vk] = self._user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
        flags = 0 if down else KEYEVENTF_KEYUP
        if vk in EXTENDED:
            flags |= KEYEVENTF_EXTENDEDKEY
        self._send(key_input(vk=vk, scan=scan, flags=flags))

    def unicode_unit(self, code_unit: int, down: bool) -> None:
        flags = KEYEVENTF_UNICODE | (0 if down else KEYEVENTF_KEYUP)
        self._send(key_input(vk=0, scan=code_unit, flags=flags))


class _SYSTEM_POWER_STATUS(Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_ubyte),
        ("BatteryFlag", ctypes.c_ubyte),
        ("BatteryLifePercent", ctypes.c_ubyte),
        ("SystemStatusFlag", ctypes.c_ubyte),
        ("BatteryLifeTime", c_uint32),
        ("BatteryFullLifeTime", c_uint32),
    ]


def battery_status() -> dict | None:
    """Laptop battery (genuinely read from Windows) or None if unavailable."""
    if sys.platform != "win32":
        return None
    try:
        st = _SYSTEM_POWER_STATUS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):  # type: ignore[attr-defined]
            return None
        if st.BatteryFlag == 128 or st.BatteryLifePercent > 100:  # no battery / unknown
            return None
        return {"pct": int(st.BatteryLifePercent), "charging": st.ACLineStatus == 1}
    except Exception:
        return None
