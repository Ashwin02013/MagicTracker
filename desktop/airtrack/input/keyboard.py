"""Keyboard engine: key presses, shortcuts, Unicode text and media keys.

Text goes through KEYEVENTF_UNICODE so the clipboard is never touched and the
active keyboard layout does not matter.
"""
from __future__ import annotations

from typing import Dict, Hashable, List, Set

from .backend import InputBackend
from .keys import MEDIA_VK, MODIFIERS, VK


class KeyboardEngine:
    def __init__(self, backend: InputBackend):
        self.backend = backend
        self._held: Dict[int, Hashable] = {}  # vk -> owner

    def key(self, name: str, action: str = "press", owner: Hashable = None) -> None:
        vk = VK[name]
        if action == "press":
            self.backend.key(vk, True)
            self.backend.key(vk, False)
        elif action == "down":
            self._held[vk] = owner
            self.backend.key(vk, True)
        elif action == "up":
            self._held.pop(vk, None)
            self.backend.key(vk, False)

    def combo(self, names: List[str]) -> None:
        """Press modifiers first, then the other keys, release in reverse."""
        native = getattr(self.backend, "combo", None)  # macOS maps Windows shortcuts itself
        if native is not None:
            native(names)
            return
        mods = [n for n in names if n in MODIFIERS]
        rest = [n for n in names if n not in MODIFIERS]
        order = list(dict.fromkeys(mods + rest))
        pressed: List[int] = []
        try:
            for n in order:
                vk = VK[n]
                self.backend.key(vk, True)
                pressed.append(vk)
        finally:
            for vk in reversed(pressed):
                try:
                    self.backend.key(vk, False)
                except Exception:
                    pass

    def media(self, name: str) -> None:
        vk = MEDIA_VK[name]
        self.backend.key(vk, True)
        self.backend.key(vk, False)

    def text(self, s: str) -> None:
        for ch in s:
            if ch == "\n":
                self.key("enter")
            elif ch == "\t":
                self.key("tab")
            elif ch == "\r":
                continue
            else:
                data = ch.encode("utf-16-le")
                for i in range(0, len(data), 2):  # surrogate pairs for non-BMP
                    unit = data[i] | (data[i + 1] << 8)
                    self.backend.unicode_unit(unit, True)
                    self.backend.unicode_unit(unit, False)

    def holds(self, owner: Hashable) -> bool:
        return any(o == owner for o in self._held.values())

    def release_all(self, owner: Hashable = None, everything: bool = False) -> None:
        for vk, o in list(self._held.items()):
            if everything or o == owner:
                del self._held[vk]
                try:
                    self.backend.key(vk, False)
                except Exception:
                    pass
