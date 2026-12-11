"""Generates the Scontrino brand assets from code (vector, so every size is crisp):

    pip install cairocffi fonttools pillow
    python scripts/make_assets.py

The mark is a brass coin seen slightly from above, so its milled edge and thickness show. On its
face, embossed, a serif S crossed by two short strokes: the cifrão of R$, the Brazilian money sign.
Money first; the name keeps the receipt.

Palette (see src/scontrino/theme.py): Nero #0E0D0C, Panna #EFEAE0, Oro #CDB07A.
"""
import math
import os

import cairocffi as cairo
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "src", "scontrino", "assets")
INSTALLER = os.path.join(ROOT, "installer", "art")
DOCS = os.path.join(ROOT, "docs")
SERIF = os.path.join(OUT, "BodoniModa-SemiBold.ttf")
SCRIPT = os.path.join(OUT, "GreatVibes-Regular.ttf")
# The coin's S wants a heavy, low-contrast serif (Bodoni's hairlines vanish when embossed).
# Point this at the variable Bodoni Moda from Google Fonts; the black, small-optical-size instance
# is cut from it here. Without it the bundled SemiBold is used.
VARIABLE_SERIF = os.environ.get("SCONTRINO_VARIABLE_SERIF", "/tmp/fonts/BodoniModa.ttf")


def coin_serif():
    if os.path.exists(VARIABLE_SERIF):
        import io
        from fontTools.varLib import instancer
        f = instancer.instantiateVariableFont(TTFont(VARIABLE_SERIF), {"wght": 900, "opsz": 11})
        buf = io.BytesIO()
        f.save(buf)
        buf.seek(0)
        return Glyphs(buf)
    return Glyphs(SERIF)


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


NERO, NERO_HI, ESPRESSO = hexrgb("#0E0D0C"), hexrgb("#1B1815"), hexrgb("#2B231B")
PANNA, ORO = hexrgb("#EFEAE0"), hexrgb("#CDB07A")


# ---------------------------------------------------------------- glyph outlines
class Glyphs:
    """Outlines of a font's glyphs as pen recordings, scaled to a cap height."""

    def __init__(self, path):
        self.font = TTFont(path)
        self.gs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.upm = self.font["head"].unitsPerEm
        os2 = self.font["OS/2"]
        self.cap = getattr(os2, "sCapHeight", 0) or self.upm * 0.7

    def record(self, ch):
        pen = RecordingPen()
        self.gs[self.cmap[ord(ch)]].draw(pen)
        return pen.value, self.gs[self.cmap[ord(ch)]].width

    def bounds(self, ch):
        from fontTools.pens.boundsPen import BoundsPen
        bp = BoundsPen(self.gs)
        self.gs[self.cmap[ord(ch)]].draw(bp)
        return bp.bounds


def replay(ctx, ops, x, y, s):
    """Draw font-unit pen ops into cairo: origin (x, y) is the baseline, s = px per unit, y flips."""
    def P(pt):
        return x + pt[0] * s, y - pt[1] * s
    cur = None
    for op, args in ops:
        if op == "moveTo":
            cur = P(args[0])
            ctx.move_to(*cur)
        elif op == "lineTo":
            cur = P(args[0])
            ctx.line_to(*cur)
        elif op == "curveTo":
            pts = [P(a) for a in args]
            ctx.curve_to(*pts[0], *pts[1], *pts[2])
            cur = pts[2]
        elif op == "qCurveTo":
            # TrueType quadratic spline with implied on-curve points
            pts = [P(a) for a in args]
            on_end = pts[-1]
            offs = pts[:-1]
            for i, c in enumerate(offs):
                end = on_end if i == len(offs) - 1 else ((c[0] + offs[i + 1][0]) / 2, (c[1] + offs[i + 1][1]) / 2)
                c1 = (cur[0] + 2 / 3 * (c[0] - cur[0]), cur[1] + 2 / 3 * (c[1] - cur[1]))
                c2 = (end[0] + 2 / 3 * (c[0] - end[0]), end[1] + 2 / 3 * (c[1] - end[1]))
                ctx.curve_to(*c1, *c2, *end)
                cur = end
        elif op in ("closePath", "endPath"):
            ctx.close_path()


def svg_path(ops, x, y, s):
    """The same outline as an SVG path string (cubic curves only)."""
    out, cur = [], None

    def P(pt):
        return x + pt[0] * s, y - pt[1] * s

    def f(p):
        return f"{p[0]:.1f} {p[1]:.1f}"
    for op, args in ops:
        if op == "moveTo":
            cur = P(args[0]); out.append("M" + f(cur))
        elif op == "lineTo":
            cur = P(args[0]); out.append("L" + f(cur))
        elif op == "curveTo":
            pts = [P(a) for a in args]; out.append("C" + " ".join(f(p) for p in pts)); cur = pts[2]
        elif op == "qCurveTo":
            pts = [P(a) for a in args]
            offs, on_end = pts[:-1], pts[-1]
            for i, c in enumerate(offs):
                end = on_end if i == len(offs) - 1 else ((c[0] + offs[i + 1][0]) / 2, (c[1] + offs[i + 1][1]) / 2)
                out.append("Q" + f(c) + " " + f(end))
                cur = end
        elif op in ("closePath", "endPath"):
            out.append("Z")
    return "".join(out)


# ---------------------------------------------------------------- the mark
BRASS_HI, BRASS_LO = hexrgb("#F1DCA6"), hexrgb("#8C6E3C")
BRASS_EDGE, BRASS_DEEP = hexrgb("#6B5229"), hexrgb("#4A3719")


def draw_glyph(ctx, glyphs, ch, cx, cy, height, color):
    """Centre one glyph in a box of the given visual height."""
    ops, _w = glyphs.record(ch)
    x0, y0, x1, y1 = glyphs.bounds(ch)
    s = height / (y1 - y0)
    x = cx - (x0 + x1) / 2 * s
    y = cy + (y0 + y1) / 2 * s
    ctx.new_path()
    replay(ctx, ops, x, y, s)
    ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
    ctx.set_source_rgb(*color) if len(color) == 3 else ctx.set_source_rgba(*color)
    ctx.fill()


def cifrao(ctx, glyphs, cx, cy, gh, color, bars=2):
    """Serif S with the cifrão strokes (one stroke at tiny sizes, where two would blur)."""
    bw = gh * 0.058
    over = gh * 0.13
    xs = (cx - gh * 0.085, cx + gh * 0.085) if bars == 2 else (cx,)
    for x in xs:
        ctx.rectangle(x - bw / 2, cy - gh / 2 - over, bw, gh + 2 * over)
    ctx.set_source_rgb(*color) if len(color) == 3 else ctx.set_source_rgba(*color)
    ctx.fill()
    draw_glyph(ctx, glyphs, "S", cx, cy, gh, color)


def draw_coin(ctx, glyphs, cx, cy, r, detail=True, shadow=True):
    """One brass coin: thickness, milled edge, raised rim, embossed cifrão, a glint of light."""
    th = r * (0.13 if detail else 0.10)          # visible thickness (the coin is seen a little from above)
    if shadow:
        for i in range(12, 0, -1):
            ctx.arc(cx, cy + th + r * 0.10, r * (0.92 + i * 0.012), 0, 2 * math.pi)
            ctx.set_source_rgba(0, 0, 0, 0.028)
            ctx.fill()
    # edge: a darker cylinder under the face, with milling lines
    ctx.save()
    ctx.translate(cx, cy + th)
    ctx.arc(0, 0, r, 0, 2 * math.pi)
    g = cairo.LinearGradient(-r, 0, r, 0)
    g.add_color_stop_rgb(0, *BRASS_DEEP)
    g.add_color_stop_rgb(0.35, *BRASS_EDGE)
    g.add_color_stop_rgb(0.7, *BRASS_LO)
    g.add_color_stop_rgb(1, *BRASS_DEEP)
    ctx.set_source(g)
    ctx.fill()
    ctx.restore()
    ctx.rectangle(cx - r, cy, 2 * r, th)
    ctx.set_source(g if False else _edge_grad(cx, r))
    ctx.fill()
    if detail:
        n = 46
        ctx.set_line_width(max(0.6, r * 0.012))
        for i in range(n + 1):
            x = cx - r + 2 * r * (1 - math.cos(math.pi * i / n)) / 2
            yb = cy + math.sqrt(max(0.0, r * r - (x - cx) ** 2))
            ctx.move_to(x, yb - (yb - cy) * 0.02)
            ctx.line_to(x, yb + th)
        ctx.set_source_rgba(*BRASS_DEEP, 0.55)
        ctx.stroke()
    # face
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    g = cairo.RadialGradient(cx - r * 0.35, cy - r * 0.45, r * 0.05, cx, cy, r * 1.1)
    g.add_color_stop_rgb(0, *BRASS_HI)
    g.add_color_stop_rgb(0.45, *ORO)
    g.add_color_stop_rgb(1, *BRASS_LO)
    ctx.set_source(g)
    ctx.fill()
    # milled rim on the face, then the raised inner ring
    if detail:
        n = 96
        ctx.set_line_width(max(0.5, r * 0.010))
        for i in range(n):
            a = 2 * math.pi * i / n
            ctx.move_to(cx + math.cos(a) * r * 0.90, cy + math.sin(a) * r * 0.90)
            ctx.line_to(cx + math.cos(a) * r * 0.985, cy + math.sin(a) * r * 0.985)
        ctx.set_source_rgba(*BRASS_EDGE, 0.55)
        ctx.stroke()
    ring = r * (0.84 if detail else 0.80)
    ctx.set_line_width(max(1.0, r * 0.035))
    ctx.arc(cx, cy + r * 0.012, ring, 0, 2 * math.pi)
    ctx.set_source_rgba(*BRASS_HI, 0.8)
    ctx.stroke()
    ctx.arc(cx, cy, ring, 0, 2 * math.pi)
    ctx.set_source_rgba(*BRASS_EDGE, 0.85)
    ctx.stroke()
    # embossed cifrão: a light copy a hair lower, the dark one on top
    gh = r * (0.92 if detail else 1.08)
    bars = 2 if detail else 1
    cifrao(ctx, glyphs, cx, cy + r * 0.025, gh, (*BRASS_HI, 0.9), bars)
    cifrao(ctx, glyphs, cx, cy, gh, BRASS_DEEP, bars)
    # glint
    if detail:
        ctx.save()
        ctx.arc(cx, cy, r * 0.98, 0, 2 * math.pi)
        ctx.clip()
        g = cairo.LinearGradient(cx - r, cy - r, cx + r * 0.2, cy + r * 0.2)
        g.add_color_stop_rgba(0, 1, 1, 1, 0.0)
        g.add_color_stop_rgba(0.42, 1, 1, 1, 0.0)
        g.add_color_stop_rgba(0.5, 1, 1, 1, 0.22)
        g.add_color_stop_rgba(0.58, 1, 1, 1, 0.0)
        ctx.set_source(g)
        ctx.paint()
        ctx.restore()


def _edge_grad(cx, r):
    g = cairo.LinearGradient(cx - r, 0, cx + r, 0)
    g.add_color_stop_rgb(0, *BRASS_DEEP)
    g.add_color_stop_rgb(0.35, *BRASS_EDGE)
    g.add_color_stop_rgb(0.7, *BRASS_LO)
    g.add_color_stop_rgb(1, *BRASS_DEEP)
    return g


def draw_mark(ctx, glyphs, cx, cy, size, tile=True, small=False):
    """The full mark in a size x size box. tile=True adds the app-icon background."""
    if tile:
        r = size * 0.22
        ctx.new_path()
        ctx.arc(cx - size / 2 + r, cy - size / 2 + r, r, math.pi, 1.5 * math.pi)
        ctx.arc(cx + size / 2 - r, cy - size / 2 + r, r, 1.5 * math.pi, 2 * math.pi)
        ctx.arc(cx + size / 2 - r, cy + size / 2 - r, r, 0, 0.5 * math.pi)
        ctx.arc(cx - size / 2 + r, cy + size / 2 - r, r, 0.5 * math.pi, math.pi)
        ctx.close_path()
        g = cairo.RadialGradient(cx - size * 0.15, cy - size * 0.45, 0, cx, cy, size * 0.85)
        g.add_color_stop_rgb(0, *ESPRESSO)
        g.add_color_stop_rgb(0.55, *NERO_HI)
        g.add_color_stop_rgb(1, *NERO)
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgba(*ORO, 0.22)
        ctx.set_line_width(size * 0.006)
        ctx.stroke()
        rad = size * (0.34 if not small else 0.38)
    else:
        rad = size * 0.44
    draw_coin(ctx, glyphs, cx, cy - rad * 0.07, rad, detail=not small, shadow=tile and not small)


# ---------------------------------------------------------------- renderers
def surface_png(w, h, draw, path=None):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w), int(h))
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    draw(ctx)
    surf.flush()
    if path:
        surf.write_to_png(path)
    return surf


def to_pil(surf):
    import io
    buf = io.BytesIO()
    surf.write_to_png(buf)
    buf.seek(0)
    return Image.open(buf).convert("RGBA")


def icon(size, glyphs):
    small = size <= 40
    return to_pil(surface_png(size, size, lambda c: draw_mark(c, glyphs, size / 2, size / 2, size,
                                                              tile=True, small=small)))


def logo(height, glyphs, serif, color=PANNA):
    """Horizontal lockup: coin + 'Scontrino' in Bodoni, on transparent."""
    word = "Scontrino"
    cap = height * 0.50
    s = cap / serif.cap
    widths = [serif.record(ch)[1] * s for ch in word]
    track = height * 0.012
    text_w = sum(widths) + track * (len(word) - 1)
    mark_w = height * 0.80
    gap = height * 0.30
    w = int(mark_w + gap + text_w + height * 0.08)

    def draw(ctx):
        draw_mark(ctx, glyphs, mark_w / 2 + height * 0.02, height / 2, height * 0.86, tile=False)
        x = mark_w + gap
        base = height / 2 + cap / 2
        ctx.set_source_rgb(*color)
        for ch, cw in zip(word, widths):
            ops, _ = serif.record(ch)
            ctx.new_path()
            replay(ctx, ops, x, base, s)
            ctx.fill()
            x += cw + track
    return to_pil(surface_png(w, height, draw))


def chevron(size=28):
    def draw(ctx):
        ctx.set_source_rgb(*PANNA)
        ctx.set_line_width(size * 0.12)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.move_to(size * 0.22, size * 0.38)
        ctx.line_to(size * 0.5, size * 0.64)
        ctx.line_to(size * 0.78, size * 0.38)
        ctx.stroke()
    return to_pil(surface_png(size, size, draw))


def svg_icon(glyphs, path):
    """The 512 icon written by cairo's SVG backend: same drawing, real gradients, no raster."""
    surf = cairo.SVGSurface(path, 512, 512)
    ctx = cairo.Context(surf)
    draw_mark(ctx, glyphs, 256, 256, 512, tile=True)
    surf.finish()


def mark_path_json(glyphs):
    """The 'S' outline centred in a 1000-unit-tall box, for the app to draw the mark at any size."""
    ops, _ = glyphs.record("S")
    x0, y0, x1, y1 = glyphs.bounds("S")
    s = 1000 / (y1 - y0)
    return svg_path(ops, -(x0 + x1) / 2 * s, (y0 + y1) / 2 * s, s)


# ---------------------------------------------------------------- installer art
def wizard_large(scale, glyphs, serif):
    w, h = 164 * scale, 314 * scale

    def draw(ctx):
        g = cairo.RadialGradient(w * 0.2, h * 0.1, 0, w * 0.4, h * 0.4, h * 0.9)
        g.add_color_stop_rgb(0, *ESPRESSO)
        g.add_color_stop_rgb(0.5, *NERO_HI)
        g.add_color_stop_rgb(1, *NERO)
        ctx.set_source(g)
        ctx.paint()
        draw_mark(ctx, glyphs, w / 2, h * 0.40, 74 * scale, tile=False)
        word = "Scontrino"
        cap = 17 * scale
        s = cap / serif.cap
        widths = [serif.record(ch)[1] * s for ch in word]
        x = w / 2 - sum(widths) / 2
        ctx.set_source_rgb(*PANNA)
        for ch, cw in zip(word, widths):
            ctx.new_path()
            replay(ctx, serif.record(ch)[0], x, h * 0.40 + 64 * scale, s)
            ctx.fill()
            x += cw
    return to_pil(surface_png(w, h, draw)).convert("RGB")


def wizard_small(scale, glyphs):
    s = 58 * scale
    im = Image.new("RGB", (55 * scale, s), (255, 255, 255))
    mark = icon(int(50 * scale), glyphs)
    im.paste(mark, ((im.width - mark.width) // 2, (s - mark.height) // 2), mark)
    return im


if __name__ == "__main__":
    word = Glyphs(SERIF)
    serif = coin_serif()                         # the S on the coin
    os.makedirs(OUT, exist_ok=True)
    big = icon(512, serif)
    big.save(os.path.join(OUT, "scontrino_icon.png"))
    # small sizes are drawn on their own (simpler mark) instead of shrunk, so they stay legible
    sizes = [16, 24, 32, 48, 64, 128, 256]
    imgs = {s: icon(s, serif) for s in sizes}
    imgs[256].save(os.path.join(OUT, "scontrino_icon.ico"), sizes=[(s, s) for s in sizes],
                   append_images=[imgs[s] for s in sizes[:-1]])
    icon(1024, serif).save(os.path.join(OUT, "scontrino_icon.icns"))
    logo(256, serif, word).save(os.path.join(OUT, "scontrino_logo.png"))
    chevron().save(os.path.join(OUT, "chevron.png"))
    svg_icon(serif, os.path.join(OUT, "scontrino_icon.svg"))
    with open(os.path.join(OUT, "mark_s.txt"), "w", encoding="utf-8") as f:
        f.write(mark_path_json(serif))
    os.makedirs(DOCS, exist_ok=True)
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(DOCS, "icon.png"))
    logo(160, serif, word).save(os.path.join(DOCS, "logo.png"))
    os.makedirs(INSTALLER, exist_ok=True)
    for k in (1, 2):                         # 100% and 200% DPI; Inno Setup picks the best match
        wizard_large(k, serif, word).save(os.path.join(INSTALLER, f"wizard_large_{k}x.bmp"))
        wizard_small(k, serif).save(os.path.join(INSTALLER, f"wizard_small_{k}x.bmp"))
    print("assets written to", os.path.abspath(OUT))
