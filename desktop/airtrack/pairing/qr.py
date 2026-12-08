"""Pairing URL + QR code generation (free `qrcode` library)."""
from __future__ import annotations

import io
from urllib.parse import quote


def build_pairing_url(ip: str, port: int, token: str) -> str:
    return f"http://{ip}:{port}/?t={quote(token, safe='')}"


def make_qr_image(url: str, box_size: int = 8, border: int = 2):
    import qrcode
    from qrcode.constants import ERROR_CORRECT_M

    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, box_size=box_size, border=border)
    qr.add_data(url)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


def ascii_qr(url: str) -> str:
    import qrcode

    qr = qrcode.QRCode(border=1)
    qr.add_data(url)
    qr.make(fit=True)
    buf = io.StringIO()
    qr.print_ascii(out=buf, invert=True)
    return buf.getvalue()
