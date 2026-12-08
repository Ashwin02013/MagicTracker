"""Persistent desktop configuration (JSON file in the user's profile)."""
from __future__ import annotations

import json
import os
import socket
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List

from ..security.tokens import generate_token, hash_credential, verify_token

DEFAULT_PORT = 8765


def config_dir() -> Path:
    override = os.environ.get("AIRTRACK_HOME")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home())
        old = Path(base) / "AirTrack"  # keep paired phones and settings from before the rename
        return old if old.is_dir() else Path(base) / "MagicTracker"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "airtrack"


@dataclass
class Settings:
    port: int = DEFAULT_PORT
    token: str = field(default_factory=generate_token)
    device_name: str = field(default_factory=lambda: socket.gethostname() or "Windows PC")
    host_ip: str = ""  # empty = auto-detect
    start_minimized: bool = False
    firewall_asked: bool = False  # the one-time "allow phone connections" prompt was shown (Windows)
    keep_in_tray: bool = False  # closing the window quits; True = keep running in the tray
    # device id -> {"name","first_seen","last_seen"}
    paired: Dict[str, dict] = field(default_factory=dict)
    revoked: List[str] = field(default_factory=list)

    def regenerate_token(self) -> None:
        """New token; invalidates every previously issued pairing link."""
        self.token = generate_token()
        self.revoked.clear()
        for rec in self.paired.values():  # everyone must scan the new code again
            rec.pop("cred_hash", None)

    def rotate_pairing_token(self) -> None:
        """New QR/pairing token only; phones that already hold a device credential stay connected."""
        self.token = generate_token()

    # ---- roles and per-device credentials -------------------------------------
    def role_of(self, device_id: str) -> str:
        rec = self.paired.get(device_id)
        return rec.get("role", "trusted") if rec else "guest"

    def ensure_owner(self) -> None:
        """The earliest paired device is the owner if nobody holds that role."""
        if not self.paired or any(r.get("role") == "owner" for r in self.paired.values()):
            return
        first = min(self.paired, key=lambda k: self.paired[k].get("first_seen", 0))
        self.paired[first]["role"] = "owner"

    def issue_credential(self, device_id: str) -> str:
        """Create a fresh per-device secret (returned once; only its hash is stored)."""
        cred = generate_token()
        self.paired[device_id]["cred_hash"] = hash_credential(cred)
        return cred

    def check_credential(self, device_id: str, cred: object) -> bool:
        rec = self.paired.get(device_id)
        if not rec or not isinstance(cred, str) or not rec.get("cred_hash"):
            return False
        return verify_token(rec["cred_hash"], hash_credential(cred))

    def touch_device(self, device_id: str, name: str) -> None:
        now = int(time.time())
        rec = self.paired.get(device_id)
        if rec is None:
            owner_exists = any(r.get("role") == "owner" for r in self.paired.values())
            self.paired[device_id] = {"name": name, "first_seen": now, "last_seen": now,
                                      "role": "trusted" if owner_exists else "owner"}
        else:
            rec["name"] = name
            rec["last_seen"] = now

    def revoke_device(self, device_id: str) -> None:
        self.paired.pop(device_id, None)
        if device_id not in self.revoked:
            self.revoked.append(device_id)


def _path(path: Path | None) -> Path:
    return path or (config_dir() / "config.json")


def load_settings(path: Path | None = None) -> Settings:
    p = _path(path)
    s = Settings()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        save_settings(s, p)
        return s
    if not isinstance(data, dict):
        return s
    if isinstance(data.get("port"), int) and 1024 <= data["port"] <= 65535:
        s.port = data["port"]
    if isinstance(data.get("token"), str) and len(data["token"]) >= 16:
        s.token = data["token"]
    for key in ("device_name", "host_ip"):
        if isinstance(data.get(key), str):
            setattr(s, key, data[key][:64])
    for key in ("start_minimized", "keep_in_tray", "firewall_asked"):
        if isinstance(data.get(key), bool):
            setattr(s, key, data[key])
    if isinstance(data.get("paired"), dict):
        s.paired = {k: v for k, v in data["paired"].items() if isinstance(v, dict)}
    if isinstance(data.get("revoked"), list):
        s.revoked = [x for x in data["revoked"] if isinstance(x, str)]
    s.ensure_owner()
    return s


def save_settings(s: Settings, path: Path | None = None) -> None:
    p = _path(path)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(asdict(s), fh, indent=2)
        os.replace(tmp, p)
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
    except OSError:
        pass  # config persistence is best-effort
