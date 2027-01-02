"""Generate the mark's drawings: the big mark and the small icons' own outlines.

Every drawing is ONE continuous outline of straight edges + circular arcs. Half
of it is listed here; the other half is the same points turned 180 deg about
CENTER. The drawings differ only in TAILS. Design decisions live in BRAND.md.

Output format (svg > g > path) is what gen_lockup/gen_favicons/gen_og read.
Run: python3 gen_mark.py  (stdlib only)
"""

from pathlib import Path

FILL = "#FBBF24"
CACHE = Path(".cache")
VIEW_BOX = "12 18 232 220"  # cropped tight to ink
WIDTH, HEIGHT = VIEW_BOX.split()[2:]
CENTER = 128
CORNER_R = 1.67
TAIL_R = 1.0

# (x, y) is the end of a straight edge, (x, y, r) the end of an arc of radius r.
START = (14.34, 18.13)
ARM_TIP = (12.59, 20.92, CORNER_R)
BAR_TIP = [(13.43, 132.89), (12.99, 136.06, CORNER_R)]

# Tail tip (edge, then arc), root (tail meets arm), elbow (inner corner on the bar).
TAILS = {
    "zerv-mark": [(114.87, 106.74), (117.10, 104.27, CORNER_R), (72.98, 61.66), (166.48, 111.38)],
    "mark-128": [(115.92, 107.62), (117.30, 106.19, TAIL_R), (81.10, 65.98), (160.56, 112.21)],
    "mark-96": [(117.09, 108.61), (118.57, 107.28, TAIL_R), (98.87, 78.08), (152.66, 113.32)],
    "mark-64": [(118.71, 109.96), (120.34, 109.02, TAIL_R), (117.83, 94.80), (146.74, 114.15)],
    "mark-bolt": [(127, 116.92)],
}


def turned(point):
    x, y, *r = point
    return (2 * CENTER - x, 2 * CENTER - y, *r)


def command(point):
    x, y, *r = point
    arc = f"A {r[0]} {r[0]} 0 0 0" if r else "L"
    return f"{arc} {x:.2f} {y:.2f}"


def outline(tail):
    half = [ARM_TIP, *tail, *BAR_TIP]
    ring = [*half, turned(START), *map(turned, half)]
    return " ".join([f"M {START[0]} {START[1]}", *map(command, ring), "Z"])


def main():
    CACHE.mkdir(exist_ok=True)
    for name, tail in TAILS.items():
        out = CACHE / f"{name}.svg"
        out.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{VIEW_BOX}" '
            f'width="{WIDTH}" height="{HEIGHT}">\n'
            "<g>\n"
            f'<path fill="{FILL}" d="{outline(tail)}"/>\n'
            "</g>\n"
            "</svg>\n"
        )
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
