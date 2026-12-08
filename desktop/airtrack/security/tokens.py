"""Token generation/verification, rate limiting and local-network checks."""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import secrets
import time
from typing import Callable, Dict, Tuple


def generate_token() -> str:
    """256-bit-ish URL-safe random token from the OS CSPRNG."""
    return secrets.token_urlsafe(32)


def hash_credential(cred: str) -> str:
    """Only a hash of a device credential is ever written to disk."""
    return hashlib.sha256(cred.encode("utf-8")).hexdigest()


def verify_token(expected: str, supplied: object) -> bool:
    """Constant-time token comparison."""
    if not isinstance(supplied, str) or not expected:
        return False
    return hmac.compare_digest(expected.encode("utf-8"), supplied.encode("utf-8"))


def is_local_address(remote: str | None) -> bool:
    """True only for loopback, private (RFC1918/ULA) and link-local peers.

    This keeps the server from ever serving a public-internet peer even if the
    machine is accidentally port-forwarded.
    """
    if not remote:
        return False
    try:
        addr = ipaddress.ip_address(remote.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_loopback or addr.is_private or addr.is_link_local


class TokenBucket:
    """Classic token bucket. `rate` tokens/second, burst capacity `burst`."""

    def __init__(self, rate: float, burst: float, clock: Callable[[], float] = time.monotonic):
        self.rate = rate
        self.burst = burst
        self._clock = clock
        self._tokens = burst
        self._last = clock()

    def allow(self, cost: float = 1.0) -> bool:
        now = self._clock()
        self._tokens = min(self.burst, self._tokens + (now - self._last) * self.rate)
        self._last = now
        if self._tokens >= cost:
            self._tokens -= cost
            return True
        return False


class AuthThrottle:
    """Locks an IP out for `lockout` seconds after `max_failures` bad attempts."""

    def __init__(
        self,
        max_failures: int = 5,
        window: float = 60.0,
        lockout: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.max_failures = max_failures
        self.window = window
        self.lockout = lockout
        self._clock = clock
        self._state: Dict[str, Tuple[int, float, float]] = {}  # ip -> (fails, first, locked_until)

    def blocked(self, ip: str) -> bool:
        rec = self._state.get(ip)
        return bool(rec and rec[2] > self._clock())

    def failure(self, ip: str) -> None:
        now = self._clock()
        fails, first, locked = self._state.get(ip, (0, now, 0.0))
        if now - first > self.window:
            fails, first = 0, now
        fails += 1
        if fails >= self.max_failures:
            locked = now + self.lockout
            fails, first = 0, now
        self._state[ip] = (fails, first, locked)
        if len(self._state) > 512:  # bound memory
            self._state = {k: v for k, v in self._state.items() if v[2] > now}

    def success(self, ip: str) -> None:
        self._state.pop(ip, None)
