"""Translate the app's Windows-style shortcuts for macOS.

The phone sends names like ``ctrl+c`` or ``win+tab``. On a Mac the same intent is
Command+C and Control+Up (Mission Control). Output uses *physical* Mac modifiers:
``cmd``, ``control``, ``option``, ``shift`` plus ordinary key names.
"""
from __future__ import annotations

from typing import Dict, FrozenSet, List, Tuple

# exact combos (order-insensitive) -> Mac keys
_EXACT: Dict[FrozenSet[str], Tuple[str, ...]] = {
    frozenset({"win", "tab"}): ("control", "up"),                 # Mission Control
    frozenset({"win", "d"}): ("f11",),                            # Show desktop
    frozenset({"ctrl", "win", "right"}): ("control", "right"),    # next Space
    frozenset({"ctrl", "win", "left"}): ("control", "left"),      # previous Space
    frozenset({"alt", "tab"}): ("cmd", "tab"),                    # switch app
    frozenset({"ctrl", "tab"}): ("control", "tab"),               # next tab (browsers/terminals)
    frozenset({"ctrl", "shift", "tab"}): ("control", "shift", "tab"),  # previous tab
    frozenset({"win", "up"}): ("control", "cmd", "f"),            # full screen
    frozenset({"win", "down"}): ("cmd", "m"),                     # minimize
    frozenset({"win", "s"}): ("cmd", "space"),                    # Spotlight
    frozenset({"win"}): ("cmd", "space"),                         # "Start" -> Spotlight
    frozenset({"win", "e"}): ("cmd", "shift", "h"),               # Home folder in Finder
    frozenset({"alt", "left"}): ("cmd", "lbracket"),              # browser back
    frozenset({"alt", "right"}): ("cmd", "rbracket"),             # browser forward
    frozenset({"ctrl", "y"}): ("cmd", "shift", "z"),              # redo
    frozenset({"ctrl", "alt", "delete"}): ("cmd", "option", "escape"),  # force quit
}
_SWAP = {"ctrl": "cmd", "alt": "option", "win": "control", "shift": "shift"}


def to_mac(names: List[str]) -> List[str]:
    key = frozenset(names)
    if key in _EXACT:
        return list(_EXACT[key])
    return [_SWAP.get(n, n) for n in names]
