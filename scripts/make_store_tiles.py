"""Draw the tiles and taskbar icons the Microsoft Store package needs, from the app icon.

Run from the repo root:  python scripts/make_store_tiles.py
Needs Pillow. The background behind the tiles is set in installer/msix/AppxManifest.xml.
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "installer" / "msix" / "Assets"


def tile(logo: Image.Image, w: int, h: int, share: float) -> Image.Image:
    """The logo centred on a transparent w x h tile, `share` of the shorter side."""
    side = round(min(w, h) * share)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    img.alpha_composite(logo.resize((side, side), Image.LANCZOS), ((w - side) // 2, (h - side) // 2))
    return img


if __name__ == "__main__":
    logo = Image.open(ROOT / "src" / "synvox_invoice" / "assets" / "synvox_icon.png").convert("RGBA")
    OUT.mkdir(parents=True, exist_ok=True)
    for name, w, h, share in (("StoreLogo", 50, 50, 1), ("Square44x44Logo", 44, 44, 1),
                              ("Square150x150Logo", 150, 150, 0.72), ("Wide310x150Logo", 310, 150, 0.72)):
        for scale in (100, 200):
            tile(logo, w * scale // 100, h * scale // 100, share).save(OUT / f"{name}.scale-{scale}.png", optimize=True)
    for px in (16, 24, 32, 48, 256):  # taskbar, Start and Explorer; "unplated" keeps Windows from adding a square behind
        icon = tile(logo, px, px, 1)
        icon.save(OUT / f"Square44x44Logo.targetsize-{px}.png", optimize=True)
        icon.save(OUT / f"Square44x44Logo.targetsize-{px}_altform-unplated.png", optimize=True)
    print(f"{len(list(OUT.glob('*.png')))} images in {OUT.relative_to(ROOT)}")
