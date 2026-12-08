"""Whole-screen zoom for pinch gestures (the Windows Magnifier engine, no extra window).

Windows: magnification.dll MagSetFullscreenTransform magnifies the entire desktop around the
cursor and follows the cursor as it moves. Windows undoes it when MagicTracker exits.
Other systems: not available; the server falls back to Ctrl + wheel in the app under the cursor.
"""
from __future__ import annotations

import math
import sys
import ctypes
from ctypes import Structure, byref, c_float, c_int, c_long
from typing import Optional, Protocol

MAX_LEVEL = 8.0
GAIN = 0.012          # level change per px of finger-gap change (exponential, so it feels even)
EDGE = 80             # px of margin before the view starts following the cursor


class ScreenZoom(Protocol):
    def available(self) -> bool: ...
    def zoom(self, delta: float) -> None: ...
    def follow(self) -> None: ...
    def pan(self, dx: float, dy: float) -> None: ...
    def reset(self) -> None: ...
    @property
    def active(self) -> bool: ...


class _POINT(Structure):
    _fields_ = [("x", c_long), ("y", c_long)]


class WindowsScreenZoom:
    def __init__(self) -> None:
        self._mag = None
        self._ready = False
        self._failed = False
        self.level = 1.0
        self._ox = 0.0
        self._oy = 0.0

    # ------------------------------------------------------------- plumbing
    def _load(self) -> bool:
        if self._ready:
            return True
        if self._failed or sys.platform != "win32":
            return False
        try:
            mag = ctypes.windll.LoadLibrary("magnification.dll")
            mag.MagInitialize.restype = c_int
            mag.MagSetFullscreenTransform.argtypes = [c_float, c_int, c_int]
            mag.MagSetFullscreenTransform.restype = c_int
            mag.MagUninitialize.restype = c_int
            if not mag.MagInitialize():
                raise OSError("MagInitialize failed")
            self._mag = mag
            self._ready = True
            return True
        except Exception:
            self._failed = True
            return False

    def available(self) -> bool:
        return sys.platform == "win32" and not self._failed

    @property
    def active(self) -> bool:
        return self.level > 1.0

    @staticmethod
    def _screen() -> tuple:
        u = ctypes.windll.user32
        return float(u.GetSystemMetrics(0)), float(u.GetSystemMetrics(1))

    @staticmethod
    def _cursor() -> tuple:
        p = _POINT()
        ctypes.windll.user32.GetCursorPos(byref(p))
        return float(p.x), float(p.y)

    def _apply(self) -> bool:
        w, h = self._screen()
        vw, vh = w / self.level, h / self.level
        self._ox = max(0.0, min(w - vw, self._ox))
        self._oy = max(0.0, min(h - vh, self._oy))
        ok = self._mag.MagSetFullscreenTransform(c_float(self.level), int(self._ox), int(self._oy))
        if not ok:
            self._failed = True
            self.level = 1.0
        return bool(ok)

    # ----------------------------------------------------------------- API
    def zoom(self, delta: float) -> None:
        """delta > 0 (fingers spreading) zooms in around the cursor."""
        if not self._load():
            return
        old = self.level
        new = max(1.0, min(MAX_LEVEL, old * math.exp(delta * GAIN)))
        if abs(new - old) < 1e-3:
            return
        cx, cy = self._cursor()
        # keep the point under the cursor where it is on screen
        self._ox = cx - (cx - self._ox) * old / new
        self._oy = cy - (cy - self._oy) * old / new
        self.level = new if new > 1.01 else 1.0
        if self.level == 1.0:
            self._ox = self._oy = 0.0
        self._apply()

    def follow(self) -> None:
        """Scroll the magnified view so the cursor never leaves it."""
        if not self._ready or self.level <= 1.0:
            return
        w, h = self._screen()
        vw, vh = w / self.level, h / self.level
        cx, cy = self._cursor()
        m = min(EDGE / self.level, vw / 4, vh / 4)
        nx, ny = self._ox, self._oy
        if cx < nx + m:
            nx = cx - m
        elif cx > nx + vw - m:
            nx = cx - vw + m
        if cy < ny + m:
            ny = cy - m
        elif cy > ny + vh - m:
            ny = cy - vh + m
        if (nx, ny) != (self._ox, self._oy):
            self._ox, self._oy = nx, ny
            self._apply()

    def pan(self, dx: float, dy: float) -> None:
        """Move the magnified view by (dx, dy) screen px (dx > 0 shows more of the right, dy > 0 more below)."""
        if not self._ready or self.level <= 1.0:
            return
        self._ox += dx
        self._oy += dy
        self._apply()

    def reset(self) -> None:
        if not self._ready:
            return
        try:
            self.level = 1.0
            self._ox = self._oy = 0.0
            self._mag.MagSetFullscreenTransform(c_float(1.0), 0, 0)
            self._mag.MagUninitialize()
        except Exception:
            pass
        self._ready = False


def get_screen_zoom() -> Optional[ScreenZoom]:
    return WindowsScreenZoom() if sys.platform == "win32" else None
