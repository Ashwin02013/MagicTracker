"""Regenerates every app icon from desktop/airtrack/assets/logo.png (needs Pillow)."""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = Image.open(ROOT / "desktop" / "airtrack" / "assets" / "logo.png").convert("RGBA")
BG = (13, 14, 16, 255)


def tile(size: int, fill: float = 0.72) -> Image.Image:
    im = Image.new("RGBA", (size, size), BG)
    c = int(size * fill)
    im.alpha_composite(SRC.resize((c, c), Image.LANCZOS), ((size - c) // 2, (size - c) // 2))
    return im.convert("RGB")


for out in (ROOT / "mobile" / "public" / "icons", ROOT / "desktop" / "airtrack" / "web" / "icons"):
    out.mkdir(parents=True, exist_ok=True)
    tile(192).save(out / "icon-192.png")
    tile(512).save(out / "icon-512.png")
    tile(180, 0.78).save(out / "apple-touch-icon.png")
    SRC.resize((256, 256), Image.LANCZOS).save(out / "logo.png")

big = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
big.alpha_composite(SRC.resize((232, 232), Image.LANCZOS), (12, 12))
big.save(ROOT / "desktop" / "airtrack" / "assets" / "airtrack.ico",
         sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icons written")
