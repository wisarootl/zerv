# zerv brand

Source of truth for design decisions: color system, mark geometry, tagline, design constants. Generator tooling lives in [`README.md`](./README.md). Change a value here first, then regenerate.

Locked 2026-08-20 through companion-screen review (screens v17–v29).

## Mark

The mark is a lightning bolt that reads as a `Z`, leaning left. Every arm runs out to a sharp point, and the middle is the heaviest part. Source of truth is [`gen_mark.py`](./gen_mark.py), which holds the corner points of every drawing. Never edit an SVG by hand. Change a point, then regenerate.

The thin tail beside each arm cannot be drawn at icon sizes, so the mark has three drawings (picked 2027-01-02):

| Drawing | Used at                                                                | Tail                                                         |
| ------- | ---------------------------------------------------------------------- | ------------------------------------------------------------ |
| Edge    | the mark, big lockups, OG card, 180px touch icon, 256px and 512px PNGs | a thin line with a wide gap beside it                        |
| Crease  | 64px, 96px and 128px PNG files, one outline per size                   | thicker as the icon shrinks, so the gap becomes a narrow cut |
| Bolt    | small lockups, and 16px to 48px icons with extra thickness per size    | joined to the center bar, with no gap                        |

- Each drawing is one continuous outline of straight edges and circular arcs. The bottom half is the top half turned 180° about the center `128 128`
- The outer tips and the line of the tail's outer edge stay the same in every drawing. Every tip stays sharp at every size
- Geometry: viewBox `12 18 232 220`, cropped tight to ink. Ratios below are ink-height ratios

## Color system

One accent family + warm neutrals. No second hue.

### Accent — fixed, never changes

- `gold #FBBF24` — pale gold. The mark, favicon mark, interactive accents. **Single hex in both light and dark mode** (9.9:1 on `dark`, deliberate: one color = simpler brand; the glare of gold-on-dark is acceptable)

### Neutrals

- `ink #16232B` — ink on light: wordmark, body text on light surfaces
- `ink-dark #F2F5F7` — ink on dark: wordmark, body text on dark surfaces
- `paper #F7F5F0` — light mode surface
- `dark #12212A` — dark mode surface, favicon square
- `glow-light #FFFFFF` / `glow-dark #1B3242` — radial glow: OG card center wash
- `tag-ink #5C6B74` on light / `#A8B7C0` on dark — OG tagline, secondary text

### Rules

- Gold = brand + interactive. Neutrals = words and surfaces
- Gold on `paper` is ~1.7:1 — fine for the mark (large shape), never for text. Text stays `ink`/`ink-dark`
- Surfaces are tinted near-neutrals, never pure `#000000`/`#FFFFFF`
- Mark renders in `gold` unchanged on any surface, no color variants. Small icons use their own drawings (see Mark)

## Typography

- Wordmark font: **Sora, wght 600**, lowercase `zerv` — geometric, slightly futuristic; pairs with the lightning mark. Bundled as `fonts/Sora.ttf` (variable), instantiated at 600, outlines only in committed assets
- OG tagline: Sora 500
- Docs/UI body font: decided in Phase 2 (docs site), not here

## Tagline

Two versions, one voice. Locked 2026-08-20 (screens v30–v31, category survey: dunamai/GitVersion sell derivation, "automatically" is semantic-release's claim — never use it). Never paraphrase, never add a third.

**Card** (OG card, README subtitle, anywhere the logo appears):

```
Dynamic versioning from git. Every commit gets its version.
```

**Metadata** (`rust/Cargo.toml`/`python/pyproject.toml` description, GitHub About):

```
Dynamic versioning from git. Every commit gets its version. Keep semantic-release on main. Let zerv prerelease every other branch.
```

Card stays tool-rival-free; metadata carries the semantic-release keyword as partner, not rival ("Keep… on main" presumes the reader already runs it).

## Design constants

- Lockup: mark ink height = 1.65 × text ink height, gap = 0.22 × mark height, mark optically centered on x-height midline (ratio picked on cropped seed, screen v29)
- Small lockup: the same layout with the plain Bolt, for heights of 48px and below, such as the docs navbar (28px)
- Favicon: 512 grid, dark `#12212A` rounded square (rx 115), mark 355.3 units wide and centered, so it fills 69% of the square (picked screen v32)
- Favicon thickness: the Bolt gets extra gold around its outline, as a share of the long stroke's width (22.2 units): 16px +45%, 24px +25%, 32px +15%, 48px +5%. The thickened Bolt is then scaled back to the plain mark's width. Crease and Edge get no extra thickness (picked 2027-01-02)
- `favicon.ico` holds 16px, 24px, 32px and 48px only, because a host may shrink the largest entry for the small sizes. 64px, 96px and 128px are PNG files only
- Apple-touch: the favicon square with Edge (rx 115 ≈ iOS corner mask, no extra headroom needed)
- OG card: lockup 640w, tagline one line fit to 960w, gap 56 (tagline size picked screen v33)
- Never shrink Edge or Crease to 48px or below, because the gap beside the tail breaks up into specks. Use the favicon PNG of that size or the small lockup

## Asset usage

README logo URLs will point at `cdn.jsdelivr.net` (raw GitHub SVGs are blocked in `<img>` on PyPI — same convention as bakefile). Applied in Phase 3 (README shrink).
