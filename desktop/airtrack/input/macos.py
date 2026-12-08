"""macOS input injection through Quartz Event Services (ctypes only, no extra packages).

Needs the Accessibility permission: System Settings > Privacy & Security > Accessibility.
Windows virtual-key codes from keys.py are translated to Mac key codes; Windows-style
shortcuts (Ctrl+C, Win+Tab ...) are translated to their Mac equivalents by shortcuts.py.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import subprocess
import time
from ctypes import POINTER, Structure, c_double, c_int32, c_uint16, c_uint32, c_uint64, c_void_p
from typing import Dict, List, Optional

from .keys import MEDIA_VK, VK
from .linuxuinput import InputUnavailable  # shared "can't inject input" error
from .shortcuts import to_mac

# Mac ANSI key codes
MAC_KEY: Dict[str, int] = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11, "q": 12, "w": 13,
    "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "equals": 24,
    "9": 25, "7": 26, "minus": 27, "8": 28, "0": 29, "rbracket": 30, "o": 31, "u": 32, "lbracket": 33, "i": 34,
    "p": 35, "enter": 36, "l": 37, "j": 38, "quote": 39, "k": 40, "semicolon": 41, "backslash": 42, "comma": 43,
    "slash": 44, "n": 45, "m": 46, "period": 47, "tab": 48, "space": 49, "backtick": 50, "backspace": 51,
    "escape": 53, "cmd": 55, "shift": 56, "option": 58, "control": 59,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100, "f9": 101,
    "f10": 109, "f11": 103, "f12": 111,
    "home": 115, "pageup": 116, "delete": 117, "end": 119, "pagedown": 121,
    "left": 123, "right": 124, "down": 125, "up": 126, "insert": 114,
}
# Windows VK -> Mac name. Physical swap: Ctrl acts as Command, Win as Control (so held-key paths match combos).
_VK_SWAP = {"ctrl": "cmd", "alt": "option", "shift": "shift", "win": "control"}


def _vk_to_mac() -> Dict[int, int]:
    out: Dict[int, int] = {}
    for name, vk in VK.items():
        mac = _VK_SWAP.get(name, name)
        if mac in MAC_KEY:
            out[vk] = MAC_KEY[mac]
    return out


VK_TO_MAC = _vk_to_mac()

# Media keys use NX system-defined key types
NX_KEY = {"volup": 0, "voldown": 1, "mute": 7, "playpause": 16, "next": 17, "prev": 18}
MEDIA_VK_TO_NX = {MEDIA_VK[n]: code for n, code in NX_KEY.items()}


class CGPoint(Structure):
    _fields_ = [("x", c_double), ("y", c_double)]


class CGSize(Structure):
    _fields_ = [("w", c_double), ("h", c_double)]


class CGRect(Structure):
    _fields_ = [("origin", CGPoint), ("size", CGSize)]


# CGEventType
LEFT_DOWN, LEFT_UP, RIGHT_DOWN, RIGHT_UP, MOVED, LEFT_DRAG, RIGHT_DRAG = 1, 2, 3, 4, 5, 6, 7
OTHER_DOWN, OTHER_UP, OTHER_DRAG = 25, 26, 27
F_CLICKSTATE, F_DX, F_DY = 1, 4, 5
HID_TAP = 0


def accessibility_trusted() -> bool:
    try:
        lib = ctypes.CDLL(ctypes.util.find_library("ApplicationServices"))
        lib.AXIsProcessTrusted.restype = ctypes.c_bool
        return bool(lib.AXIsProcessTrusted())
    except Exception:
        return True  # can't tell: assume ok, errors will show in use


def open_accessibility_settings() -> None:
    try:
        subprocess.Popen(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"])
    except Exception:
        pass


class MacInput:
    def __init__(self):
        app = ctypes.CDLL(ctypes.util.find_library("ApplicationServices"))
        cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
        self._cf = cf
        self._app = app
        app.CGEventCreate.restype = c_void_p
        app.CGEventCreate.argtypes = [c_void_p]
        app.CGEventGetLocation.restype = CGPoint
        app.CGEventGetLocation.argtypes = [c_void_p]
        app.CGEventCreateMouseEvent.restype = c_void_p
        app.CGEventCreateMouseEvent.argtypes = [c_void_p, c_uint32, CGPoint, c_uint32]
        app.CGEventSetIntegerValueField.argtypes = [c_void_p, c_uint32, ctypes.c_int64]
        app.CGEventPost.argtypes = [c_uint32, c_void_p]
        app.CGEventCreateKeyboardEvent.restype = c_void_p
        app.CGEventCreateKeyboardEvent.argtypes = [c_void_p, c_uint16, ctypes.c_bool]
        app.CGEventKeyboardSetUnicodeString.argtypes = [c_void_p, ctypes.c_ulong, POINTER(c_uint16)]
        app.CGEventSetFlags.argtypes = [c_void_p, c_uint64]
        app.CGEventCreateScrollWheelEvent2.restype = c_void_p
        app.CGEventCreateScrollWheelEvent2.argtypes = [c_void_p, c_uint32, c_uint32, c_int32, c_int32, c_int32]
        app.CGGetActiveDisplayList.argtypes = [c_uint32, POINTER(c_uint32), POINTER(c_uint32)]
        app.CGDisplayBounds.restype = CGRect
        app.CGDisplayBounds.argtypes = [c_uint32]
        cf.CFRelease.argtypes = [c_void_p]

        self._held: Dict[str, bool] = {"l": False, "r": False, "m": False}
        self._last_click = (0.0, "", 0.0, 0.0, 0)  # time, button, x, y, count
        self._wx = self._wy = 0.0
        self._pending_hi: Optional[int] = None
        self._uni_open = False
        self._nx = None
        if not accessibility_trusted():
            open_accessibility_settings()

    # ------------------------------------------------------------ helpers
    def _post(self, ev) -> None:
        if ev:
            self._app.CGEventPost(HID_TAP, ev)
            self._cf.CFRelease(ev)

    def _pos(self) -> CGPoint:
        e = self._app.CGEventCreate(None)
        p = self._app.CGEventGetLocation(e)
        self._cf.CFRelease(e)
        return p

    def _bounds(self):
        ids = (c_uint32 * 16)()
        n = c_uint32(0)
        self._app.CGGetActiveDisplayList(16, ids, ctypes.byref(n))
        x0 = y0 = 1e12
        x1 = y1 = -1e12
        for i in range(n.value):
            r = self._app.CGDisplayBounds(ids[i])
            x0 = min(x0, r.origin.x)
            y0 = min(y0, r.origin.y)
            x1 = max(x1, r.origin.x + r.size.w)
            y1 = max(y1, r.origin.y + r.size.h)
        if x1 < x0:
            return 0, 0, 1e6, 1e6
        return x0, y0, x1 - 1, y1 - 1

    # ------------------------------------------------------------ pointer
    def move_relative(self, dx: int, dy: int) -> None:
        p = self._pos()
        x0, y0, x1, y1 = self._bounds()
        nx = min(max(p.x + dx, x0), x1)
        ny = min(max(p.y + dy, y0), y1)
        if self._held["l"]:
            etype, btn = LEFT_DRAG, 0
        elif self._held["r"]:
            etype, btn = RIGHT_DRAG, 1
        elif self._held["m"]:
            etype, btn = OTHER_DRAG, 2
        else:
            etype, btn = MOVED, 0
        ev = self._app.CGEventCreateMouseEvent(None, etype, CGPoint(nx, ny), btn)
        self._app.CGEventSetIntegerValueField(ev, F_DX, int(dx))
        self._app.CGEventSetIntegerValueField(ev, F_DY, int(dy))
        self._post(ev)

    def mouse_button(self, button: str, down: bool) -> None:
        p = self._pos()
        etype, btn = {
            ("l", True): (LEFT_DOWN, 0), ("l", False): (LEFT_UP, 0),
            ("r", True): (RIGHT_DOWN, 1), ("r", False): (RIGHT_UP, 1),
            ("m", True): (OTHER_DOWN, 2), ("m", False): (OTHER_UP, 2),
        }[(button, down)]
        count = 1
        now = time.monotonic()
        if down:
            t, b, lx, ly, c = self._last_click
            if b == button and now - t < 0.5 and abs(p.x - lx) < 6 and abs(p.y - ly) < 6:
                count = c + 1
            self._last_click = (now, button, p.x, p.y, count)
        else:
            count = self._last_click[4] if self._last_click[1] == button else 1
        self._held[button] = down
        ev = self._app.CGEventCreateMouseEvent(None, etype, p, btn)
        self._app.CGEventSetIntegerValueField(ev, F_CLICKSTATE, count)
        self._post(ev)

    def wheel(self, vertical: int, horizontal: int) -> None:
        # Windows units (120/notch, 3 units per phone px) -> pixels. Positive vertical = up, as in Windows.
        self._wy += vertical / 3.0
        self._wx += horizontal / 3.0
        py, px = int(self._wy), int(self._wx)
        if not (py or px):
            return
        self._wy -= py
        self._wx -= px
        ev = self._app.CGEventCreateScrollWheelEvent2(None, 0, 2, py, px, 0)
        self._post(ev)

    # ------------------------------------------------------------ keyboard
    def key(self, vk: int, down: bool) -> None:
        nx = MEDIA_VK_TO_NX.get(vk)
        if nx is not None:
            self._media(nx, down)
            return
        code = VK_TO_MAC.get(vk)
        if code is None:
            return
        self._post(self._app.CGEventCreateKeyboardEvent(None, code, down))

    def combo(self, names: List[str]) -> None:
        mapped = [n for n in to_mac(names) if n in MAC_KEY]
        mods = [n for n in mapped if n in ("cmd", "control", "option", "shift")]
        rest = [n for n in mapped if n not in mods]
        order = list(dict.fromkeys(mods + rest))
        pressed: List[int] = []
        try:
            for n in order:
                code = MAC_KEY[n]
                self._post(self._app.CGEventCreateKeyboardEvent(None, code, True))
                pressed.append(code)
        finally:
            for code in reversed(pressed):
                try:
                    self._post(self._app.CGEventCreateKeyboardEvent(None, code, False))
                except Exception:
                    pass

    def unicode_unit(self, code_unit: int, down: bool) -> None:
        if down:
            if 0xD800 <= code_unit < 0xDC00:
                self._pending_hi = code_unit
                return
            units = [code_unit]
            if 0xDC00 <= code_unit < 0xE000 and self._pending_hi is not None:
                units = [self._pending_hi, code_unit]
                self._pending_hi = None
            self._uni_units = units
            self._uni_open = True
            self._uni_event(True)
        elif self._uni_open:
            self._uni_event(False)
            self._uni_open = False

    def _uni_event(self, down: bool) -> None:
        units = (c_uint16 * len(self._uni_units))(*self._uni_units)
        ev = self._app.CGEventCreateKeyboardEvent(None, 0, down)
        self._app.CGEventKeyboardSetUnicodeString(ev, len(units), units)
        self._app.CGEventSetFlags(ev, 0)
        self._post(ev)

    def _media(self, nx_code: int, down: bool) -> None:
        """Volume / play / track keys are NX system-defined events (needs AppKit; optional)."""
        try:
            if self._nx is None:
                from AppKit import NSEvent  # type: ignore

                self._nx = NSEvent
            flags = 0xA00 if down else 0xB00
            data1 = (nx_code << 16) | flags
            ev = self._nx.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
                14, (0, 0), flags, 0, 0, None, 8, data1, -1)
            self._app.CGEventPost(HID_TAP, ev.CGEvent())
        except Exception:
            if down:
                self._media_fallback(nx_code)

    def _media_fallback(self, nx_code: int) -> None:
        """Without PyObjC only volume can be controlled (through AppleScript)."""
        script = {
            0: "set volume output volume ((output volume of (get volume settings)) + 6)",
            1: "set volume output volume ((output volume of (get volume settings)) - 6)",
            7: "set volume output muted not (output muted of (get volume settings))",
        }.get(nx_code)
        if script:
            subprocess.Popen(["osascript", "-e", script])
