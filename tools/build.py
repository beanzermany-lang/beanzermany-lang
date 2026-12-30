#!/usr/bin/env python3
"""Draws every SVG in ../assets and the glyph table used by ../scripts/stats.py.

Edit the text below, then run:
    pip install fonttools brotli
    npm install          (inside tools/)
    python build.py
"""
import json
import random
import re
from pathlib import Path

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = ROOT / "assets"
FONTS = HERE / "node_modules" / "@fontsource"

NIGHT, NIGHT2, DUSK = "#14102B", "#1D1740", "#2A2358"
LILAC, LILAC_D, MUTED = "#9D8CFF", "#5A48B8", "#8E86C4"
BEAN, BEAN_D, BEAN_H, INK = "#E8A25C", "#B8743A", "#F6C48A", "#2B1608"
SPROUT, SPROUT_D, PAPER, CHEEK = "#7CE38B", "#3E9C57", "#F2EFFF", "#FF8FA3"


# ---------------------------------------------------------------- text as paths
def load(family, weight):
    files = sorted((FONTS / family / "files").glob(f"*-{weight}-normal.woff2"))
    if not files:
        raise SystemExit(f"font {family} {weight} not found: run npm install in tools/")
    return [TTFont(f) for f in files]


MONO = load("vt323", 400)
BIG = load("handjet", 700)
_sets = {}


def glyph(fonts, ch):
    for font in fonts:
        name = font.getBestCmap().get(ord(ch))
        if name:
            if id(font) not in _sets:
                _sets[id(font)] = font.getGlyphSet()
            return font, _sets[id(font)], name
    raise KeyError(f"no glyph for {ch!r}")


def num(value):
    return f"{value:.1f}".rstrip("0").rstrip(".")


def width(s, size, fonts=MONO):
    total = 0
    for ch in s:
        font, _, name = glyph(fonts, ch)
        total += font["hmtx"][name][0] * size / font["head"].unitsPerEm
    return total


def squares(commands, k):
    """Handjet is a grid of separate square dots: keep each dot's bounding box only."""
    out, box = [], []
    for op, args in commands:
        box.extend(p for p in args if p is not None)
        if op in ("closePath", "endPath") and box:
            xs, ys = [p[0] * k for p in box], [-p[1] * k for p in box]
            out.append(f"M{round(min(xs))} {round(min(ys))}H{round(max(xs))}V{round(max(ys))}H{round(min(xs))}Z")
            box = []
    return "".join(out)


def outline(font, glyphs, name):
    """One glyph as compact path data on a 1000-unit em, y pointing down."""
    recording = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(recording)
    k = 1000 / font["head"].unitsPerEm
    if any(font is f for f in BIG):
        return squares(recording.value, k)
    pen = SVGPathPen(None, ntos=num)
    current = None
    for op, args in recording.value:
        points = [None if p is None else (round(p[0] * k), round(-p[1] * k)) for p in args]
        if op in ("lineTo", "qCurveTo", "curveTo"):
            if all(p == current for p in points):
                continue
            if op == "qCurveTo" and len(points) == 2 and points[0] in (current, points[1]):
                op, points = "lineTo", points[1:]
        getattr(pen, op)(*points)
        if points and points[-1] is not None:
            current = points[-1]
    return pen.getCommands()


GLYPHS = {}  # (font id, char) -> (element id, path data); shared by every drawing


def text(s, x, y, size, fill, fonts=MONO, anchor="start", extra=""):
    if anchor == "middle":
        x -= width(s, size, fonts) / 2
    elif anchor == "end":
        x -= width(s, size, fonts)
    uses, pen_x = [], 0
    for ch in s:
        font, glyphs, name = glyph(fonts, ch)
        if ch != " ":
            key = (id(font), name)
            if key not in GLYPHS:
                GLYPHS[key] = (f"g{len(GLYPHS)}", outline(font, glyphs, name))
            uses.append(f'<use href="#{GLYPHS[key][0]}" x="{round(pen_x)}"/>')
        pen_x += font["hmtx"][name][0] * 1000 / font["head"].unitsPerEm
    return (f'<g {extra} fill="{fill}" transform="translate({num(x)},{num(y)}) scale({size / 1000:g})">'
            f'{"".join(uses)}</g>')


# ---------------------------------------------------------------- pixel art
def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" fill="{fill}" {extra}/>'


def sprite(rows, cell, colors, x=0, y=0):
    out = []
    for j, row in enumerate(rows):
        i = 0
        while i < len(row):
            k = i
            while k < len(row) and row[k] == row[i]:
                k += 1
            if row[i] in colors:
                out.append(rect(x + i * cell, y + j * cell, (k - i) * cell, cell, colors[row[i]]))
            i = k
    return "".join(out)


def bean_body(cell):
    """A kidney-shaped coffee bean, 18 x 22 cells, plus two feet."""
    inside = {}
    for j in range(22):
        for i in range(18):
            dx, dy = (i + 0.5 - 9) / 8.4, (j + 0.5 - 11) / 10.9
            dx += 0.10 * (dy * dy - 0.35)
            if dx * dx + dy * dy <= 1:
                inside[(i, j)] = (dx, dy)
    out = []
    for (i, j), (dx, dy) in inside.items():
        edge = any(n not in inside for n in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)))
        if edge:
            color = INK
        elif (dx + 0.42) ** 2 + (dy + 0.52) ** 2 < 0.09:
            color = BEAN_H
        elif dx * 0.7 + dy * 0.7 > 0.52:
            color = BEAN_D
        else:
            color = BEAN
        out.append(rect(i * cell, j * cell, cell, cell, color))
    out.append(rect(4 * cell, 22 * cell, 3 * cell, 2 * cell, INK))
    out.append(rect(11 * cell, 22 * cell, 3 * cell, 2 * cell, INK))
    return "".join(out)


def cells(points, cell, fill):
    return "".join(rect(i * cell, j * cell, cell, cell, fill) for i, j in points)


def face_happy(c):
    eyes = "".join(rect(x * c, 8 * c, 2 * c, 3 * c, INK) + rect(x * c, 8 * c, c, c, PAPER) for x in (5, 11))
    mouth = cells([(7, 13), (8, 14), (9, 14), (10, 13)], c, INK)
    cheeks = rect(3 * c, 12 * c, 2 * c, c, CHEEK) + rect(13 * c, 12 * c, 2 * c, c, CHEEK)
    return eyes + mouth + cheeks


def face_shock(c):
    eyes = "".join(rect(x * c, 7 * c, 4 * c, 4 * c, PAPER) + rect((x + 1.5) * c, 8.5 * c, c, c, INK) for x in (3, 11))
    mouth = rect(7 * c, 13 * c, 4 * c, 4 * c, INK) + rect(8 * c, 15 * c, 2 * c, 2 * c, CHEEK)
    return eyes + mouth


def crack(c):
    return cells([(11, 1), (11, 2), (10, 3), (10, 4), (11, 5), (12, 6), (9, 4), (8, 5)], c, INK)


def bandage(c):
    return rect(9 * c, 3 * c, 5 * c, 2 * c, PAPER) + rect(11 * c, 3 * c, c, 2 * c, CHEEK)


BUG = [
    "..a......a..",
    "...a....a...",
    "....gggg....",
    "..gggggggg..",
    ".gwkggwkggg.",
    ".gwwggwwggg.",
    ".ggggddddgg.",
    "..gggggggg..",
]
LEGS_A = [".l..l..l..l."]
LEGS_B = ["..l..l..l..l"]
BUG_COLORS = {"a": SPROUT_D, "g": SPROUT, "w": PAPER, "k": INK, "d": SPROUT_D, "l": SPROUT_D}


def bug(cell):
    return (sprite(BUG, cell, BUG_COLORS)
            + f'<g class="legA">{sprite(LEGS_A, cell, BUG_COLORS, 0, 8 * cell)}</g>'
            + f'<g class="legB">{sprite(LEGS_B, cell, BUG_COLORS, 0, 8 * cell)}</g>')


LEG_CSS = ("@keyframes la{0%{opacity:1}50%{opacity:0}}@keyframes lb{0%{opacity:0}50%{opacity:1}}"
           ".legA{animation:la .3s step-end infinite}.legB{opacity:0;animation:lb .3s step-end infinite}")


def svg(w, h, label, css, body):
    used = set(re.findall(r'href="#(g\d+)"', body))
    defs = "".join(f'<path id="{ident}" d="{d}"/>' for ident, d in GLYPHS.values() if ident in used)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{label}">'
            f"<title>{label}</title><style>rect{{shape-rendering:crispEdges}}{css}</style>"
            f"<defs>{defs}</defs>{body}</svg>")


def panel(w, h, fill=NIGHT):
    return (rect(4, 0, w - 8, h, fill) + rect(0, 4, w, h - 8, fill))


def keyframes(name, total, frames):
    steps = "".join(f"{t / total * 100:.3f}%{{{css}}}" for t, css in frames)
    return f"@keyframes {name}{{{steps}}}"


def visible(name, total, windows):
    """Show an element only inside the given (start, end) second ranges."""
    frames = {0: 0, total: 0}
    for start, end in windows:
        frames[start] = 1
        if end < total:
            frames[end] = 0
        else:
            frames[total] = 1
    steps = [(t, f"opacity:{v}") for t, v in sorted(frames.items())]
    return keyframes(name, total, steps) + f".{name}{{opacity:0;animation:{name} {total}s step-end infinite}}"


# ---------------------------------------------------------------- hero
def bubble(label, x, y, size=30):
    w = width(label, size) + 28
    return (rect(x, y, w, 42, PAPER) + rect(x + 14, y + 42, 12, 6, PAPER) + rect(x + 14, y + 48, 6, 6, PAPER)
            + text(label, x + 14, y + 30, size, INK))


def hero():
    W, H, T, GROUND, C = 880, 480, 12, 430, 7
    css, body = [], []
    body.append(panel(W, H))
    body.append(rect(0, 250, W, 100, NIGHT2) + rect(0, 350, W, GROUND - 350, "#231C4C"))

    rnd = random.Random(7)
    for i in range(46):
        x, y, s = rnd.randrange(12, W - 16), rnd.randrange(12, 300), rnd.choice((3, 3, 4, 6))
        body.append(rect(x, y, s, s, rnd.choice((PAPER, LILAC, MUTED)), f'class="tw{i % 3}"'))
    css.append("@keyframes tw{0%,100%{opacity:.15}50%{opacity:.85}}"
               ".tw0{animation:tw 2.4s infinite}.tw1{animation:tw 3.1s .7s infinite}.tw2{animation:tw 4.3s 1.9s infinite}")
    # moon
    moon = ["..mmmm..", ".mmmmmm.", "mmmmmmmm", "mmmnmmmm", "mmmmmmmm", "mmmmmnmm", ".mmmmmm.", "..mmmm.."]
    body.append(sprite(moon, 9, {"m": "#FFE9B8", "n": "#EBCB8B"}, 754, 98))
    # hills
    heights = [3, 4, 5, 6, 6, 5, 4, 3, 2, 3, 5, 7, 8, 8, 7, 5, 4, 3, 3, 4, 5, 4, 3, 2, 3, 4, 6, 7, 6, 5, 4, 3, 2, 2]
    for i, h in enumerate(heights):
        body.append(rect(i * 26, GROUND - h * 12, 26, h * 12, DUSK))
    # ground
    body.append(rect(0, GROUND, W, H - GROUND - 4, "#3B2F7A") + rect(4, H - 4, W - 8, 4, "#3B2F7A"))
    body.append(rect(0, GROUND, W, 7, LILAC))
    for i in range(0, W, 44):
        body.append(rect(i + 8, GROUND + 18, 20, 6, LILAC_D) + rect(i + 30, GROUND + 34, 10, 5, NIGHT2))

    # headline
    body.append(text("Huỳnh Thìn", 45, 115, 124, LILAC_D, BIG))
    # the glitch moves a wrapper: a CSS transform on the text itself would replace its position
    body.append(f'<g class="glitch">{text("Huỳnh Thìn", 40, 110, 124, PAPER, BIG)}</g>')
    body.append(text("also known as BreakTheBean", 44, 160, 42, BEAN))
    body.append(text("developer, student, professional bug creator", 44, 195, 30, LILAC))
    css.append("@keyframes gl{0%,92%,100%{transform:translate(0,0)}93%{transform:translate(-6px,0)}"
               "95%{transform:translate(5px,-2px)}97%{transform:translate(-2px,1px)}}.glitch{animation:gl 6s step-end infinite}")

    # bean position, hop, bob
    css.append(keyframes("bx", T, [(0, "transform:translate(500px,0)"), (6.4, "transform:translate(500px,0)"),
                                   (8.8, "transform:translate(-190px,0)"), (9.8, "transform:translate(-190px,0)"),
                                   (11.8, "transform:translate(500px,0)"), (T, "transform:translate(500px,0)")]))
    hop = [(0, 0), (3.4, 0), (3.6, -26), (3.85, 0), (4.05, -26), (4.3, 0), (5.2, 0)]
    hop += [(5.2 + 0.1 * i, (-3 if i % 2 else 3)) for i in range(1, 12)]
    hop += [(6.4, 0), (T, 0)]
    css.append(keyframes("by", T, [(t, f"transform:translate(0,{v}px)") for t, v in hop]))
    css.append(f".bx{{animation:bx {T}s linear infinite}}.by{{animation:by {T}s linear infinite}}")
    css.append("@keyframes bob{0%{transform:translate(0,0)}50%{transform:translate(0,-5px)}}.bob{animation:bob .6s step-end infinite}")
    css.append("@keyframes bl{0%,94%{opacity:0}95%,99%{opacity:1}}.blink{opacity:0;animation:bl 3.7s step-end infinite}")

    css.append(visible("happy", T, [(0, 5.2), (9.8, T)]))
    css.append(visible("shock", T, [(5.2, 9.8)]))
    css.append(visible("crk", T, [(5.6, 9.8)]))
    css.append(visible("band", T, [(9.8, 11.9)]))
    css.append(visible("tool", T, [(0, 6.4), (10.6, T)]))
    css.append(keyframes("swing", T, [(t, f"transform:rotate({a}deg)") for t, a in
                                      [(0, 18), (2.5, 18), (2.95, -30), (3.1, 102), (3.5, 102), (3.9, 18), (T, 18)]]))
    css.append(f".swing{{animation:swing {T}s linear infinite}}")

    blink = "".join(rect(x * C, 8 * C, 2 * C, 2 * C, BEAN) + rect(x * C, 10 * C, 2 * C, C, INK) for x in (5, 11))
    mallet = sprite(["hhhhhhh", "hHHHHHh", "hHHHHHh", "hhhhhhh"], C, {"h": INK, "H": LILAC}, -3.5 * C, -9 * C)
    mallet += rect(-C / 2, -5 * C, C, 6 * C, "#C9A27E")
    top = GROUND - 24 * C
    bean = (f'<g class="bx"><g transform="translate(0,{top})"><g class="by"><g class="bob">'
            f"{bean_body(C)}"
            f'<g class="happy">{face_happy(C)}<g class="blink">{blink}</g></g>'
            f'<g class="shock">{face_shock(C)}</g>'
            f'<g class="crk">{crack(C)}</g><g class="band">{bandage(C)}</g>'
            f'<g class="tool"><g transform="translate({18.3 * C},{18 * C})"><g class="swing">{mallet}</g>'
            f"{rect(-C, -C / 2, 2 * C, 2 * C, BEAN_D)}</g></g>"
            "</g></g></g></g>")

    # speech bubbles ride along with the bean
    says = [("say1", "!", (1.5, 2.7)), ("say2", "fixed it.", (3.4, 4.8)), ("say3", "that was ONE bug", (5.2, 6.4)),
            ("say4", "it works on my machine!", (6.4, 8.6)), ("say5", "phew. all gone.", (10.7, 11.95))]
    talk = []
    for name, label, window in says:
        css.append(visible(name, T, [window]))
        talk.append(f'<g class="{name}">{bubble(label, 70, top - 56)}</g>')
    bean += f'<g class="bx">{"".join(talk)}</g>'

    # bugs
    bug_top = GROUND - 9 * 6
    paths = [
        ("bugA", [(0, 900), (2.4, 656), (6.6, 656), (9.6, -130), (T, -130)], [(0, 3.1), (5.0, 10.6)]),
        ("bugB", [(0, 732), (6.75, 732), (10.0, -110), (T, -110)], [(5.0, 10.6)]),
        ("bugC", [(0, 808), (6.9, 808), (10.4, -100), (T, -100)], [(5.0, 10.6)]),
    ]
    bugs = []
    for name, path, windows in paths:
        css.append(keyframes(name + "x", T, [(t, f"transform:translate({x}px,0)") for t, x in path]))
        css.append(visible(name + "v", T, windows))
        css.append(f".{name}x{{animation:{name}x {T}s linear infinite}}")
        bugs.append(f'<g class="{name}v"><g class="{name}x"><g transform="translate(0,{bug_top})">{bug(6)}</g></g></g>')

    # impact + multiplication puff
    css.append(visible("hit", T, [(3.1, 3.5)]))
    css.append(visible("poof", T, [(4.8, 5.25)]))
    star = ["...y...", "y..y..y", ".y...y.", "yy...yy", ".y...y.", "y..y..y", "...y..."]
    hit = f'<g class="hit">{sprite(star, 10, {"y": "#FFE9B8"}, 657, GROUND - 90)}</g>'
    dots = "".join(rect(x, y, s, s, c) for x, y, s, c in
                   [(650, 366, 18, PAPER), (690, 340, 12, SPROUT), (730, 374, 22, PAPER), (770, 346, 14, SPROUT),
                    (812, 368, 20, PAPER), (842, 340, 10, SPROUT), (668, 408, 10, SPROUT), (795, 400, 12, PAPER)])
    hit += f'<g class="poof">{dots}</g>'

    # bug counter
    hud = [panel_at(704, 22, 152, 46, "#000000", 0.35)]
    for name, label, windows, color in [("h1", "bugs: 1", [(0, 3.1)], PAPER), ("h0", "bugs: 0", [(3.1, 4.9), (10.6, T)], SPROUT),
                                        ("h3", "bugs: 3", [(4.9, 10.6)], CHEEK)]:
        css.append(visible(name, T, windows))
        hud.append(f'<g class="{name}">{text(label, 780, 55, 36, color, anchor="middle")}</g>')

    css.append(LEG_CSS)
    # visitors who ask for less motion get one still frame: the moment one bug became three
    css.append("@media (prefers-reduced-motion:reduce){*{animation-delay:-5.8s!important;animation-play-state:paused!important}}")
    body.append("".join(bugs) + bean + hit + "".join(hud))
    label = ("Huỳnh Thìn, also known as BreakTheBean. A pixel coffee bean squashes one bug, "
             "three new bugs appear, and the bean runs away.")
    return svg(W, H, label, "".join(css), "".join(body))


def panel_at(x, y, w, h, fill, opacity=1):
    return (f'<g opacity="{opacity}">{rect(x + 4, y, w - 8, 4, fill)}{rect(x, y + 4, w, h - 8, fill)}'
            f"{rect(x + 4, y + h - 4, w - 8, 4, fill)}</g>")


# ---------------------------------------------------------------- terminal
def terminal():
    W, T, SIZE, LH = 880, 15, 32, 39
    lines = [
        ("cmd", "whoami", 0.4, 1.1),
        ("out", "Huỳnh Thìn, also known as BreakTheBean", 1.3, PAPER),
        ("out", "developer / student in Vietnam", 1.3, PAPER),
        ("cmd", "cat currently.txt", 2.2, 3.2),
        ("out", "building things and learning new stuff", 3.4, PAPER),
        ("cmd", "./fix bug", 4.4, 5.1),
        ("out", "fixed 1 bug.", 5.7, SPROUT),
        ("out", "warning: 3 new bugs were born", 6.6, BEAN),
        ("cmd", 'git commit -m "final fix"', 7.7, 9.1),
        ("cmd", 'git commit -m "final fix, for real"', 10.0, 11.8),
        ("end", "", 12.3, None),
    ]
    H = 62 + LH * len(lines) + 16
    css, body = [], [panel(W, H), rect(4, 0, W - 8, 46, DUSK), rect(0, 4, W, 42, DUSK)]
    for i, color in enumerate((CHEEK, "#FFE9B8", SPROUT)):
        body.append(rect(20 + i * 28, 16, 14, 14, color))
    body.append(text("bean@vietnam: ~", W / 2, 33, 30, MUTED, anchor="middle"))
    prompt = width("$ ", SIZE)
    for n, line in enumerate(lines):
        y = 88 + n * LH
        kind = line[0]
        if kind == "out":
            _, s, at, color = line
            css.append(visible(f"o{n}", T, [(at, 14.6)]))
            body.append(f'<g class="o{n}">{text(s, 24, y, SIZE, color)}</g>')
            continue
        _, s, start, end = line
        css.append(visible(f"p{n}", T, [(start - 0.3, 14.6)]))
        row = text("$", 24, y, SIZE, LILAC) + text(s, 24 + prompt, y, SIZE, PAPER) if s else text("$", 24, y, SIZE, LILAC)
        if kind == "cmd":
            w = width(s, SIZE)
            x = 24 + prompt
            css.append(keyframes(f"t{n}", T, [
                (0, "transform:translate(0,0)"),
                (start, f"transform:translate(0,0);animation-timing-function:steps({len(s)},end)"),
                (end, f"transform:translate({w:.1f}px,0)"), (T, f"transform:translate({w:.1f}px,0)")]))
            css.append(f".t{n}{{animation:t{n} {T}s linear infinite}}")
            css.append(visible(f"c{n}", T, [(start - 0.3, end + 0.3)]))
            # a background block slides off the text to fake typing; hidden when nothing animates
            row += (f'<g class="t{n}"><g class="cover{n}">{rect(x, y - 28, w + 4, 36, NIGHT)}</g>'
                    f'<g class="c{n}">{rect(x + 1, y - 24, 13, 28, LILAC)}</g></g>')
            css.append(visible(f"cover{n}", T, [(0, 14.6)]))
        else:
            row += f'<g class="cur">{rect(24 + prompt, y - 24, 13, 28, LILAC)}</g>'
        body.append(f'<g class="p{n}">{row}</g>')
    css.append("@keyframes cu{50%{opacity:0}}.cur{animation:cu 1s step-end infinite}")
    reduce = ",".join(f".{p}{n}" for n in range(len(lines)) for p in "opct")
    css.append(f"@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}{reduce}{{opacity:1!important}}"
               + ",".join(f".{p}{n}" for n in range(len(lines)) for p in ("c", "cover")) + "{opacity:0!important}}")
    clip = f'<clipPath id="in"><rect x="4" y="46" width="{W - 8}" height="{H - 50}"/></clipPath>'
    label = ("Terminal. whoami: Huỳnh Thìn, also known as BreakTheBean, developer and student in Vietnam. "
             "Currently building things and learning new stuff. Fixing 1 bug created 3 new ones.")
    head, rows = body[:7], body[7:]
    return svg(W, H, label, "".join(css),
               clip + "".join(head) + f'<g clip-path="url(#in)">{"".join(rows)}</g>')


# ---------------------------------------------------------------- what I'm into
CUBE = [".....TT.....", "...TTTTTT...", ".TTTTTTTTTT.", "LLTTTTTTTTRR", "LLLLTTTTRRRR", "LLLLLLRRRRRR",
        "LLLLLLRRRRRR", "LLLLLLRRRRRR", ".LLLLLRRRRR.", "...LLLRRR...", ".....LR....."]
WINDOW = ["bbbbbbbbbbbb", "bcbybgbbbbbb", "bbbbbbbbbbbb", "b.sss.ss...b", "b..........b", "b...sssss..b",
          "b..........b", "b...ss.sss.b", "bbbbbbbbbbbb"]
BRUSH = [".........kk.", "........kkk.", ".......kkk..", "......kkk...", ".....mmk....", "....mmm.....",
         "...ppm......", "..pppp......", ".pppp.......", ".ppp........", "pp.........."]
FLASK = ["...ssssss...", "....s..s....", "....s..s....", "....s..s....", "...s....s...", "..sggggggs..",
         ".sggggggggs.", "sggggggggggs", ".ssssssssss."]


def quests():
    W, H = 880, 468
    cards = [
        ("Minecraft development", CUBE, ["server development", "plugins and custom systems",
                                         "server infrastructure", "client-side experiments"]),
        ("Software", WINDOW, ["desktop apps", "web apps", "game development", "performance and optimization"]),
        ("Design and UI", BRUSH, ["modern interfaces", "motion and animations", "UI/UX experiments", "pixel art"]),
        ("Random experiments", FLASK, ["learning new languages", "open-source projects", "breaking things",
                                       "rebuilding stuff for no reason"]),
    ]
    colors = {"T": "#C9BEFF", "L": LILAC, "R": LILAC_D, "b": MUTED, "c": CHEEK, "y": "#FFE9B8", "g": SPROUT,
              "s": PAPER, "k": "#C9A27E", "m": PAPER, "p": CHEEK, "l": SPROUT_D}
    body = []
    css = ["@keyframes fl{50%{transform:translate(0,-7px)}}.i0{animation:fl 1.6s step-end infinite}"
           "@keyframes wd{50%{opacity:.35}}.i1{animation:wd 1.2s step-end infinite}"
           "@keyframes br{50%{transform:translate(6px,-4px)}}.i2{animation:br 1.4s step-end infinite}"
           "@keyframes bu{0%{transform:translate(0,0);opacity:1}100%{transform:translate(0,-26px);opacity:0}}"
           ".u1{animation:bu 1.8s steps(6) infinite}.u2{animation:bu 2.3s .8s steps(6) infinite}"
           "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"]
    for n, (title, icon, items) in enumerate(cards):
        x, y = (n % 2) * 448, (n // 2) * 240
        body.append(f'<g transform="translate({x},{y})">{panel(432, 228)}')
        body.append(rect(4, 0, 424, 5, [LILAC, BEAN, CHEEK, SPROUT][n]))
        art = sprite(icon, 4.5, colors)
        if n == 1:
            art = sprite([r.replace("s", ".") for r in icon], 4.5, colors) + \
                  f'<g class="i1">{sprite(["".join(ch if ch == "s" else " " for ch in r) for r in icon], 4.5, colors)}</g>'
            body.append(f'<g transform="translate(20,22)">{art}</g>')
        else:
            body.append(f'<g transform="translate(20,22)"><g class="i{n}">{art}</g></g>')
        if n == 3:
            body.append(rect(52, 24, 7, 7, SPROUT, 'class="u1"') + rect(38, 30, 5, 5, SPROUT, 'class="u2"'))
        body.append(text(title, 92, 60, 40, PAPER, BIG))
        for i, item in enumerate(items):
            body.append(rect(24, 99 + i * 33, 7, 7, [LILAC, BEAN, CHEEK, SPROUT][n]))
            body.append(text(item, 44, 110 + i * 33, 31, "#CFC9F2"))
        body.append("</g>")
    label = ("What I'm into: Minecraft development, software, design and UI, and random experiments "
             "such as learning new languages and breaking things.")
    return svg(W, H, label, "".join(css), "".join(body))


# ---------------------------------------------------------------- inventory
def inventory():
    W, H = 880, 456
    items = [
        ("Java", 0, "+10 verbosity"), ("Rust", 0, "the compiler says no"), ("TypeScript", 0, "any any any"),
        ("JavaScript", 0, "[] + {} = ???"), ("Python", 0, "indentation matters. a lot."),
        ("Kotlin", 0, "Java, but after therapy"), ("React", 1, "re-rendering..."), ("Next.js", 1, "server or client? yes"),
        ("Tailwind", 1, "class names longer than the code"), ("Node.js", 1, "node_modules weighs more than you"),
        ("Git", 2, "git push --regret"), ("GitHub", 2, "where the bugs live in public"),
        ("IntelliJ", 2, "indexing... forever"), ("VS Code", 2, "just one more extension"),
        ("Linux", 2, "i use it, by the way"), ("Docker", 2, "now it works on every machine"),
        ("???", 3, "next thing to learn: loading..."), ("bugs x99", 4, "this item cannot be dropped"),
    ]
    icons = [
        ([".bbb.", "bhbbb", "bbbbd", "bbbdd", ".ddd."], {"b": BEAN, "h": BEAN_H, "d": BEAN_D}),
        ([".ggg.", "g.g.g", "ggggg", "g.g.g", ".ggg."], {"g": SPROUT}),
        (["..l.l..", ".lllll.", "ll...ll", ".l...l.", "ll...ll", ".lllll.", "..l.l.."], {"l": LILAC}),
        ([".qqq.", "...q.", "..q..", ".....", "..q.."], {"q": MUTED}),
        ([".d.d.", "ggggg", "gkgkg", "ggggg", "d.d.d"], {"g": SPROUT, "d": SPROUT_D, "k": INK}),
    ]
    total = len(items)
    css, body = [], [panel(W, H), text("inventory", 16, 44, 46, PAPER, BIG),
                     text("things i've used or poked at. not claiming mastery.", W - 16, 42, 27, MUTED, anchor="end")]
    frames = []
    for n, (name, kind, joke) in enumerate(items):
        x, y = 12 + (n % 6) * 144, 62 + (n // 6) * 104
        body.append(rect(x, y, 136, 96, DUSK) + rect(x, y, 136, 4, "#14102B") + rect(x, y + 92, 136, 4, "#40357F"))
        art, colors = icons[kind]
        cell = 6 if len(art[0]) > 5 else 8
        body.append(sprite(art, cell, colors, x + 68 - len(art[0]) * cell / 2, y + 11))
        body.append(text(name, x + 68, y + 82, 31, PAPER if kind != 4 else SPROUT, anchor="middle"))
        frames.append((n, f"transform:translate({x}px,{y}px)"))
        tip = text(name + ":  " + joke, W / 2, 421, 34, PAPER, anchor="middle")
        first = " first" if n == 0 else ""
        body.append(f'<g class="tip{first}" style="animation-delay:{n}s">{tip}</g>')
    body.insert(3, rect(12, 384, W - 24, 56, "#000000", 'opacity=".35"'))
    frames.append((total, frames[0][1]))
    css.append(keyframes("sel", total, frames))
    css.append(f".sel{{animation:sel {total}s step-end infinite}}")
    css.append(keyframes("tip", total, [(0, "opacity:1"), (0.999, "opacity:0"), (total, "opacity:0")]))
    css.append(f".tip{{opacity:0;animation:tip {total}s step-end infinite}}")
    css.append("@keyframes pu{50%{opacity:.45}}.pulse{animation:pu .5s step-end infinite}")
    css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}.first{opacity:1}}")
    corner = "".join(rect(x, y, w, h, "#FFE9B8") for x, y, w, h in
                     [(-4, -4, 36, 6), (-4, -4, 6, 30), (104, -4, 36, 6), (134, -4, 6, 30),
                      (-4, 94, 36, 6), (-4, 70, 6, 30), (104, 94, 36, 6), (134, 70, 6, 30)])
    body.append(f'<g class="sel" transform="translate(12,62)"><g class="pulse">{corner}</g></g>')
    label = "Inventory: " + ", ".join(name for name, kind, _ in items if kind < 3) + ", and 99 bugs."
    return svg(W, H, label, "".join(css), "".join(body))


# ---------------------------------------------------------------- footer
def footer():
    W, H, T, GROUND = 880, 210, 14, 188
    css = [keyframes("walk", T, [(0, "transform:translate(-90px,0)"), (T, "transform:translate(1150px,0)")]),
           f".walk{{animation:walk {T}s -5s linear infinite}}",
           "@keyframes bob{50%{transform:translate(0,-4px)}}.bob{animation:bob .5s step-end infinite}", LEG_CSS,
           "@media (prefers-reduced-motion:reduce){*{animation-delay:-6s!important;animation-play-state:paused!important}}"]
    body = [panel(W, H), text("thanks for stopping by", W / 2, 58, 56, PAPER, BIG, anchor="middle"),
            text("some repos are cool, some are experiments, some are unfinished", W / 2, 92, 29, MUTED, anchor="middle"),
            rect(0, GROUND, W, H - GROUND - 4, "#3B2F7A"), rect(4, H - 4, W - 8, 4, "#3B2F7A"), rect(0, GROUND, W, 5, LILAC)]
    bean = f'<g class="bob">{bean_body(3)}{face_happy(3)}{bandage(3)}</g>'
    parade = f'<g transform="translate(0,{GROUND - 72})">{bean}</g>'
    for i in range(3):
        parade += f'<g transform="translate({-64 - i * 56},{GROUND - 36})">{bug(4)}</g>'
    body.append(f'<g class="walk">{parade}</g>')
    return svg(W, H, "Thanks for stopping by. The bean walks past, followed by three bugs.", "".join(css), "".join(body))


# ---------------------------------------------------------------- glyph table for the stats card
def glyph_table():
    table = {}
    for key, fonts in (("mono", MONO), ("big", BIG)):
        entry = {}
        for code in range(32, 127):
            font, glyphs, name = glyph(fonts, chr(code))
            advance = round(font["hmtx"][name][0] * 1000 / font["head"].unitsPerEm)
            entry[chr(code)] = [advance, outline(font, glyphs, name)]
        table[key] = entry
    return table


def main():
    ASSETS.mkdir(exist_ok=True)
    (ROOT / "scripts").mkdir(exist_ok=True)
    for name, make in [("hero", hero), ("terminal", terminal), ("quests", quests),
                       ("inventory", inventory), ("footer", footer)]:
        out = ASSETS / f"{name}.svg"
        out.write_text(make(), encoding="utf-8")
        print(f"{out.relative_to(ROOT)}  {out.stat().st_size // 1024} KB")
    (ROOT / "scripts" / "glyphs.json").write_text(json.dumps(glyph_table(), separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
