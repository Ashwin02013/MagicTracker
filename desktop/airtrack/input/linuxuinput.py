"""Linux input injection through /dev/uinput (works on X11 and Wayland).

Creates one virtual mouse+keyboard device. Needs write access to /dev/uinput
(scripts/install-linux.sh adds a udev rule and your user to the `input` group).
Windows virtual-key codes from keys.py are translated to Linux KEY_* codes.
"""
from __future__ import annotations

import os
import struct
import time
from typing import Dict, Optional

from .keys import MEDIA_VK, VK

EV_SYN, EV_KEY, EV_REL = 0, 1, 2
REL_X, REL_Y, REL_HWHEEL, REL_WHEEL, REL_WHEEL_HI_RES, REL_HWHEEL_HI_RES = 0, 1, 6, 8, 0x0B, 0x0C
BTN_LEFT, BTN_RIGHT, BTN_MIDDLE = 0x110, 0x111, 0x112

UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_SET_RELBIT = 0x40045566
UI_DEV_SETUP = 0x405C5503
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502


class InputUnavailable(RuntimeError):
    """The OS refused to let MagicTracker create virtual input (shown to the user)."""


def _build_vk_to_key() -> Dict[int, int]:
    m: Dict[int, int] = {}
    named = {
        "escape": 1, "minus": 12, "equals": 13, "backspace": 14, "tab": 15, "lbracket": 26, "rbracket": 27,
        "enter": 28, "ctrl": 29, "semicolon": 39, "quote": 40, "backtick": 41, "shift": 42, "backslash": 43,
        "comma": 51, "period": 52, "slash": 53, "alt": 56, "space": 57, "f11": 87, "f12": 88,
        "home": 102, "up": 103, "pageup": 104, "left": 105, "right": 106, "end": 107, "down": 108,
        "pagedown": 109, "insert": 110, "delete": 111, "win": 125,
    }
    for name, code in named.items():
        m[VK[name]] = code
    for i, ch in enumerate("1234567890"):
        m[VK[ch]] = 2 + i
    for row, start in (("qwertyuiop", 16), ("asdfghjkl", 30), ("zxcvbnm", 44)):
        for i, ch in enumerate(row):
            m[VK[ch]] = start + i
    for n in range(1, 11):
        m[VK[f"f{n}"]] = 58 + n
    m[MEDIA_VK["mute"]] = 113
    m[MEDIA_VK["voldown"]] = 114
    m[MEDIA_VK["volup"]] = 115
    m[MEDIA_VK["next"]] = 163
    m[MEDIA_VK["playpause"]] = 164
    m[MEDIA_VK["prev"]] = 165
    return m


VK_TO_KEY = _build_vk_to_key()

# US-layout characters that can be typed with plain key presses: char -> (linux key, needs shift)
_ASCII: Dict[str, tuple] = {}
for _ch, _code in zip("1234567890", range(2, 12)):
    _ASCII[_ch] = (_code, False)
for _row, _start in (("qwertyuiop", 16), ("asdfghjkl", 30), ("zxcvbnm", 44)):
    for _i, _ch in enumerate(_row):
        _ASCII[_ch] = (_start + _i, False)
        _ASCII[_ch.upper()] = (_start + _i, True)
for _a, _b, _code in (("-", "_", 12), ("=", "+", 13), ("[", "{", 26), ("]", "}", 27), (";", ":", 39),
                      ("'", '"', 40), ("`", "~", 41), ("\\", "|", 43), (",", "<", 51), (".", ">", 52), ("/", "?", 53)):
    _ASCII[_a] = (_code, False)
    _ASCII[_b] = (_code, True)
for _a, _code in zip("!@#$%^&*()", range(2, 12)):
    _ASCII[_a] = (_code, True)
_ASCII[" "] = (57, False)

_HEXKEY = {c: _ASCII[c][0] for c in "0123456789abcdef"}
KEY_LCTRL, KEY_LSHIFT, KEY_U, KEY_SPACE, KEY_ENTER = 29, 42, 22, 57, 28


class LinuxInput:
    def __init__(self, path: str = "/dev/uinput", fd: Optional[int] = None):
        import fcntl

        self._fcntl = fcntl
        if fd is None:
            try:
                fd = os.open(path, os.O_WRONLY | os.O_NONBLOCK)
            except OSError as exc:
                raise InputUnavailable(
                    f"Cannot open {path} ({exc.strerror}).\n"
                    "Run scripts/install-linux.sh once, then log out and back in."
                ) from exc
            self._setup(fd)
            self._owned = True
        else:
            self._owned = False  # tests pass a plain file descriptor
        self.fd = fd
        self._wx = self._wy = 0  # leftover wheel units
        self._pending_hi: Optional[int] = None

    # ------------------------------------------------------------ device
    def _setup(self, fd: int) -> None:
        f = self._fcntl
        f.ioctl(fd, UI_SET_EVBIT, EV_KEY)
        f.ioctl(fd, UI_SET_EVBIT, EV_REL)
        f.ioctl(fd, UI_SET_EVBIT, EV_SYN)
        for b in (BTN_LEFT, BTN_RIGHT, BTN_MIDDLE):
            f.ioctl(fd, UI_SET_KEYBIT, b)
        for code in set(VK_TO_KEY.values()) | {c for c, _ in _ASCII.values()}:
            f.ioctl(fd, UI_SET_KEYBIT, code)
        for r in (REL_X, REL_Y, REL_HWHEEL, REL_WHEEL, REL_WHEEL_HI_RES, REL_HWHEEL_HI_RES):
            f.ioctl(fd, UI_SET_RELBIT, r)
        name = b"MagicTracker Virtual Input".ljust(80, b"\0")
        setup = struct.pack("HHHH", 0x06, 0x1209, 0xA17C, 1) + name + struct.pack("I", 0)
        f.ioctl(fd, UI_DEV_SETUP, setup)
        f.ioctl(fd, UI_DEV_CREATE)
        time.sleep(0.25)  # let udev / the compositor pick up the new device

    def close(self) -> None:
        if self._owned:
            try:
                self._fcntl.ioctl(self.fd, UI_DEV_DESTROY)
            except OSError:
                pass
            os.close(self.fd)

    # ------------------------------------------------------------ events
    def _emit(self, etype: int, code: int, value: int) -> None:
        os.write(self.fd, struct.pack("llHHi", 0, 0, etype, code, value))

    def _sync(self) -> None:
        self._emit(EV_SYN, 0, 0)

    def move_relative(self, dx: int, dy: int) -> None:
        if dx:
            self._emit(EV_REL, REL_X, int(dx))
        if dy:
            self._emit(EV_REL, REL_Y, int(dy))
        self._sync()

    def mouse_button(self, button: str, down: bool) -> None:
        code = {"l": BTN_LEFT, "r": BTN_RIGHT, "m": BTN_MIDDLE}[button]
        self._emit(EV_KEY, code, 1 if down else 0)
        self._sync()

    def wheel(self, vertical: int, horizontal: int) -> None:
        """Windows convention: 120 units per notch, vertical>0 up, horizontal>0 right (same as Linux)."""
        if vertical:
            self._emit(EV_REL, REL_WHEEL_HI_RES, int(vertical))
            self._wy += int(vertical)
            notches = int(self._wy / 120)
            if notches:
                self._wy -= notches * 120
                self._emit(EV_REL, REL_WHEEL, notches)
        if horizontal:
            self._emit(EV_REL, REL_HWHEEL_HI_RES, int(horizontal))
            self._wx += int(horizontal)
            notches = int(self._wx / 120)
            if notches:
                self._wx -= notches * 120
                self._emit(EV_REL, REL_HWHEEL, notches)
        self._sync()

    def key(self, vk: int, down: bool) -> None:
        code = VK_TO_KEY.get(vk)
        if code is None:
            return
        self._emit(EV_KEY, code, 1 if down else 0)
        self._sync()

    def _tap(self, code: int, shift: bool = False) -> None:
        if shift:
            self._emit(EV_KEY, KEY_LSHIFT, 1)
        self._emit(EV_KEY, code, 1)
        self._emit(EV_KEY, code, 0)
        if shift:
            self._emit(EV_KEY, KEY_LSHIFT, 0)
        self._sync()

    def unicode_unit(self, code_unit: int, down: bool) -> None:
        """Types a character on the *down* edge once its UTF-16 unit(s) are complete."""
        if not down:
            return
        if 0xD800 <= code_unit < 0xDC00:
            self._pending_hi = code_unit
            return
        if 0xDC00 <= code_unit < 0xE000 and self._pending_hi is not None:
            cp = 0x10000 + ((self._pending_hi - 0xD800) << 10) + (code_unit - 0xDC00)
            self._pending_hi = None
        else:
            cp = code_unit
        self.type_codepoint(cp)

    def type_codepoint(self, cp: int) -> None:
        ch = chr(cp)
        if ch in _ASCII:
            code, shift = _ASCII[ch]
            self._tap(code, shift)
            return
        # Everything else: Ctrl+Shift+U, hex digits, Space (GTK / IBus / many toolkits).
        self._emit(EV_KEY, KEY_LCTRL, 1)
        self._emit(EV_KEY, KEY_LSHIFT, 1)
        self._emit(EV_KEY, KEY_U, 1)
        self._emit(EV_KEY, KEY_U, 0)
        self._emit(EV_KEY, KEY_LSHIFT, 0)
        self._emit(EV_KEY, KEY_LCTRL, 0)
        self._sync()
        for h in format(cp, "x"):
            self._tap(_HEXKEY[h])
        self._tap(KEY_SPACE)
