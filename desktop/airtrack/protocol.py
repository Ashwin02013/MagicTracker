"""WebSocket message schema validation (see docs/PROTOCOL.md)."""
from __future__ import annotations

import math
import re
from typing import Any, Dict

from . import PROTOCOL_VERSION
from .input.display import ORIENTATIONS
from .input.keys import KEY_NAMES, MEDIA_NAMES

MAX_TEXT = 256
MAX_COMBO = 5
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


class ProtocolError(ValueError):
    pass


def _num(msg: dict, key: str, lo: float, hi: float, default: float | None = None) -> float:
    v = msg.get(key, default)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ProtocolError(f"{key}: expected finite number")
    if not lo <= v <= hi:
        raise ProtocolError(f"{key}: out of range")
    return float(v)


def _str(msg: dict, key: str, maxlen: int) -> str:
    v = msg.get(key)
    if not isinstance(v, str) or len(v) > maxlen:
        raise ProtocolError(f"{key}: expected string <= {maxlen}")
    return v


def validate(msg: Any) -> Dict[str, Any]:
    """Return a normalised copy of `msg` or raise ProtocolError."""
    if not isinstance(msg, dict):
        raise ProtocolError("message must be an object")
    t = msg.get("t")
    if not isinstance(t, str):
        raise ProtocolError("missing type")

    if t == "hello":
        v = msg.get("v")
        if v != PROTOCOL_VERSION:
            raise ProtocolError("unsupported protocol version")
        dev_id = _str(msg, "id", 64)
        if not _ID_RE.match(dev_id):
            raise ProtocolError("bad device id")
        token = msg.get("token", "")
        cred = msg.get("cred", "")
        if (not isinstance(token, str) or len(token) > 128 or not isinstance(cred, str) or len(cred) > 128
                or not (token or cred)):
            raise ProtocolError("missing credentials")
        return {"t": t, "token": token, "cred": cred, "id": dev_id,
                "name": (_str(msg, "name", 64).strip() or "iPhone")}
    if t == "ping":
        return {"t": t, "ts": _num(msg, "ts", 0, 1e15)}
    if t == "mv":
        return {"t": t, "dx": _num(msg, "dx", -5000, 5000), "dy": _num(msg, "dy", -5000, 5000),
                "dt": _num(msg, "dt", 0, 1000, 16)}
    if t == "sc":
        return {"t": t, "dx": _num(msg, "dx", -5000, 5000, 0), "dy": _num(msg, "dy", -5000, 5000, 0)}
    if t == "zoom":
        mode = msg.get("m", "screen")
        if mode not in ("screen", "app"):
            raise ProtocolError("bad zoom mode")
        return {"t": t, "d": _num(msg, "d", -5000, 5000, 0), "m": mode}
    if t == "bt":
        if msg.get("b") not in ("l", "r", "m") or msg.get("a") not in ("down", "up", "click"):
            raise ProtocolError("bad button message")
        return {"t": t, "b": msg["b"], "a": msg["a"]}
    if t == "key":
        k = msg.get("k")
        a = msg.get("a", "press")
        if k not in KEY_NAMES or a not in ("press", "down", "up"):
            raise ProtocolError("bad key")
        return {"t": t, "k": k, "a": a}
    if t == "combo":
        keys = msg.get("keys")
        if (not isinstance(keys, list) or not 1 <= len(keys) <= MAX_COMBO
                or any(k not in KEY_NAMES for k in keys)):
            raise ProtocolError("bad combo")
        return {"t": t, "keys": list(keys)}
    if t == "txt":
        s = _str(msg, "s", MAX_TEXT)
        if not s:
            raise ProtocolError("empty text")
        return {"t": t, "s": s}
    if t == "media":
        if msg.get("k") not in MEDIA_NAMES:
            raise ProtocolError("bad media key")
        return {"t": t, "k": msg["k"]}
    if t == "cfg":
        out: Dict[str, Any] = {"t": t}
        ranges = {"sens": (0.1, 6), "accel": (0, 1.5), "smooth": (0, 0.9),
                  "maxSpeed": (500, 20000), "scroll": (0.1, 10)}
        for k, (lo, hi) in ranges.items():
            if k in msg:
                out[k] = _num(msg, k, lo, hi)
        return out
    if t in ("kick", "unpair"):
        return {"t": t, "id": _str(msg, "id", 64)}
    if t == "display":
        a = msg.get("a")
        if a not in ("get", "set", "keep", "revert"):
            raise ProtocolError("bad display action")
        out = {"t": t, "a": a}
        if a == "set":
            if msg.get("o") not in ORIENTATIONS:
                raise ProtocolError("bad orientation")
            out["o"] = msg["o"]
        return out
    if t == "take":
        return {"t": t}
    if t == "bye":
        return {"t": t}
    raise ProtocolError("unknown message type")
