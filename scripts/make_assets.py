"""Generates the Scontrino brand assets from code (vector, so every size is crisp):

    pip install cairocffi fonttools pillow
    python scripts/make_assets.py

The mark is a *marca da bollo*, the perforated Italian revenue stamp that every receipt and
invoice used to carry: taxes, paperwork and a small piece of Italy in one shape. On it sits a
Bodoni "S" (Bodoni is the typeface of Parma) crossed by the two strokes of the old lira sign,
so the letter reads as money too. A short tricolore rule sits under it, quietly.

Palette (see src/scontrino/theme.py): Nero #0E0D0C, Panna #EFEAE0, Oro #CDB07A,
Salvia #8DB39A, Rosso #D9694E.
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


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


NERO, NERO_HI, ESPRESSO = hexrgb("#0E0D0C"), hexrgb("#1B1815"), hexrgb("#2B231B")
PANNA, ORO = hexrgb("#EFEAE0"), hexrgb("#CDB07A")
SALVIA, ROSSO = hexrgb("#8DB39A"), hexrgb("#D9694E")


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
def stamp_geometry(cx, cy, w, h):
    """Rectangle plus the centres of the perforation holes along its edges."""
    r = w * 0.030                            # hole radius
    holes = []
    nx = max(4, round(w / (r * 3.6)))
    ny = max(4, round(h / (r * 3.6)))
    left, top = cx - w / 2, cy - h / 2
    for i in range(nx + 1):
        x = left + w * i / nx
        holes += [(x, top), (x, top + h)]
    for j in range(1, ny):
        y = top + h * j / ny
        holes += [(left, y), (left + w, y)]
    return (left, top, w, h), holes, r


def draw_stamp(ctx, cx, cy, w, h, paper=PANNA, ink=NERO, detail=True, shadow=True):
    (left, top, sw, sh), holes, r = stamp_geometry(cx, cy, w, h)

    def stamp_path():
        ctx.new_path()
        ctx.rectangle(left, top, sw, sh)
        for (hx, hy) in holes:               # even-odd: every hole is cut out of the paper
            ctx.new_sub_path()
            ctx.arc(hx, hy, r, 0, 2 * math.pi)
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)

    if shadow:                               # soft lift under the paper
        for i in range(10, 0, -1):
            ctx.save()
            ctx.translate(0, w * 0.018)
            stamp_path()
            ctx.set_source_rgba(0, 0, 0, 0.035)
            ctx.set_line_width(i * w * 0.012)
            ctx.stroke_preserve()
            ctx.fill()
            ctx.restore()
    stamp_path()
    g = cairo.LinearGradient(0, top, 0, top + sh)
    g.add_color_stop_rgb(0, *[min(1, c * 1.03) for c in paper])
    g.add_color_stop_rgb(1, *[c * 0.93 for c in paper])
    ctx.set_source(g)
    ctx.fill()
    if not detail:
        return
    # engraved double frame
    m = w * 0.085
    ctx.set_source_rgb(*ink)
    ctx.set_line_width(max(1.0, w * 0.012))
    ctx.rectangle(left + m, top + m, sw - 2 * m, sh - 2 * m)
    ctx.stroke()
    m2 = m + w * 0.03
    ctx.set_line_width(max(0.6, w * 0.0045))
    ctx.rectangle(left + m2, top + m2, sw - 2 * m2, sh - 2 * m2)
    ctx.stroke()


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
    ctx.set_source_rgb(*color)
    ctx.fill()
    return x, y, s, (x0, y0, x1, y1)


def draw_strikes(ctx, cx, cy, w, gap, thick, color, bg):
    """The two strokes of the lira sign (₤): a knock-out halo, then the bar."""
    for dy in (-gap / 2, gap / 2):
        ctx.set_source_rgb(*bg)
        ctx.rectangle(cx - w / 2 + thick, cy + dy - thick / 2 - thick * 0.75, w - 2 * thick, thick * 2.5)
        ctx.fill()
    for dy in (-gap / 2, gap / 2):
        ctx.set_source_rgb(*color)
        ctx.rectangle(cx - w / 2, cy + dy - thick / 2, w, thick)
        ctx.fill()


def draw_tricolore(ctx, cx, y, w, h, ink):
    seg = w / 3
    x = cx - w / 2
    ctx.set_source_rgb(*SALVIA)
    ctx.rectangle(x, y, seg, h)
    ctx.fill()
    ctx.set_source_rgb(*ink)                 # the white third is the paper itself, outlined
    ctx.set_line_width(max(0.6, h * 0.22))
    ctx.rectangle(x + seg + h * 0.11, y + h * 0.11, seg - h * 0.22, h - h * 0.22)
    ctx.stroke()
    ctx.set_source_rgb(*ROSSO)
    ctx.rectangle(x + 2 * seg, y, seg, h)
    ctx.fill()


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
        sw, sh = size * 0.56, size * 0.66
    else:
        sw, sh = size * 0.80, size * 0.94
    draw_stamp(ctx, cx, cy, sw, sh, detail=not small, shadow=tile)
    gh = sh * (0.52 if not small else 0.62)
    gy = cy - sh * (0.03 if not small else 0.0)
    draw_glyph(ctx, glyphs, "S", cx, gy, gh, NERO)
    if not small:
        draw_strikes(ctx, cx, gy + gh * 0.04, sw * 0.46, gh * 0.15, sh * 0.011, NERO, PANNA)
        draw_tricolore(ctx, cx, cy + sh * 0.33, sw * 0.24, sh * 0.022, NERO)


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
    """Horizontal lockup: stamp + 'Scontrino' in Bodoni, on transparent."""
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


def svg_icon(glyphs):
    """Same geometry as icon(512), written out as SVG."""
    size, cx, cy = 512, 256, 256
    sw, sh = size * 0.56, size * 0.66
    (left, top, w, h), holes, r = stamp_geometry(cx, cy, sw, sh)
    hole_d = "".join(f"M{hx + r:.1f} {hy:.1f}a{r:.1f} {r:.1f} 0 1 0 {-2 * r:.1f} 0a{r:.1f} {r:.1f} 0 1 0 {2 * r:.1f} 0Z"
                     for hx, hy in holes)
    gh = sh * 0.52
    gy = cy - sh * 0.03
    ops, _ = glyphs.record("S")
    x0, y0, x1, y1 = glyphs.bounds("S")
    s = gh / (y1 - y0)
    glyph_d = svg_path(ops, cx - (x0 + x1) / 2 * s, gy + (y0 + y1) / 2 * s, s)
    m, m2 = sw * 0.085, sw * 0.085 + sw * 0.03
    bw, gap, th = sw * 0.46, gh * 0.15, sh * 0.011
    bars = "".join(f'<rect x="{cx - bw / 2 + th:.1f}" y="{gy + gh * 0.04 + dy - th / 2 - th * 0.75:.1f}" width="{bw - 2 * th:.1f}" height="{th * 2.5:.1f}" fill="#EFEAE0"/>'
                   for dy in (-gap / 2, gap / 2))
    bars += "".join(f'<rect x="{cx - bw / 2:.1f}" y="{gy + gh * 0.04 + dy - th / 2:.1f}" width="{bw:.1f}" height="{th:.1f}" fill="#0E0D0C"/>'
                    for dy in (-gap / 2, gap / 2))
    tw, ty, tht = sw * 0.24, cy + sh * 0.33, sh * 0.022
    seg = tw / 3
    tx = cx - tw / 2
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <defs>
    <radialGradient id="bg" cx="0.35" cy="0.05" r="0.95">
      <stop offset="0" stop-color="#2B231B"/><stop offset="0.55" stop-color="#1B1815"/><stop offset="1" stop-color="#0E0D0C"/>
    </radialGradient>
    <linearGradient id="paper" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#F6F1E6"/><stop offset="1" stop-color="#DED9D0"/>
    </linearGradient>
  </defs>
  <rect width="512" height="512" rx="113" fill="url(#bg)"/>
  <path fill-rule="evenodd" fill="url(#paper)" d="M{left:.1f} {top:.1f}h{w:.1f}v{h:.1f}h{-w:.1f}Z{hole_d}"/>
  <rect x="{left + m:.1f}" y="{top + m:.1f}" width="{w - 2 * m:.1f}" height="{h - 2 * m:.1f}" fill="none" stroke="#0E0D0C" stroke-width="{sw * 0.012:.1f}"/>
  <rect x="{left + m2:.1f}" y="{top + m2:.1f}" width="{w - 2 * m2:.1f}" height="{h - 2 * m2:.1f}" fill="none" stroke="#0E0D0C" stroke-width="{sw * 0.0045:.1f}"/>
  <path fill="#0E0D0C" d="{glyph_d}"/>
  {bars}
  <rect x="{tx:.1f}" y="{ty:.1f}" width="{seg:.1f}" height="{tht:.1f}" fill="#8DB39A"/>
  <rect x="{tx + seg + tht * 0.11:.1f}" y="{ty + tht * 0.11:.1f}" width="{seg - tht * 0.22:.1f}" height="{tht * 0.78:.1f}" fill="none" stroke="#0E0D0C" stroke-width="{tht * 0.22:.1f}"/>
  <rect x="{tx + 2 * seg:.1f}" y="{ty:.1f}" width="{seg:.1f}" height="{tht:.1f}" fill="#D9694E"/>
</svg>
"""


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
        draw_tricolore(ctx, w / 2, h * 0.40 + 78 * scale, 30 * scale, 2.2 * scale, PANNA)
    return to_pil(surface_png(w, h, draw)).convert("RGB")


def wizard_small(scale, glyphs):
    s = 58 * scale
    im = Image.new("RGB", (55 * scale, s), (255, 255, 255))
    mark = icon(int(50 * scale), glyphs)
    im.paste(mark, ((im.width - mark.width) // 2, (s - mark.height) // 2), mark)
    return im


if __name__ == "__main__":
    serif = Glyphs(SERIF)
    os.makedirs(OUT, exist_ok=True)
    big = icon(512, serif)
    big.save(os.path.join(OUT, "scontrino_icon.png"))
    # small sizes are drawn on their own (simpler mark) instead of shrunk, so they stay legible
    sizes = [16, 24, 32, 48, 64, 128, 256]
    imgs = {s: icon(s, serif) for s in sizes}
    imgs[256].save(os.path.join(OUT, "scontrino_icon.ico"), sizes=[(s, s) for s in sizes],
                   append_images=[imgs[s] for s in sizes[:-1]])
    icon(1024, serif).save(os.path.join(OUT, "scontrino_icon.icns"))
    logo(256, serif, serif).save(os.path.join(OUT, "scontrino_logo.png"))
    chevron().save(os.path.join(OUT, "chevron.png"))
    with open(os.path.join(OUT, "scontrino_icon.svg"), "w", encoding="utf-8") as f:
        f.write(svg_icon(serif))
    with open(os.path.join(OUT, "mark_s.txt"), "w", encoding="utf-8") as f:
        f.write(mark_path_json(serif))
    os.makedirs(DOCS, exist_ok=True)
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(DOCS, "icon.png"))
    logo(160, serif, serif).save(os.path.join(DOCS, "logo.png"))
    os.makedirs(INSTALLER, exist_ok=True)
    for k in (1, 2):                         # 100% and 200% DPI; Inno Setup picks the best match
        wizard_large(k, serif, serif).save(os.path.join(INSTALLER, f"wizard_large_{k}x.bmp"))
        wizard_small(k, serif).save(os.path.join(INSTALLER, f"wizard_small_{k}x.bmp"))
    print("assets written to", os.path.abspath(OUT))
