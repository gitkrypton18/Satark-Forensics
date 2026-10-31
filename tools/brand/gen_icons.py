"""Raster brand assets (icons, favicon, social image) from the transparent mark and stacked logo.

Usage: python tools/brand/gen_icons.py <work folder from build_brand.py> frontend/app
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

work = Path(sys.argv[1])      # directory containing mark_full.png and stacked_full.png
app = Path(sys.argv[2])       # frontend/app (Next.js file-convention icons)
BG, BORDER = (5, 10, 13), (0, 208, 160)

mark = Image.open(work / "mark_full.png")
stacked = Image.open(work / "stacked_full.png")


def fit(im, box, supersample=1):
    im = im.copy()
    im.thumbnail(box, Image.LANCZOS)
    return im


def tile(size, pad=0.17, radius=0.22, opaque=False, border=True):
    scale = 4  # draw big, then downsample for smooth edges
    s = size * scale
    t = Image.new("RGBA", (s, s), BG + (255,) if opaque else (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    if not opaque:
        d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * radius), fill=BG + (255,))
    if border and size >= 32:
        w = max(scale, s // 40)
        d.rounded_rectangle((w // 2, w // 2, s - 1 - w // 2, s - 1 - w // 2), radius=int(s * radius), outline=BORDER + (255,), width=w)
    m = fit(mark, (int(s * (1 - 2 * pad)),) * 2)
    t.alpha_composite(m, ((s - m.width) // 2, (s - m.height) // 2))
    return t.resize((size, size), Image.LANCZOS)


tile(512).save(app / "icon.png", optimize=True)
tile(180, pad=0.15, opaque=True).convert("RGB").save(app / "apple-icon.png", optimize=True)
# favicon: bordered tiles at 32/48, tile-less bold mark at 16 (a border is mud at that size)
sizes = [tile(48), tile(32), tile(16, pad=0.04, border=False)]
sizes[0].save(app / "favicon.ico", format="ICO", sizes=[(48, 48), (32, 32), (16, 16)], append_images=sizes[1:])

# social preview 1200x630: stacked logo centred on the brand background
og = Image.new("RGB", (1200, 630), BG)
logo = fit(stacked, (760, 470))
canvas = og.convert("RGBA")
canvas.alpha_composite(logo, ((1200 - logo.width) // 2, (630 - logo.height) // 2))
canvas.convert("RGB").save(app / "opengraph-image.png", optimize=True)

for n in ("icon.png", "apple-icon.png", "favicon.ico", "opengraph-image.png"):
    print(f"{n:22}{(app / n).stat().st_size / 1024:7.1f} KB")
