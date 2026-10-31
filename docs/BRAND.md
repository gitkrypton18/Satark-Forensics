# Brand and logo

Source: the SATARK FORENSICS Teal/Emerald logo pack (`F:\HACKHATHONS\SATARK_FORENSICS_Teal_Emerald_Logo_Pack`, outside the repository). The pack is raster only (five RGB PNGs on a near-black background, no transparency), so the web assets are rebuilt from it. The 3.5 MB originals are not committed.

## The mark
An eye inside a stylised "R" shield, with a two-tone teal-emerald gradient; wordmark "SATARK" in teal and "FORENSICS" in light grey. It is designed for dark backgrounds, which matches the app (dark theme only).

| Colour | Hex | Use |
|---|---|---|
| Brand teal (primary) | `#00d0a0` | `--primary`, `--accent`, `--ring`, buttons, active states |
| Emerald | `#00c090` | Logo gradient end, matrix intro |
| Cyan | `#00f0e0` | Logo gradient start, highlights, intro glow |
| Grey | `#a9b3b0` | "FORENSICS" line |
| Background | `#050a0d` | Icon tile and social image |

In the theme these are `oklch(0.76 0.15 169)` (primary/accent/ring/chart) and `oklch(0.86 0.15 186)` (light). Components use the `primary` token, not Tailwind's `emerald-*`, so a future colour change is one edit in `frontend/app/globals.css`.

## Assets (all derived, all committed)
| File | Format | Used for |
|---|---|---|
| `frontend/public/brand/mark.svg` | SVG (traced) | Emblem: collapsed sidebar, header, loader |
| `frontend/public/brand/lockup.svg` | SVG | Emblem + wordmark side by side: sidebar, landing hero |
| `frontend/public/brand/stacked.svg` | SVG | Emblem above wordmark: login and sign-up |
| `frontend/public/brand/mark-white.svg` | SVG | Single-colour mark for light backgrounds, print and exported reports |
| `frontend/app/icon.png` | 512 PNG | Browser/app icon (bordered dark tile) |
| `frontend/app/apple-icon.png` | 180 PNG | Apple touch icon (opaque) |
| `frontend/app/favicon.ico` | 48/32/16 | Favicon (16 px is the bare mark; a border is unreadable that small) |
| `frontend/app/opengraph-image.png` | 1200×630 | Link-preview image |

React components live in `frontend/components/brand/logo.tsx` (`Logo`, `Lockup`, `Stacked`). Size them with a height class (for example `h-8`); width follows from the aspect ratio.

## Usage rules
- Dark backgrounds use the coloured logo. Use `mark-white.svg` (or `<Logo white />`) on light paper.
- Keep clear space of at least half the emblem's height on every side.
- Do not stretch, recolour, outline or re-type the wordmark; its lettering is custom and must stay an image.
- Minimum size: the emblem at 24 px high, the lockup at 28 px high.

## Why not the pack's own crops
`02_square_app_icon` is cut off at the bottom and not square, `03_horizontal_logo` clips the "K" at the right edge, and `04_monochrome_emblem` is off-centre and low resolution. The icons, lockup and white mark are therefore generated from `01_primary_logo` (2400×1629) instead.

## How the vectors were made
The emblem, wordmark and sub-line are traced separately (each keeps its colour) with `potracer`, then recomposed into the stacked and horizontal lockups. Tracing a gradient logo is an approximation: edges are crisp at any size, but fine shading inside the mark is a flat two-colour gradient. If you later receive the designer's original vector files, replace the four SVGs and keep the file names.

To rebuild (needs `pip install Pillow numpy potracer`):

```bash
python tools/brand/build_brand.py --src "<logo pack folder>" --out <work folder>
python tools/brand/gen_icons.py <work folder> frontend/app
cp <work folder>/mark.svg <work folder>/mark-white.svg <work folder>/stacked.svg <work folder>/lockup.svg frontend/public/brand/
```

Rebuilding from the same pack reproduces the committed SVGs byte for byte (checked 2026-10-31).
