"""Local IPv4 discovery."""
from __future__ import annotations

import ipaddress
import re
import socket
import subprocess
import sys
from typing import List


def _usable(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.version == 4 and a.is_private and not a.is_loopback and not a.is_link_local


def detect_local_ip() -> str:
    """IPv4 of the interface that owns the default route (no packets are sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        if _usable(ip):
            return ip
    except OSError:
        pass
    finally:
        s.close()
    for ip in candidate_ips():
        return ip
    return "127.0.0.1"


def parse_addr_output(text: str) -> List[str]:
    """IPv4 addresses from `ip -4 -o addr` (Linux) or `ifconfig` (macOS) output."""
    return re.findall(r"\binet (?:addr:)?(\d{1,3}(?:\.\d{1,3}){3})", text)


def _from_commands() -> List[str]:
    cmds = {"linux": ["ip", "-4", "-o", "addr"], "darwin": ["ifconfig"]}
    cmd = next((c for k, c in cmds.items() if sys.platform.startswith(k)), None)
    if not cmd:
        return []
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout
        return parse_addr_output(out)
    except Exception:
        return []


def candidate_ips() -> List[str]:
    """All private IPv4 addresses of this machine (Wi-Fi, Ethernet, hotspot, USB tethering...)."""
    found: List[str] = []
    for ip in _from_commands():
        if _usable(ip) and ip not in found:
            found.append(ip)
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if _usable(ip) and ip not in found:
                found.append(ip)
    except OSError:
        pass
    return found


def resolve_host(configured: str = "") -> str:
    """The address to advertise: a saved choice only while it still exists on this machine, else auto-detect."""
    if configured and configured in candidate_ips():
        return configured
    return detect_local_ip()
