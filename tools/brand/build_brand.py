"""Build web-ready brand assets (traced SVGs + transparent PNG sources) from the supplied logo pack.

The logo pack is raster-only, so the emblem, wordmark and sub-line are traced to vector paths
separately (each keeps its own colour). Needs Pillow, numpy and potracer:
    pip install Pillow numpy potracer
    python tools/brand/build_brand.py --src <logo pack folder> --out <work folder>
Then run gen_icons.py. See docs/BRAND.md.
"""
import argparse
from pathlib import Path

import numpy as np
import potrace
from PIL import Image, ImageDraw

SRC = Path(".")  # set from --src in main()
CYAN, EMERALD, GREY = "#00f0e0", "#00c090", "#a9b3b0"


def keyed(im, lo=14, hi=150):
    """Near-black background -> transparent; colour un-premultiplied so edges have no dark fringe."""
    a = np.asarray(im.convert("RGB")).astype(float)
    lum = a.max(axis=2)
    alpha = np.clip((lum - lo) / (hi - lo), 0, 1)
    col = np.clip(np.where(alpha[..., None] > 0, a / np.maximum(alpha[..., None], 1e-3), 0), 0, 255)
    return Image.fromarray(np.dstack([col, alpha * 255]).astype("uint8"), "RGBA")


def bbox_of(im, thr=20):
    return im.split()[3].point(lambda v: 255 if v > thr else 0).getbbox()


def tight(im, pad=0):
    b = bbox_of(im)
    return im.crop((max(b[0] - pad, 0), max(b[1] - pad, 0), b[2] + pad, b[3] + pad))


def trace(im, turd=24, alphamax=0.9, opt=0.35, scale=2):
    """Trace the alpha channel of `im` to SVG path data (coordinates in im's pixel space)."""
    alpha = np.asarray(im.split()[3])
    big = Image.fromarray(alpha).resize((im.width * scale, im.height * scale), Image.LANCZOS)
    bitmap = potrace.Bitmap(np.asarray(big) <= 127)  # potracer traces the dark (False-as-light) pixels
    plist = bitmap.trace(turdsize=turd * scale * scale, alphamax=alphamax, opticurve=True, opttolerance=opt)
    f = lambda p: f"{p.x / scale:.1f} {p.y / scale:.1f}"
    d = []
    for curve in plist:
        d.append(f"M{f(curve.start_point)}")
        for seg in curve.segments:
            if seg.is_corner:
                d.append(f"L{f(seg.c)}L{f(seg.end_point)}")
            else:
                d.append(f"C{f(seg.c1)} {f(seg.c2)} {f(seg.end_point)}")
        d.append("Z")
    return "".join(d)


def row_runs(im, thr=20):
    prof = (np.asarray(im.split()[3]) > thr).sum(axis=1)
    runs, start = [], None
    for y, v in enumerate(prof):
        if v and start is None:
            start = y
        elif not v and start is not None:
            runs.append((start, y))
            start = None
    if start is not None:
        runs.append((start, len(prof)))
    return runs


def svg(w, h, body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="Satark Forensics">'
            f"<defs>{defs}</defs>{body}</svg>")


def gradient(gid, w, h):
    return (f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{w}" y2="{h}">'
            f'<stop offset="0" stop-color="{CYAN}"/><stop offset="1" stop-color="{EMERALD}"/></linearGradient>')


def main(src: Path, out: Path):
    global SRC
    SRC = src
    out.mkdir(parents=True, exist_ok=True)
    primary = keyed(Image.open(SRC / "01_primary_logo.png"))
    runs = row_runs(primary)
    print("row runs in primary logo:", runs)
    emblem_end = runs[0][1]
    # runs: emblem, SATARK, FORENSICS (merge any small intra-glyph runs)
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] < 8:
            merged[-1] = (merged[-1][0], r[1])
        else:
            merged.append(r)
    print("merged:", merged)
    (e0, e1), (s0, s1), (f0, f1) = merged[:3]
    W = primary.width

    def layer(y0, y1):
        im = primary.crop((0, y0, W, y1))
        b = bbox_of(im)
        return im.crop(b), (b[0], y0 + b[1])

    emblem, (ex, ey) = layer(e0, e1)
    word, (wx, wy) = layer(s0, s1)
    sub, (sx, sy) = layer(f0, f1)

    # ---- transparent PNGs
    tight(primary).save(out / "stacked_full.png")
    emblem.save(out / "mark_full.png")

    # ---- mark.svg
    mw, mh = emblem.size
    mark_d = trace(emblem)
    svg_mark = svg(mw, mh, f'<path fill="url(#g)" fill-rule="evenodd" d="{mark_d}"/>', gradient("g", mw, mh))
    (out / "mark.svg").write_text(svg_mark, encoding="utf-8")
    # white mark for light backgrounds / reports
    (out / "mark-white.svg").write_text(svg(mw, mh, f'<path fill="#ffffff" fill-rule="evenodd" d="{mark_d}"/>'), encoding="utf-8")

    # ---- stacked.svg: positions from the original, shifted to the tight bounding box
    word_d, sub_d = trace(word), trace(sub)
    x0 = min(ex, wx, sx)
    x1 = max(ex + mw, wx + word.width, sx + sub.width)
    y0 = ey
    y1 = sy + sub.height
    sw, sh = x1 - x0, y1 - y0
    body = (f'<g transform="translate({ex - x0} {ey - y0})"><path fill="url(#g)" fill-rule="evenodd" d="{mark_d}"/></g>'
            f'<g transform="translate({wx - x0} {wy - y0})"><path fill="url(#g2)" fill-rule="evenodd" d="{word_d}"/></g>'
            f'<g transform="translate({sx - x0} {sy - y0})"><path fill="{GREY}" fill-rule="evenodd" d="{sub_d}"/></g>')
    defs = gradient("g", mw, mh) + gradient("g2", word.width, word.height)
    (out / "stacked.svg").write_text(svg(sw, sh, body, defs), encoding="utf-8")
    print("stacked viewBox", sw, sh)

    # ---- horizontal lock-up: mark left, wordmark + sub-line right, a thin divider between
    gap = round(mh * 0.16)
    tw = max(word.width, sub.width)
    block_h = word.height + round(word.height * 0.55) + sub.height
    scale_text = mh * 0.62 / block_h          # text block is ~62% of the mark's height, as in the board
    word_w, word_h = word.width * scale_text, word.height * scale_text
    sub_w, sub_h = sub.width * scale_text, sub.height * scale_text
    text_w = max(word_w, sub_w)
    inter = word_h * 0.55
    text_h = word_h + inter + sub_h
    ty = (mh - text_h) / 2
    tx = mw + gap * 2
    total_w = tx + text_w
    # centre the shorter sub-line under the wordmark
    sub_x = tx + (text_w - sub_w) / 2
    word_x = tx + (text_w - word_w) / 2
    divider = f'<rect x="{mw + gap:.1f}" y="{mh * 0.12:.1f}" width="{max(mh * 0.006, 1):.1f}" height="{mh * 0.76:.1f}" fill="#3a4442"/>'
    body = (f'<path fill="url(#g)" fill-rule="evenodd" d="{mark_d}"/>{divider}'
            f'<g transform="translate({word_x:.1f} {ty:.1f}) scale({scale_text:.4f})"><path fill="url(#g2)" fill-rule="evenodd" d="{word_d}"/></g>'
            f'<g transform="translate({sub_x:.1f} {ty + word_h + inter:.1f}) scale({scale_text:.4f})"><path fill="{GREY}" fill-rule="evenodd" d="{sub_d}"/></g>')
    (out / "lockup.svg").write_text(svg(round(total_w), mh, body, defs), encoding="utf-8")
    print("lockup viewBox", round(total_w), mh)
    for n in ("mark.svg", "mark-white.svg", "stacked.svg", "lockup.svg"):
        print(f"{n:16}{(out / n).stat().st_size / 1024:7.1f} KB")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, required=True, help="folder containing 01_primary_logo.png")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    main(args.src, args.out)
