"""Windows virtual-key tables shared by validation and the keyboard engine."""
from __future__ import annotations

from typing import Dict

# name -> virtual-key code
VK: Dict[str, int] = {
    "backspace": 0x08, "tab": 0x09, "enter": 0x0D, "escape": 0x1B, "space": 0x20,
    "pageup": 0x21, "pagedown": 0x22, "end": 0x23, "home": 0x24,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "insert": 0x2D, "delete": 0x2E,
    "ctrl": 0xA2, "shift": 0xA0, "alt": 0xA4, "win": 0x5B,
    "minus": 0xBD, "equals": 0xBB, "comma": 0xBC, "period": 0xBE,
    "slash": 0xBF, "semicolon": 0xBA, "quote": 0xDE,
    "lbracket": 0xDB, "rbracket": 0xDD, "backslash": 0xDC, "backtick": 0xC0,
}
for _i in range(10):
    VK[str(_i)] = 0x30 + _i
for _c in "abcdefghijklmnopqrstuvwxyz":
    VK[_c] = ord(_c.upper())
for _f in range(1, 13):
    VK[f"f{_f}"] = 0x6F + _f

MODIFIERS = ("ctrl", "shift", "alt", "win")

# Keys that need KEYEVENTF_EXTENDEDKEY to be interpreted correctly.
EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E}

MEDIA_VK: Dict[str, int] = {
    "playpause": 0xB3,
    "next": 0xB0,
    "prev": 0xB1,
    "volup": 0xAF,
    "voldown": 0xAE,
    "mute": 0xAD,
}

KEY_NAMES = frozenset(VK)
MEDIA_NAMES = frozenset(MEDIA_VK)
