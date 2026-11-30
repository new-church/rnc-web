"""
Builds every logo, icon and favicon from one drawing of the mark and the site's display font.

    python3 -m venv /tmp/brand-venv && /tmp/brand-venv/bin/pip install fonttools
    /tmp/brand-venv/bin/python scripts/brand/build.py

Needs `rsvg-convert` (Homebrew: librsvg) for the PNGs. Writes into public/brand/ and public/ (favicons).
The lettering is converted to outlines, so the SVGs look the same everywhere, with no font to load.
See docs/brand-logos.md for which file to use where.
"""

from __future__ import annotations

import struct
import subprocess
import tempfile
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
BRAND = ROOT / "public" / "brand"
PUBLIC = ROOT / "public"
FONT = ROOT / "node_modules/@fontsource/josefin-sans/files/josefin-sans-latin-600-normal.woff"

# Brand colours (src/styles/global.css).
VIOLET = "#2e1a47"  # --color-surface-inverse / violet-900
PAPER = "#fbf9f4"  # --color-surface-page
AURORA = [("0%", "#7c5cbf"), ("55%", "#d96ba0"), ("100%", "#e8a33d")]

# ---------------------------------------------------------------------------------------------------------------------
# The mark, drawn in a 237 x 161 box: the gabled church with its arched window of three lancets. Retraced from the
# original logo (logo-modernisation/uploads): the same roof pitch, short walls and three-light window.
# ---------------------------------------------------------------------------------------------------------------------
MARK_W, MARK_TOP, MARK_BOTTOM = 237.0, 2.5, 161.0
MARK_H = MARK_BOTTOM - MARK_TOP

HOUSE = "M108,10 Q118.5,-5 129,10 L232,127.5 Q237,133 237,138 L237,157 Q237,161 233,161 L4,161 Q0,161 0,157 L0,138 Q0,133 5,127.5 Z"
WINDOW = "M79,147 L79,96 Q79,68 118.5,37 Q158,68 158,96 L158,147 Z"
LANCETS = [
    "M84,143 L84,96 Q84,90 93,83.5 Q102,90 102,96 L102,143 Z",
    "M108,143 L108,70 Q108,54 118.5,47 Q129,54 129,70 L129,143 Z",
    "M135,143 L135,96 Q135,90 144,83.5 Q153,90 153,96 L153,143 Z",
]
# Small sizes (favicons, 16-48px): the same church, but the window is one larger arch of aurora glass. The three lancets
# and the paper frame are under a pixel wide at 16px and only blur.
GLYPH_WINDOW = "M73,146 L73,99 Q73,66 118.5,28 Q164,66 164,99 L164,146 Z"
# Outline variant: the house and window as strokes.
HOUSE_STROKE = 7
WINDOW_OUTLINE = "M76.75,149.25 L76.75,95.4 Q76.75,66.2 118.5,34.4 Q160.25,66.2 160.25,95.4 L160.25,149.25 Z"


def aurora_def(gid: str = "aurora") -> str:
    # One gradient across the whole window (not one per lancet), so the light runs through all three panes.
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in AURORA)
    return f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="84" y1="143" x2="153" y2="47">{stops}</linearGradient>'


def mark(style: str, gid: str = "aurora") -> str:
    """The mark's shapes (no <svg>), in mark units. style: colour | reversed | mono | outline."""
    glass = f"url(#{gid})"
    lancets = lambda fill: "".join(f'<path d="{d}" fill="{fill}"/>' for d in LANCETS)
    if style == "colour":  # violet church, paper window, aurora glass
        return f'<path d="{HOUSE}" fill="{VIOLET}"/><path d="{WINDOW}" fill="{PAPER}"/>' + lancets(glass)
    if style == "reversed":  # for dark backgrounds: paper church, the window open to the background, aurora glass
        return f'<path fill-rule="evenodd" d="{HOUSE} {WINDOW}" fill="{PAPER}"/>' + lancets(glass)
    if style.startswith("mono:"):  # one colour, open window
        c = style.split(":", 1)[1]
        return f'<path fill-rule="evenodd" d="{HOUSE} {WINDOW}" fill="{c}"/>' + lancets(c)
    if style == "glyph":
        return f'<path d="{HOUSE}" fill="{VIOLET}"/><path d="{GLYPH_WINDOW}" fill="{glass}"/>'
    if style == "outline":
        return (
            f'<path d="{HOUSE}" fill="none" stroke="{VIOLET}" stroke-width="{HOUSE_STROKE}" stroke-linejoin="round"/>'
            f'<path d="{WINDOW_OUTLINE}" fill="none" stroke="{VIOLET}" stroke-width="4.5" stroke-linejoin="round"/>'
            + lancets(glass)
        )
    raise ValueError(style)


def svg(width: float, height: float, body: str, defs: str = "", title: str = "Roseville New Church", extra: str = "") -> str:
    w, h = f"{width:.2f}".rstrip("0").rstrip("."), f"{height:.2f}".rstrip("0").rstrip(".")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{title}</title>{extra}" + (f"<defs>{defs}</defs>" if defs else "") + body + "</svg>\n"
    )


def place(x: float, y: float, k: float, inner: str) -> str:
    """Mark units → output: top-left of the mark's box at (x, y), scaled by k."""
    return f'<g transform="translate({x:.3f} {y:.3f}) scale({k:.5f}) translate(0 {-MARK_TOP})">{inner}</g>'


# ---------------------------------------------------------------------------------------------------------------------
# Lettering: Josefin Sans SemiBold (the site's display face), capitals, tracked out, converted to outlines.
# ---------------------------------------------------------------------------------------------------------------------
font = TTFont(FONT)
glyphs = font.getGlyphSet()
cmap = font.getBestCmap()
UPM = font["head"].unitsPerEm
CAP = font["OS/2"].sCapHeight / UPM  # cap height per em


def advance(text: str, size: float, tracking: float) -> float:
    widths = [glyphs[cmap[ord(c)]].width / UPM * size for c in text]
    return sum(widths) + tracking * size * (len(text) - 1)


def word(text: str, x: float, baseline: float, size: float, tracking: float, fill: str) -> str:
    """One line of capitals as a single path, starting at x on the given baseline."""
    pen = SVGPathPen(glyphs)
    pos = x
    for c in text:
        g = glyphs[cmap[ord(c)]]
        # Font units are y-up; SVG is y-down.
        g.draw(TransformPen(pen, (size / UPM, 0, 0, -size / UPM, pos, baseline)))
        pos += g.width / UPM * size + tracking * size
    return f'<path d="{pen.getCommands()}" fill="{fill}"/>'


def two_lines(size: float, tracking: float) -> tuple[float, float]:
    """'ROSEVILLE' over 'NEW CHURCH' with the same letter spacing. Returns the width of each line.
    (The original logo stretched both lines to one width; in a wide face like Josefin that leaves ROSEVILLE gappy.)"""
    return advance("ROSEVILLE", size, tracking), advance("NEW CHURCH", size, tracking)


def lockup_horizontal(style: str, text_fill: str) -> str:
    k = 1.0
    h = MARK_H * k
    cap = 0.225 * h  # cap height of each line
    size = cap / CAP
    tracking = 0.14
    gap_lines = 0.62 * cap
    gap_mark = 0.26 * h
    w1, width = two_lines(size, tracking)
    x = MARK_W * k + gap_mark
    # The two lines sit centred on the window (the mark's visual weight), not on the roof.
    block = 2 * cap + gap_lines
    top = (MARK_BOTTOM - MARK_TOP) * 0.60 - block / 2
    base1, base2 = top + cap, top + 2 * cap + gap_lines
    body = place(0, 0, k, mark(style)) + word("ROSEVILLE", x, base1, size, tracking, text_fill) + word("NEW CHURCH", x, base2, size, tracking, text_fill)
    return svg(x + width + 1, h, body, aurora_def())


def lockup_oneline(style: str, text_fill: str) -> str:
    k = 1.0
    h = MARK_H * k
    cap = 0.22 * h
    size = cap / CAP
    tracking = 0.12
    gap_mark = 0.28 * h
    x = MARK_W * k + gap_mark
    text = "ROSEVILLE NEW CHURCH"
    width = advance(text, size, tracking)
    baseline = h * 0.60 + cap / 2
    body = place(0, 0, k, mark(style)) + word(text, x, baseline, size, tracking, text_fill)
    return svg(x + width + 1, h, body, aurora_def())


def lockup_stacked(style: str, text_fill: str) -> str:
    k = 1.0
    cap = 0.16 * MARK_H
    size = cap / CAP
    tracking = 0.14
    gap_lines = 0.62 * cap
    gap_mark = 0.9 * cap
    w1, width = two_lines(size, tracking)
    total_w = max(width, MARK_W * k)
    mx = (total_w - MARK_W * k) / 2
    tx1, tx = (total_w - w1) / 2, (total_w - width) / 2
    base1 = MARK_H * k + gap_mark + cap
    base2 = base1 + gap_lines + cap
    body = place(mx, 0, k, mark(style)) + word("ROSEVILLE", tx1, base1, size, tracking, text_fill) + word("NEW CHURCH", tx, base2, size, tracking, text_fill)
    return svg(total_w, base2 + 1, body, aurora_def())


# ---------------------------------------------------------------------------------------------------------------------
# Square icons. The mark is centred in the square and sized so its corners sit inside the circle that Google, Android
# and others crop icons to (r = `radius` x half the square).
# ---------------------------------------------------------------------------------------------------------------------
def square_icon(size: float, style: str, background: str | None, radius: float, rounded: float = 0, extra: str = "") -> str:
    half_diag = ((MARK_W / 2) ** 2 + (MARK_H / 2) ** 2) ** 0.5
    k = radius * size / 2 / half_diag
    x = (size - MARK_W * k) / 2
    # A hair above centre: the roof's empty corners make a centred triangle look low.
    y = (size - MARK_H * k) / 2 - 0.015 * size
    bg = f'<rect width="{size}" height="{size}" rx="{rounded * size}" fill="{background}"/>' if background else ""
    return svg(size, size, bg + place(x, y, k, mark(style)), aurora_def(), extra=extra)


def favicon_svg() -> str:
    # Transparent, so it sits on whatever the tab or results page is. In a dark browser theme the violet church would
    # vanish on a dark tab, so there it is drawn in paper instead.
    style = (
        "<style>@media (prefers-color-scheme: dark){.h{fill:" + PAPER + "}}</style>"
    )
    half_diag = ((MARK_W / 2) ** 2 + (MARK_H / 2) ** 2) ** 0.5
    size = 48.0
    k = 0.98 * size / 2 / half_diag
    x = (size - MARK_W * k) / 2
    y = (size - MARK_H * k) / 2 - 0.015 * size
    inner = f'<path class="h" d="{HOUSE}" fill="{VIOLET}"/><path d="{GLYPH_WINDOW}" fill="url(#aurora)"/>'
    return svg(size, size, place(x, y, k, inner), aurora_def(), extra=style)


# ---------------------------------------------------------------------------------------------------------------------
def write(path: Path, text: str) -> None:
    path.write_text(text)
    print("wrote", path.relative_to(ROOT))


def png(svg_text: str, out: Path, width: int, height: int | None = None) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
        f.write(svg_text)
    args = ["rsvg-convert", "-w", str(width)] + (["-h", str(height)] if height else []) + [f.name, "-o", str(out)]
    subprocess.run(args, check=True)
    print("wrote", out.relative_to(ROOT), f"{width}px")


def ico(pngs: list[Path], out: Path) -> None:
    """A real multi-size .ico (PNG-compressed entries, which every current browser reads)."""
    data = [p.read_bytes() for p in pngs]
    sizes = [struct.unpack(">II", d[16:24]) for d in data]
    header = struct.pack("<HHH", 0, 1, len(data))
    offset = 6 + 16 * len(data)
    entries = b""
    for (w, h), d in zip(sizes, data):
        entries += struct.pack("<BBBBHHII", w % 256, h % 256, 0, 0, 1, 32, len(d), offset)
        offset += len(d)
    out.write_bytes(header + entries + b"".join(data))
    print("wrote", out.relative_to(ROOT))


def main() -> None:
    # Mark on its own: tight box, no padding.
    defs = aurora_def()
    write(BRAND / "rnc-icon-colour.svg", svg(MARK_W, MARK_H, place(0, 0, 1, mark("colour")), defs))
    write(BRAND / "rnc-icon-reversed.svg", svg(MARK_W, MARK_H, place(0, 0, 1, mark("reversed")), defs))
    write(BRAND / "rnc-icon-mono-violet.svg", svg(MARK_W, MARK_H, place(0, 0, 1, mark(f"mono:{VIOLET}"))))
    write(BRAND / "rnc-icon-mono-paper.svg", svg(MARK_W, MARK_H, place(0, 0, 1, mark(f"mono:{PAPER}"))))
    write(BRAND / "rnc-icon-mono-black.svg", svg(MARK_W, MARK_H, place(0, 0, 1, mark("mono:#000000"))))
    # Strokes overhang the box by half their width, so the outline gets a little room.
    pad = HOUSE_STROKE / 2
    write(BRAND / "rnc-icon-small.svg", svg(MARK_W, MARK_H, place(0, 0, 1, mark("glyph")), defs))
    write(BRAND / "rnc-icon-outline.svg", svg(MARK_W + 2 * pad, MARK_H + 2 * pad, place(pad, pad, 1, mark("outline")), defs))

    # Lockups.
    lockups = {
        "rnc-horizontal-colour": lockup_horizontal("colour", VIOLET),
        "rnc-horizontal-reversed": lockup_horizontal("reversed", PAPER),
        "rnc-horizontal-oneline": lockup_oneline("colour", VIOLET),
        "rnc-horizontal-oneline-reversed": lockup_oneline("reversed", PAPER),
        "rnc-stacked-colour": lockup_stacked("colour", VIOLET),
        "rnc-stacked-reversed": lockup_stacked("reversed", PAPER),
    }
    for name, text in lockups.items():
        write(BRAND / f"{name}.svg", text)
    # PNGs of the lockups for places that can't take SVG (email, Word, Mailchimp, social).
    for name in ("rnc-horizontal-colour", "rnc-horizontal-reversed", "rnc-stacked-colour", "rnc-stacked-reversed"):
        png(lockups[name], BRAND / f"{name}.png", 1200)

    # Favicons: transparent, the whole mark (never just the window).
    fav = favicon_svg()
    write(PUBLIC / "favicon.svg", fav)
    small = square_icon(48, "glyph", None, 0.98)
    for s in (16, 32, 48):
        png(small, PUBLIC / f"favicon-{s}.png", s)
    ico([PUBLIC / f"favicon-{s}.png" for s in (16, 32, 48)], PUBLIC / "favicon.ico")
    (PUBLIC / "favicon-16.png").unlink()

    # App icons: opaque paper square (iOS and Android add their own rounding and crops).
    png(square_icon(180, "colour", PAPER, 0.90), PUBLIC / "apple-touch-icon.png", 180)
    png(square_icon(512, "colour", PAPER, 0.90), BRAND / "icon-192.png", 192)
    png(square_icon(512, "colour", PAPER, 0.90), BRAND / "icon-512.png", 512)
    # Maskable: Android may crop to a circle of 80% of the square, so the mark stays inside that.
    png(square_icon(512, "colour", PAPER, 0.74), BRAND / "icon-maskable-512.png", 512)


if __name__ == "__main__":
    main()
