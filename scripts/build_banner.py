"""Builds assets/banner-*.svg and assets/btn-*.svg.

Run from anywhere:
    pip install -r scripts/requirements.txt
    python scripts/build_banner.py

Change the words, colours or timing in SETTINGS, then run again.
"""
import io
import random
import re
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

# ---------------------------------------------------------------- SETTINGS
NAME_LINES = ["Deeghayu", "Arandara"]
TAGLINE = "Building Kloratech"

THEMES = {
    "dark": dict(bg="#0D1030", text="#FFFFFF", sub="#A79EFF", rain="#A79EFF",
                 logo="kloratech-logo-for-dark-backgrounds.svg"),
    "light": dict(bg="#FFFFFF", text="#0D1030", sub="#4433FF", rain="#4433FF",
                  logo="kloratech-logo-colour.svg"),
}
GREENS = ["#0B5E45", "#00854F", "#14A568", "#2EE6A0"]  # bottom to top
YELLOW = "#FFC83D"

LOOP = 14.0        # seconds for one round of rain
RAIN_START = 3.2   # the logo and name arrive first
FALL = 1.15        # seconds a pixel takes to land

BUTTONS = [("website", "kloratech.com"), ("github", "Kloratech on GitHub"),
           ("portfolio", "Portfolio"), ("linkedin", "LinkedIn"),
           ("youtube", "YouTube"), ("instagram", "Instagram"),
           ("facebook", "Facebook")]

# ---------------------------------------------------------------- LAYOUT
W, H = 1280, 420
LEFT = 72
PITCH = 26.0
CELL = round(PITCH * 0.9, 2)       # 10% gap
RADIUS = round(CELL * 0.1, 2)      # 10% corner
FLOOR = 382.0
HEIGHTS = [2, 3, 4, 5, 6, 7, 7, 8, 9, 10, 10, 11]  # full height in pixels
DROPS = [1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3]       # how many the rain refills
TIPS = {3, 6, 9, 11}                               # columns with a yellow tip
FIELD_X = 762.0

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


# ---------------------------------------------------------------- TEXT -> OUTLINES
class Face:
    def __init__(self, weight):
        font = instantiateVariableFont(TTFont(HERE / "font" / "sora.woff2"), {"wght": weight})
        font.flavor = None
        buf = io.BytesIO()
        font.save(buf)
        data = buf.getvalue()
        self.font = TTFont(io.BytesIO(data))
        self.glyphs = self.font.getGlyphSet()
        self.upm = self.font["head"].unitsPerEm
        self.hb = hb.Font(hb.Face(data))

    def outline(self, text, size, x, y, tracking=0.0):
        """Return (path data, width) for text whose baseline starts at x, y."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf)
        scale = size / self.upm
        pen = SVGPathPen(self.glyphs, lambda v: f"{v:.1f}".removesuffix(".0"))
        cursor = x
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = self.font.getGlyphName(info.codepoint)
            self.glyphs[name].draw(TransformPen(
                pen, (scale, 0, 0, -scale, cursor + pos.x_offset * scale, y - pos.y_offset * scale)))
            cursor += pos.x_advance * scale + tracking * size
        return pen.getCommands(), cursor - x - tracking * size


def pct(seconds, total=LOOP):
    return f"{max(0.0, min(100.0, seconds / total * 100)):.2f}%"


def rect(x, y, fill, extra=""):
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" '
            f'rx="{RADIUS}" fill="{fill}"{extra}/>')


# ---------------------------------------------------------------- LOGO
def logo_block(file, x, y, width):
    """The brand file, shapes untouched; each square only gets a class to fly in."""
    src = (HERE / "brand" / file).read_text(encoding="utf-8")
    view = re.search(r'viewBox="([^"]+)"', src).group(1)
    _, _, vw, vh = map(float, view.split())
    height = width * vh / vw
    body = src[src.index(">") + 1: src.rindex("</svg>")]
    squares = re.findall(r"<rect [^>]*/>", body)
    word = body[body.index("<g "):]

    rng = random.Random(7)   # same scatter every build
    css, out = [], []
    for i, square in enumerate(squares):
        dx, dy = rng.uniform(-70, 190), rng.uniform(-110, 170)
        delay = 0.1 + rng.uniform(0, 0.55)
        css.append(f"@keyframes k{i}{{from{{opacity:0;transform:translate({dx:.0f}px,{dy:.0f}px)}}"
                   f"35%{{opacity:1}}to{{opacity:1;transform:none}}}}"
                   f".k{i}{{animation:k{i} 1.3s cubic-bezier(.2,.8,.2,1) {delay:.2f}s both}}")
        out.append(square.replace("<rect ", f'<rect class="k{i}" ', 1))
    svg = (f'<svg x="{x}" y="{y}" width="{width}" height="{height:.2f}" viewBox="{view}" overflow="visible">'
           + "".join(out) + f'<g class="word">{word}</g></svg>')
    return svg, "".join(css)


# ---------------------------------------------------------------- RAIN AND COLUMNS
def columns(theme):
    xs = [FIELD_X + (i // 2) * PITCH * 3 + (i % 2) * PITCH for i in range(len(HEIGHTS))]
    rng = random.Random(3)

    # Order of landing: lowest missing pixel of each column first, columns mixed.
    slots = []
    for level in range(max(DROPS)):
        row = [(c, HEIGHTS[c] - DROPS[c] + level) for c in range(len(HEIGHTS)) if level < DROPS[c]]
        rng.shuffle(row)
        slots += row
    first, last = 0.2, 8.6
    landing = {slot: first + FALL + i * (last - first) / (len(slots) - 1) for i, slot in enumerate(slots)}

    css, out = [], []
    n = 0

    def anim(name, frames, timing="linear"):
        css.append(f"@keyframes {name}{{{frames}}}"
                   f".{name}{{animation:{name} {LOOP:g}s {timing} {RAIN_START:g}s infinite both}}")

    for c, x in enumerate(xs):
        full = HEIGHTS[c]
        base = full - DROPS[c]
        for row in range(full):
            y = FLOOR - (row + 1) * PITCH
            green = GREENS[min(3, row * 4 // full)]
            tip = c in TIPS and row == full - 1
            if row < base:
                out.append(rect(x, y, green))
                continue
            n += 1
            hit = landing[(c, row)]
            go = hit - FALL
            shrink = 12.3 + (full - 1 - row) * 0.28 + (c % 3) * 0.08   # top pixel leaves first

            # violet pixel on its way down (hidden in the still picture)
            fall = y + CELL + 10
            anim(f"r{n}",
                 f"0%,{pct(go)}{{opacity:0;transform:translateY(-{fall:.0f}px)}}"
                 f"{pct(go + 0.2)}{{opacity:1}}"
                 f"{pct(hit)}{{opacity:1;transform:translateY(0)}}"
                 f"{pct(hit + 0.35)},100%{{opacity:0;transform:translateY(0)}}",
                 "cubic-bezier(.45,0,.9,.6)")

            if tip:
                # green lands, turns yellow, floats away
                turn = 10.0 + 0.25 * sorted(TIPS).index(c)
                anim(f"g{n}",
                     f"0%,{pct(hit)}{{opacity:0}}{pct(hit + 0.3)},{pct(turn + 0.5)}{{opacity:1}}"
                     f"{pct(turn + 0.6)},100%{{opacity:0}}")
                anim(f"y{n}",
                     f"0%,{pct(turn)}{{opacity:0;transform:none}}"
                     f"{pct(turn + 0.6)}{{opacity:1;transform:none}}"
                     f"{pct(turn + 1.0)}{{opacity:1}}"
                     f"{pct(turn + 2.6)},100%{{opacity:0;transform:translateY(-56px)}}",
                     "ease-in-out")
                out.append(rect(x, y, green, f' class="g{n}" opacity="0"'))
                out.append(rect(x, y, YELLOW, f' class="y{n}"'))
            else:
                anim(f"g{n}",
                     f"0%,{pct(hit)}{{opacity:0;transform:none}}"
                     f"{pct(hit + 0.3)},{pct(shrink)}{{opacity:1;transform:none}}"
                     f"{pct(shrink + 0.55)},100%{{opacity:0;transform:translateY(8px)}}",
                     "ease-in-out")
                out.append(rect(x, y, green, f' class="g{n}"'))
            out.append(rect(x, y, theme["rain"], f' class="r{n}" opacity="0"'))
    return "".join(out), "".join(css)


# ---------------------------------------------------------------- BANNER
def banner(mode, bold, medium):
    t = THEMES[mode]
    logo, logo_css = logo_block(t["logo"], LEFT, 54, 330)
    name = "".join(
        f'<path class="n{i}" fill="{t["text"]}" d="{bold.outline(line, 96, LEFT - 4, 224 + i * 100, -0.015)[0]}"/>'
        for i, line in enumerate(NAME_LINES))
    tag = f'<path class="tag" fill="{t["sub"]}" d="{medium.outline(TAGLINE, 40, LEFT, 384)[0]}"/>'
    field, field_css = columns(t)

    css = (logo_css + field_css
           + "@keyframes in{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}"
           + "@keyframes fade{from{opacity:0}to{opacity:1}}"
           + ".word{animation:fade .8s ease-out 1.35s both}"
           + ".n0{animation:in .9s cubic-bezier(.2,.8,.2,1) 1.9s both}"
           + ".n1{animation:in .9s cubic-bezier(.2,.8,.2,1) 2.05s both}"
           + ".tag{animation:in .9s cubic-bezier(.2,.8,.2,1) 2.4s both}"
           + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    label = f'{" ".join(NAME_LINES)}, {TAGLINE}. Kloratech.'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
            f'role="img" aria-label="{label}"><title>{label}</title><style>{css}</style>'
            f'<rect width="{W}" height="{H}" rx="12" fill="{t["bg"]}"/>'
            f'{field}{logo}{name}{tag}</svg>\n')


def button(text, face):
    size, pad, h = 14, 18, 36
    _, tw = face.outline(text, size, 0, 0)
    w = round(tw + pad * 2 + 14)
    d, _ = face.outline(text, size, pad + 14, 23)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{text}">'
            f'<rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="8" fill="#0D1030" '
            f'stroke="#4433FF" stroke-width="1.5"/>'
            f'<rect x="{pad - 1}" y="14.5" width="7" height="7" rx="0.7" fill="#A79EFF"/>'
            f'<path d="{d}" fill="#FFFFFF"/></svg>\n')


def main():
    bold, medium = Face(700), Face(500)
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    for mode in THEMES:
        path = out / f"banner-{mode}.svg"
        path.write_text(banner(mode, bold, medium), encoding="utf-8", newline="\n")
        print(f"{path.name}: {path.stat().st_size / 1024:.1f} KB")
    for key, text in BUTTONS:
        (out / f"btn-{key}.svg").write_text(button(text, medium), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
