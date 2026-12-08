"""Mouse/cursor engine: relative motion with sensitivity, acceleration,
smoothing, speed cap, sub-pixel carry, scrolling and held-button tracking."""
from __future__ import annotations

import math
from typing import Dict, Hashable

from .backend import InputBackend

WHEEL_UNITS_PER_PX = 3.0  # one notch (120) per 40 phone-px at scroll sensitivity 1.0
MAX_WHEEL_PER_EVENT = 1200


class MouseEngine:
    def __init__(self, backend: InputBackend):
        self.backend = backend
        self.sens = 1.0          # base gain
        self.accel = 0.5         # 0 = linear
        self.smooth = 0.0        # 0 = off, up to 0.8
        self.max_speed = 6000.0  # output px / second cap
        self.scroll_sens = 1.0
        self._rx = self._ry = 0.0     # sub-pixel remainders
        self._px = self._py = 0.0     # smoothing backlog
        self._sx = self._sy = 0.0     # scroll remainders
        self._held: Dict[str, Hashable] = {}  # button -> owner

    # ------------------------------------------------------------ config
    def configure(self, **kw) -> None:
        for name in ("sens", "accel", "smooth", "max_speed", "scroll_sens"):
            if name in kw:
                setattr(self, name, float(kw[name]))

    # ------------------------------------------------------------ motion
    def gain(self, speed_px_per_ms: float) -> float:
        """Pointer gain for a given finger speed (phone px per ms)."""
        return self.sens * (1.0 + self.accel * 0.8 * min(speed_px_per_ms, 3.0))

    def move(self, dx: float, dy: float, dt_ms: float = 16.0) -> None:
        dt = max(1.0, min(float(dt_ms), 100.0))
        dist = math.hypot(dx, dy)
        if dist == 0:
            return
        g = self.gain(dist / dt)
        ox, oy = dx * g, dy * g
        cap = self.max_speed * max(dt, 8.0) / 1000.0
        mag = math.hypot(ox, oy)
        if mag > cap:
            ox, oy = ox * cap / mag, oy * cap / mag
        if self.smooth > 0:
            self._px += ox
            self._py += oy
            a = 1.0 - min(self.smooth, 0.9)
            ox, oy = self._px * a, self._py * a
            self._px -= ox
            self._py -= oy
        self._emit(ox, oy)

    def has_backlog(self) -> bool:
        return self.smooth > 0 and (abs(self._px) > 0.35 or abs(self._py) > 0.35)

    def tick(self) -> None:
        """Drain the smoothing backlog (called by the server while has_backlog)."""
        if not self.has_backlog():
            self._emit(self._px, self._py)
            self._px = self._py = 0.0
            return
        a = 1.0 - min(self.smooth, 0.9)
        ox, oy = self._px * a, self._py * a
        self._px -= ox
        self._py -= oy
        self._emit(ox, oy)

    def _emit(self, fx: float, fy: float) -> None:
        self._rx += fx
        self._ry += fy
        ix, iy = int(self._rx), int(self._ry)  # truncate toward zero
        if ix or iy:
            self._rx -= ix
            self._ry -= iy
            self.backend.move_relative(ix, iy)

    # ------------------------------------------------------------ scroll
    def scroll(self, dx: float, dy: float) -> None:
        """dy>0 scrolls up, dx>0 scrolls right (Windows wheel convention)."""
        self._sx += dx * self.scroll_sens * WHEEL_UNITS_PER_PX
        self._sy += dy * self.scroll_sens * WHEEL_UNITS_PER_PX
        iv, ih = int(self._sy), int(self._sx)
        if iv or ih:
            self._sy -= iv
            self._sx -= ih
            iv = max(-MAX_WHEEL_PER_EVENT, min(MAX_WHEEL_PER_EVENT, iv))
            ih = max(-MAX_WHEEL_PER_EVENT, min(MAX_WHEEL_PER_EVENT, ih))
            self.backend.wheel(iv, ih)

    # ------------------------------------------------------------ buttons
    def button(self, button: str, action: str, owner: Hashable = None) -> None:
        if action == "down":
            if button not in self._held:
                self._held[button] = owner
                self.backend.mouse_button(button, True)
        elif action == "up":
            if button in self._held:
                del self._held[button]
                self.backend.mouse_button(button, False)
        elif action == "click":
            if button in self._held:  # never double-press a held button
                del self._held[button]
                self.backend.mouse_button(button, False)
            self.backend.mouse_button(button, True)
            self.backend.mouse_button(button, False)

    def holds(self, owner: Hashable) -> bool:
        return any(o == owner for o in self._held.values())

    def held_buttons(self) -> list[str]:
        return list(self._held)

    def release_all(self, owner: Hashable = None, everything: bool = False) -> None:
        """Release buttons held by `owner` (or all of them). Never raises."""
        for b, o in list(self._held.items()):
            if everything or o == owner:
                del self._held[b]
                try:
                    self.backend.mouse_button(b, False)
                except Exception:
                    pass
