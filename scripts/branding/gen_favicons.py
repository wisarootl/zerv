# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow==13.0.0", "resvg-py==0.6.0"]
# ///
"""Generate favicons + standalone mark PNGs from the generated drawings
(.cache/*.svg, written by gen_mark.py; run it first).

favicon = dark rounded square + pale-gold mark. Each small size has its own
drawing, and the smallest ones are also drawn thicker.
Run: uv run gen_favicons.py
"""

import re
from pathlib import Path

import resvg_py  # ty: ignore[import-not-found]  # deptry: ignore[DEP001]
from PIL import Image  # ty: ignore[import-not-found]  # deptry: ignore[DEP001]

CACHE = Path(".cache")

DARK = "#12212A"
GOLD = "#FBBF24"
LONG_STROKE_WIDTH = 22.2
# size: (drawing, extra thickness as a share of the long stroke's width)
FAVICONS = {
    16: ("mark-bolt", 0.45),
    24: ("mark-bolt", 0.25),
    32: ("mark-bolt", 0.15),
    48: ("mark-bolt", 0.05),
    64: ("mark-64", 0),
    96: ("mark-96", 0),
    128: ("mark-128", 0),
}
ICO_SIZES = (16, 24, 32, 48)
APPLE_TOUCH = 180
MARK_PNGS = (256, 512)

# 512 design grid: ink-tight mark centered
CANVAS = 512
MARK_WIDTH = 355.3
RX = 115  # matches iOS corner mask, no extra headroom needed


def mark_path(drawing="zerv-mark"):
    src = Path(CACHE / f"{drawing}.svg").read_text()
    m = re.search(r'viewBox="([-\d. ]+)"', src)
    if m is None:
        raise ValueError(f"viewBox not found in .cache/{drawing}.svg")
    vb = m.group(1)
    vw, vh = float(vb.split()[2]), float(vb.split()[3])
    inner = src[src.index("<g") : src.rindex("</svg>")].rstrip()
    return vb, vw, vh, inner


def thicken(vb, inner, extra):
    x, y, w, h = map(float, vb.split())
    grow = LONG_STROKE_WIDTH * extra
    outlined = f'<g stroke="{GOLD}" stroke-width="{grow:g}" stroke-linejoin="round">\n{inner}\n</g>'
    vb = f"{x - grow / 2:g} {y - grow / 2:g} {w + grow:g} {h + grow:g}"
    return vb, w + grow, h + grow, outlined


def square_svg(drawing="zerv-mark", extra=0.0):
    vb, vw, vh, inner = mark_path(drawing)
    if extra:
        vb, vw, vh, inner = thicken(vb, inner, extra)
    w = MARK_WIDTH
    h = vh * w / vw
    x = (CANVAS - w) / 2
    y = (CANVAS - h) / 2
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CANVAS} {CANVAS}">\n'
        f'  <rect width="{CANVAS}" height="{CANVAS}" rx="{RX}" fill="{DARK}"/>\n'
        f'  <svg x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" viewBox="{vb}">\n'
        f"{inner}\n"
        "  </svg>\n"
        "</svg>\n"
    )


def mark_only_svg(size):
    vb, vw, vh, inner = mark_path()
    side = max(vw, vh)
    x = (side - vw) / 2
    y = (side - vh) / 2
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side} {side}" '
        f'width="{size}" height="{size}">\n'
        f'  <svg x="{x:.1f}" y="{y:.1f}" width="{vw:.1f}" height="{vh:.1f}" viewBox="{vb}">\n'
        f"{inner}\n"
        "  </svg>\n"
        "</svg>\n"
    )


def render(svg, out, width):
    out.write_bytes(resvg_py.svg_to_bytes(svg_string=svg, width=width, height=width))
    print(f"wrote {out} ({width}x{width})")


def main():
    CACHE.mkdir(exist_ok=True)
    icons = {s: CACHE / f"favicon-{s}.png" for s in FAVICONS}
    for s, (drawing, extra) in FAVICONS.items():
        render(square_svg(drawing, extra), icons[s], s)
    render(square_svg(), CACHE / "apple-touch-icon.png", APPLE_TOUCH)
    *smaller, largest = [Image.open(icons[s]) for s in ICO_SIZES]
    largest.save(CACHE / "favicon.ico", sizes=[(s, s) for s in ICO_SIZES], append_images=smaller)
    print(f"wrote {CACHE / 'favicon.ico'}")
    for s in MARK_PNGS:
        render(mark_only_svg(s), CACHE / f"zerv-mark-{s}.png", s)


if __name__ == "__main__":
    main()
