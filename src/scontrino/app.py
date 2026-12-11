import dataclasses
import math
import os
import re
import threading
import time
from datetime import datetime

from PySide6.QtCore import (QEasingCurve, QEvent, QPoint, QPointF, QPropertyAnimation, QRectF, QSize,
                            Qt, QTimer, QVariantAnimation, Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QGuiApplication, QImage, QKeySequence,
                           QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient, QShortcut)
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QApplication, QComboBox,
                               QFileDialog, QFrame, QGraphicsDropShadowEffect,
                               QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QScrollArea, QSizeGrip, QStackedWidget, QStyledItemDelegate,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import APP_NAME, __version__, ai_vision, core, i18n, ocr, paths, winfx
from .i18n import tr, trn
from .theme import (AMBER, BTN_H, CREAM, CREAM_DIM, CREAM_HI, DANGER, FIELD_H, FOREST, FOREST_DEEP,
                    INK, MOTION, MUTED, OLIVE, ORO, ORO_HI, R_CARD, SAGE, SOFT, STYLE, SURFACE, T_BODY,
                    T_CAPTION, T_LARGE, T_TITLE, css, font, hand_font, mix, ms, px, rgba, serif_font)

TIPOS = ["NF", "CTE", "Serviço", "Fatura"]


# =====================
# THE MARK (vector, drawn at any size): a brass coin with an embossed cifrão (the S of R$)
# =====================
_S_PATH = None


def s_glyph():
    """The Bodoni 'S' of the logo, centred on (0, 0), 1000 units tall (from assets/mark_s.txt)."""
    global _S_PATH
    if _S_PATH is None:
        path = QPainterPath()
        try:
            with open(paths.asset("mark_s.txt"), encoding="utf-8") as f:
                toks = re.findall(r"[MLCQZ]|-?\d+(?:\.\d+)?", f.read())
        except OSError:
            toks = []
        i, cmd = 0, None
        nums = lambda k: [float(t) for t in toks[i:i + k]]      # noqa: E731
        while i < len(toks):
            if toks[i] in "MLCQZ":
                cmd = toks[i]
                i += 1
                if cmd == "Z":
                    path.closeSubpath()
                continue
            if cmd == "M":
                path.moveTo(*nums(2)); i += 2
            elif cmd == "L":
                path.lineTo(*nums(2)); i += 2
            elif cmd == "C":
                a = nums(6); path.cubicTo(*a); i += 6
            elif cmd == "Q":
                a = nums(4); path.quadTo(*a); i += 4
            else:
                i += 1
        _S_PATH = path
    return _S_PATH


BRASS_HI, BRASS_LO = QColor("#F1DCA6"), QColor("#8C6E3C")
BRASS_EDGE, BRASS_DEEP = QColor("#6B5229"), QColor("#4A3719")


def _cifrao(p, c, gh, color, bars):
    bw, over = gh * 0.058, gh * 0.13
    p.setBrush(color)
    for x in ((c.x() - gh * 0.085, c.x() + gh * 0.085) if bars == 2 else (c.x(),)):
        p.drawRect(QRectF(x - bw / 2, c.y() - gh / 2 - over, bw, gh + 2 * over))
    p.save()
    p.translate(c)
    p.scale(gh / 1000, gh / 1000)
    p.drawPath(s_glyph())
    p.restore()


def paint_coin(p, c, r, turn=0.0, detail=None):
    """The brass coin of the logo, centred on c. turn (radians) spins it about its vertical axis:
    the face narrows to an ellipse and the milled edge shows, as when a coin is flipped."""
    detail = r >= 22 if detail is None else detail
    sx = math.cos(turn)
    w = max(0.06, abs(sx))
    side = math.sin(turn)
    th = r * 0.12
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    # the edge: shifted down (seen from a little above) and sideways while spinning
    edge_c = QPointF(c.x() + side * r * 0.16, c.y() + th)
    g = QLinearGradient(edge_c.x() - r, 0, edge_c.x() + r, 0)
    g.setColorAt(0, BRASS_DEEP)
    g.setColorAt(0.4, BRASS_EDGE)
    g.setColorAt(0.75, BRASS_LO)
    g.setColorAt(1, BRASS_DEEP)
    p.setBrush(g)
    p.drawEllipse(edge_c, r * w + abs(side) * r * 0.06, r)
    # face
    fg = QRadialGradient(QPointF(c.x() - r * 0.35 * w, c.y() - r * 0.45), r * 1.2)
    fg.setColorAt(0, BRASS_HI)
    fg.setColorAt(0.45, ORO)
    fg.setColorAt(1, BRASS_LO)
    p.setBrush(fg)
    p.drawEllipse(c, r * w, r)
    # raised rim
    ring = r * (0.84 if detail else 0.80)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(rgba(BRASS_HI, 200), max(1.0, r * 0.035)))
    p.drawEllipse(QPointF(c.x(), c.y() + r * 0.015), ring * w, ring)
    p.setPen(QPen(rgba(BRASS_EDGE, 220), max(1.0, r * 0.035)))
    p.drawEllipse(c, ring * w, ring)
    # embossed cifrão (squeezed with the face while the coin turns)
    p.setPen(Qt.NoPen)
    p.translate(c)
    p.scale(w, 1)
    p.translate(-c)
    gh = r * (0.92 if detail else 1.06)
    bars = 2 if detail else 1
    _cifrao(p, QPointF(c.x(), c.y() + r * 0.025), gh, rgba(BRASS_HI, 220), bars)
    _cifrao(p, c, gh, BRASS_DEEP, bars)
    p.restore()


def paint_mark(p, rect, paper=None, ink=None, detail=None):
    """The coin fitted into rect (kept for callers of the 2.0 stamp mark)."""
    r = min(rect.width(), rect.height()) / 2 * 0.92
    paint_coin(p, QPointF(rect.center().x(), rect.center().y() - r * 0.06), r, 0.0, detail)


class LogoMark(QAbstractButton):
    """Coin + 'Scontrino' in Bodoni. The coin spins in when the window opens, flips once when the
    pointer comes over it, and the whole thing takes you home (the welcome screen) on click."""

    def __init__(self, height=40):
        super().__init__()
        self._h = height
        self._word_font = serif_font(height * 0.66 / 1.12)
        text_w = QFontMetrics(self._word_font).horizontalAdvance("Scontrino")
        self.setFixedSize(int(height + 14 + text_w + 8), height + 6)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self._in = 1.0
        self._turn = 0.0
        self._hover = 0.0
        self._a_in = QVariantAnimation(self)
        self._a_in.setEasingCurve(QEasingCurve.OutCubic)
        self._a_in.valueChanged.connect(lambda v: (setattr(self, "_in", float(v)), self.update()))
        self._a_flip = QVariantAnimation(self)
        self._a_flip.setEasingCurve(QEasingCurve.OutCubic)
        self._a_flip.valueChanged.connect(lambda v: (setattr(self, "_turn", float(v)), self.update()))
        self._a_hover = QVariantAnimation(self)
        self._a_hover.setEasingCurve(QEasingCurve.OutCubic)
        self._a_hover.valueChanged.connect(lambda v: (setattr(self, "_hover", float(v)), self.update()))

    def stamp_in(self, delay=120):
        """Entrance: the coin drops in spinning (two turns) and lands face up."""
        if not ms(1):
            return
        self._in = 0.0
        self.update()
        self._a_in.stop()
        self._a_in.setStartValue(0.0)
        self._a_in.setEndValue(1.0)
        self._a_in.setDuration(1100)
        QTimer.singleShot(delay, self._a_in.start)

    def _flip(self):
        if not ms(1) or self._a_flip.state() == QVariantAnimation.Running:
            return
        self._a_flip.setStartValue(0.0)
        self._a_flip.setEndValue(2 * math.pi)
        self._a_flip.setDuration(700)
        self._a_flip.start()

    def _hover_to(self, v):
        self._a_hover.stop()
        self._a_hover.setStartValue(self._hover)
        self._a_hover.setEndValue(float(v))
        self._a_hover.setDuration(ms(300))
        self._a_hover.start()

    def enterEvent(self, e):
        self._hover_to(1)
        self._flip()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover_to(0)
        super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self._h
        k = self._in
        r = h * 0.44
        c = QPointF(3 + r, self.height() / 2 - r * 0.06)
        drop = (1 - min(1.0, k)) * h * 0.9                # falls from above while spinning
        turn = self._turn + (1 - k) * 4 * math.pi
        p.save()
        p.setOpacity(max(0.0, min(1.0, k * 1.6)))
        if self._hover > 0.01:                            # a warm glint under the coin
            g = QRadialGradient(c, r * 2)
            g.setColorAt(0, rgba(ORO, 60 * self._hover))
            g.setColorAt(1, rgba(ORO, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(c, r * 2, r * 2)
        paint_coin(p, QPointF(c.x(), c.y() - drop), r, turn, detail=False)
        p.restore()
        # the wordmark slides in after the coin lands
        t = max(0.0, min(1.0, (k - 0.55) / 0.45)) if self._a_in.state() else 1.0
        p.setOpacity(t)
        p.setPen(mix(CREAM, ORO_HI, self._hover * 0.6))
        p.setFont(self._word_font)
        x = c.x() + r + 14 - (1 - t) * 10
        p.drawText(QRectF(x, 0, self.width() - x, self.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   "Scontrino")


# =====================
# GLASS PRIMITIVES
# =====================
class HoverMixin:
    """Smooth 0..1 hover value that widgets read while painting."""

    def _init_hover(self):
        self._hover = 0.0
        self._hover_anim = None
        self._kb_focus = False        # focus ring only for keyboard users, never after a click

    def focusInEvent(self, e):
        self._kb_focus = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason,
                                        Qt.ShortcutFocusReason)
        self.update()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self._kb_focus = False
        self.update()
        super().focusOutEvent(e)

    def _go(self, end, ms_=160):
        if self._hover_anim:
            self._hover_anim.stop()
        a = QVariantAnimation(self)
        a.setStartValue(float(self._hover))
        a.setEndValue(float(end))
        a.setDuration(ms_)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.valueChanged.connect(self._on_hover)
        self._hover_anim = a
        a.start()

    def _on_hover(self, v):
        self._hover = v
        self.update()

    def enterEvent(self, e):
        self._go(1)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._go(0, 220)
        super().leaveEvent(e)


def focus_ring(p, rect, r):
    p.save()
    p.setPen(QPen(rgba(ORO, 220), 2))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(rect, r, r)
    p.restore()


def glass_fill(rect, h, top=34, bottom=14, lift=30):
    """Frosted-glass fill: cream veil, brighter at the top edge, brighter on hover."""
    g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    g.setColorAt(0, rgba(CREAM, top + lift * h))
    g.setColorAt(1, rgba(CREAM, bottom + lift * 0.7 * h))
    return g


def glass_edge(rect, h, width=1.0, top=90, bottom=24):
    """Hairline that catches light at the top, like the rim of a glass pane."""
    g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    g.setColorAt(0, rgba(CREAM, top + 60 * h))
    g.setColorAt(1, rgba(CREAM, bottom + 30 * h))
    return QPen(QBrush(g), width)


class GlassButton(HoverMixin, QPushButton):
    """Pill button. kind='glass' is translucent, kind='primary' is solid panna with a brass glow
    and a light sheen that sweeps across on hover, kind='danger' is a terracotta wash (used only
    while a delete waits for its confirmation)."""

    def __init__(self, text="", kind="glass", height=BTN_H, px=T_BODY, weight=QFont.DemiBold,
                 hpad=26, circle=False):
        super().__init__(text)
        self.kind = kind
        self._font = font(px, weight)
        self._hpad = hpad
        self._circle = circle
        self.setFont(self._font)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        if circle:
            self.setFixedSize(height, height)
        else:
            self.setFixedHeight(height)
        self._init_hover()
        self._sheen = -1.0
        self._sheen_anim = QVariantAnimation(self)
        self._sheen_anim.setEasingCurve(QEasingCurve.InOutCubic)
        self._sheen_anim.valueChanged.connect(lambda v: (setattr(self, "_sheen", float(v)), self.update()))

        self._fx = QGraphicsDropShadowEffect(self)
        if kind == "primary":
            self._fx.setColor(rgba(ORO, 90))
            self._fx.setOffset(0, 6)
            self._blur = 34
        else:
            self._fx.setColor(QColor(0, 0, 0, 110))
            self._fx.setOffset(0, 5)
            self._blur = 22
        self._fx.setBlurRadius(self._blur)
        self.setGraphicsEffect(self._fx)

    def setText(self, text):
        super().setText(text)
        self.updateGeometry()

    def sizeHint(self):
        if self._circle:
            return QSize(self.height(), self.height())
        w = QFontMetrics(self._font).horizontalAdvance(self.text()) + 2 * self._hpad
        return QSize(w, self.height())

    def minimumSizeHint(self):
        return self.sizeHint()

    def enterEvent(self, e):
        if self.kind == "primary" and self.isEnabled() and ms(1):
            self._sheen_anim.stop()
            self._sheen_anim.setStartValue(-0.3)
            self._sheen_anim.setEndValue(1.3)
            self._sheen_anim.setDuration(700)
            self._sheen_anim.start()
        super().enterEvent(e)

    def _on_hover(self, v):
        self._fx.setBlurRadius(self._blur + 14 * v)
        self._fx.setOffset(0, (6 if self.kind == "primary" else 5) + 3 * v)
        super()._on_hover(v)

    def changeEvent(self, e):
        if e.type() == QEvent.EnabledChange:
            self._fx.setEnabled(self.isEnabled())
        super().changeEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self._hover
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.isDown():                                   # press = slight shrink
            c = rect.center()
            p.translate(c)
            p.scale(0.96, 0.96)
            p.translate(-c)
        if not self.isEnabled():
            p.setOpacity(0.38)
        r = rect.height() / 2

        if self.kind == "primary":
            fill = CREAM_DIM if self.isDown() else mix(CREAM, CREAM_HI, h)
            p.setPen(Qt.NoPen)
            p.setBrush(fill)
            p.drawRoundedRect(rect, r, r)
            sheen = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            sheen.setColorAt(0, QColor(255, 255, 255, 110))
            sheen.setColorAt(0.55, QColor(255, 255, 255, 0))
            p.setBrush(sheen)
            p.drawRoundedRect(rect, r, r)
            if -0.3 < self._sheen < 1.3:                    # a band of light sweeping across
                x = rect.left() + rect.width() * self._sheen
                g = QLinearGradient(x - 40, 0, x + 40, 0)
                g.setColorAt(0, QColor(255, 255, 255, 0))
                g.setColorAt(0.5, rgba(ORO_HI, 120))
                g.setColorAt(1, QColor(255, 255, 255, 0))
                clip = QPainterPath()
                clip.addRoundedRect(rect, r, r)
                p.save()
                p.setClipPath(clip)
                p.fillRect(rect, g)
                p.restore()
            text_color = INK
        elif self.kind == "danger":                         # a destructive step waiting for a 2nd click
            p.setBrush(rgba(DANGER, 70 + 50 * h))
            p.setPen(QPen(rgba(DANGER, 220), 1.2))
            p.drawRoundedRect(rect, r, r)
            text_color = CREAM_HI
        else:
            p.setBrush(glass_fill(rect, h))
            p.setPen(glass_edge(rect, h))
            p.drawRoundedRect(rect, r, r)
            text_color = mix(CREAM, CREAM_HI, h)

        if self._kb_focus:
            focus_ring(p, rect.adjusted(-1.5, -1.5, 1.5, 1.5), r + 1.5)

        p.setPen(text_color)
        p.setFont(self._font)
        p.drawText(rect, Qt.AlignCenter, self.text())


class Switch(HoverMixin, QAbstractButton):
    """iOS-style toggle. On = salvia track with a panna knob, off = glass track."""

    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(62, 36)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._init_hover()
        self._pos = 0.0
        self._pos_anim = None
        self.toggled.connect(self._slide)

    def _slide(self, on):
        end = 1.0 if on else 0.0
        if not self.isVisible():
            self._pos = end
            self.update()
            return
        if self._pos_anim:
            self._pos_anim.stop()
        a = QVariantAnimation(self)
        a.setStartValue(float(self._pos))
        a.setEndValue(end)
        a.setDuration(ms(260))
        a.setEasingCurve(QEasingCurve.OutBack)
        a.valueChanged.connect(lambda v: (setattr(self, "_pos", v), self.update()))
        self._pos_anim = a
        a.start()

    def showEvent(self, e):
        if self._pos_anim is None:
            self._pos = 1.0 if self.isChecked() else 0.0
        super().showEvent(e)

    def sizeHint(self):
        return QSize(62, 36)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.38)
        h, k = self._hover, max(0.0, min(1.05, self._pos))
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        r = rect.height() / 2

        track = QRectF(rect)
        p.setPen(glass_edge(track, h))
        p.setBrush(glass_fill(track, h, top=40, bottom=24, lift=20))
        p.drawRoundedRect(track, r, r)
        if k > 0:
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(mix(SAGE, CREAM, 0.15 * h), 255 * min(1.0, k)))
            p.drawRoundedRect(track, r, r)

        pad = 4
        d = rect.height() - 2 * pad
        x = rect.left() + pad + (rect.width() - 2 * pad - d) * k
        stretch = 4 * h                                   # the knob widens a little under the finger
        knob = QRectF(x - stretch * k, rect.top() + pad, d + stretch, d)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawRoundedRect(knob.translated(0, 1.5), d / 2, d / 2)
        p.setBrush(CREAM)
        p.drawRoundedRect(knob, d / 2, d / 2)

        if self._kb_focus:
            focus_ring(p, rect.adjusted(-1.5, -1.5, 1.5, 1.5), r + 1.5)


_NOISE = None


def noise_tile():
    """128px tile of faint grain: what makes a blurred surface read as acrylic, not plastic."""
    global _NOISE
    if _NOISE is None:
        import random
        rnd = random.Random(7)
        img = QImage(128, 128, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        for y in range(128):
            for x in range(128):
                v = rnd.randint(0, 255)
                a = rnd.randint(0, 9)
                img.setPixelColor(x, y, QColor(v, v, v, a))
        _NOISE = img
    return _NOISE


def paint_acrylic(widget, p, path, tint_alpha=150, veil=14):
    """Fill `path` (widget coordinates) with acrylic: the window backdrop, heavily blurred,
    under a nero tint, a faint panna veil and grain."""
    win = widget.window()
    blur = getattr(win, "_backdrop_blur", None)
    p.save()
    p.setClipPath(path)
    if blur is not None and not blur.isNull():
        off = widget.mapTo(win, QPoint(0, 0))
        sx = win.width() / blur.width()
        sy = win.height() / blur.height()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(QRectF(-off.x(), -off.y(), blur.width() * sx, blur.height() * sy), blur)
    p.fillPath(path, rgba(INK, tint_alpha))
    g = QLinearGradient(path.boundingRect().topLeft(), path.boundingRect().bottomLeft())
    g.setColorAt(0, rgba(CREAM, veil + 6))
    g.setColorAt(1, rgba(CREAM, max(0, veil - 8)))
    p.fillPath(path, g)
    p.fillPath(path, QBrush(noise_tile()))
    p.restore()


class GlassCard(QFrame):
    """Floating acrylic panel. The window paints its soft drop shadow (see App.paintEvent),
    so the card stays a plain widget and its children render at full speed."""
    floating = True
    radius = R_CARD

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, self.radius, self.radius)
        paint_acrylic(self, p, path)
        p.setBrush(Qt.NoBrush)
        p.setPen(glass_edge(rect, 0, top=52, bottom=12))
        p.drawRoundedRect(rect, self.radius, self.radius)


# =====================
# MOTION HELPERS
# =====================
def fade_in(widget, duration=360, delay=0, rise=14, done=None):
    """Bring a widget in: opacity 0 → 1 while it rises a few pixels. The opacity effect is
    removed at the end, so the widget paints at full speed (and its own effects work) again."""
    # a widget keeps its own effect (buttons have their drop shadow): Qt allows one per widget
    if not ms(1) or widget is None or widget.graphicsEffect() is not None:
        if done:
            done()
        return
    fx = QGraphicsOpacityEffect(widget)
    fx.setOpacity(0.0)
    widget.setGraphicsEffect(fx)
    a = QVariantAnimation(widget)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setDuration(duration)
    a.setEasingCurve(QEasingCurve.OutCubic)
    home = {}

    def step(v):
        try:
            fx.setOpacity(float(v))
        except RuntimeError:
            return
        if rise:
            if "pos" not in home:
                home["pos"] = widget.pos()
            widget.move(home["pos"].x(), home["pos"].y() + int(rise * (1 - float(v))))

    def end():
        try:
            if widget.graphicsEffect() is fx:
                widget.setGraphicsEffect(None)
            par = widget.parentWidget()
            if par is not None and par.layout() is not None:   # let the layout place it again
                par.layout().invalidate()
                par.layout().activate()
            elif "pos" in home:
                widget.move(home["pos"])
        except RuntimeError:
            pass
        if done:
            done()
    a.valueChanged.connect(step)
    a.finished.connect(end)
    widget._fade_anim = a
    QTimer.singleShot(delay, a.start)


def stagger_in(widgets, base=0, step=70, duration=420, rise=16):
    for i, w in enumerate(widgets):
        fade_in(w, duration, base + i * step, rise)


# =====================
# RUBBER STAMP (the "PAGATO" moment)
# =====================
class RubberStamp(QWidget):
    """A rubber stamp that slams onto the screen, holds a beat and fades: used when bills are
    paid ("PAGATO") or a scan lands in the books ("REGISTRATO"). Italian on purpose: it is the
    word on the receipt stamp; the line under it says the same thing in your language."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()
        self.word, self.sub, self.color = "", "", SAGE
        self.t = 0.0
        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.hide)

    def slam(self, word, sub="", color=SAGE, center=None):
        if not ms(1):
            return
        self.word, self.sub, self.color = word, sub, color
        par = self.parentWidget()
        self.setGeometry(par.rect())
        self._c = QPointF(center) if center is not None else QPointF(par.width() / 2, par.height() * 0.48)
        self.show()
        self.raise_()
        self.anim.stop()
        self.anim.setDuration(1500)
        self.anim.start()

    def _step(self, v):
        self.t = float(v)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.t
        land = 0.16                                          # 0..land: falling; then hold; then fade
        if t < land:
            k = QEasingCurve(QEasingCurve.InCubic).valueForProgress(t / land)
            scale, alpha = 2.1 - 1.1 * k, k
        else:
            scale = 1.0 + 0.04 * max(0.0, 1 - (t - land) / 0.08)   # a tiny bounce on impact
            alpha = 1.0 if t < 0.72 else max(0.0, 1 - (t - 0.72) / 0.28)
        f = serif_font(46)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 6)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(self.word)
        box = QRectF(-tw / 2 - 34, -fm.height() / 2 - 18, tw + 68, fm.height() + 36)
        p.translate(self._c)
        p.rotate(-11)
        p.scale(scale, scale)
        p.setOpacity(alpha * 0.92)
        if t >= land:                                        # ink splash ring on impact
            k = min(1.0, (t - land) / 0.25)
            p.setPen(QPen(rgba(self.color, 90 * (1 - k)), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(box.adjusted(-40 * k, -24 * k, 40 * k, 24 * k), 18 + 10 * k, 18 + 10 * k)
        col = self.color
        p.setPen(QPen(col, 5))
        p.setBrush(rgba(INK, 60))
        p.drawRoundedRect(box, 16, 16)
        p.setPen(QPen(col, 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(box.adjusted(8, 8, -8, -8), 10, 10)
        p.setPen(col)
        p.setFont(f)
        p.drawText(box, Qt.AlignCenter, self.word)
        if self.sub:
            p.setFont(font(T_BODY, QFont.DemiBold))
            p.drawText(QRectF(box.left(), box.bottom() + 8, box.width(), 30), Qt.AlignCenter, self.sub)


# =====================
# DROP ZONE
# =====================
class DropZone(HoverMixin, QWidget):
    """Where PDFs come in. While a file is being read, a little receipt prints out of the bubble;
    while a file is dragged over the window, the border becomes marching dashes."""
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedHeight(124)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._init_hover()
        self._busy = False
        self._busy_left = 0
        self._drag = False
        self.busy_title = tr("Reading PDFs…")
        self.busy_file = ""
        self._t = 0.0
        self._clock = QTimer(self)
        self._clock.timeout.connect(self._tick)

    def _tick(self):
        self._t += 0.033
        self.update()

    def _need_clock(self):
        if self._busy or self._drag:
            if not self._clock.isActive():
                self._clock.start(33)
        else:
            self._clock.stop()

    def set_drag(self, on):
        self._drag = on
        self._go(1 if on else 0, 180)
        self._need_clock()

    def set_busy(self, on, left=0, current=""):
        self._busy = on
        self._busy_left = left
        if current:
            self.busy_file = current
        if not on:
            self.busy_file = ""
        self._need_clock()
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit()
        else:
            super().keyPressEvent(e)

    def _receipt(self, p, bubble):
        """A receipt slip feeding out of the bubble, line by line, on a loop."""
        cyc = (self._t * 0.6) % 1.0
        w = bubble.width() * 0.46
        full = bubble.height() * 0.62
        h = full * min(1.0, cyc * 1.3)
        x = bubble.center().x() - w / 2
        top = bubble.top() + bubble.height() * 0.22
        p.save()
        p.setClipRect(QRectF(bubble.left(), top, bubble.width(), bubble.height()))
        slip = QPainterPath()
        slip.moveTo(x, top)
        slip.lineTo(x + w, top)
        slip.lineTo(x + w, top + h)
        teeth = 5
        for i in range(teeth):                       # zig-zag torn edge
            slip.lineTo(x + w - (i + 0.5) * w / teeth, top + h + 3)
            slip.lineTo(x + w - (i + 1) * w / teeth, top + h)
        slip.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(CREAM)
        p.drawPath(slip)
        p.setPen(QPen(rgba(INK, 150), 1.4, Qt.SolidLine, Qt.RoundCap))
        y = top + 5
        n = 0
        while y < top + h - 3:
            ww = w * (0.55 if n % 3 == 2 else 0.75)
            p.drawLine(QPointF(x + 4, y), QPointF(x + 4 + ww - 8, y))
            y += 4.5
            n += 1
        p.restore()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self._hover
        rect = QRectF(self.rect()).adjusted(6, 6, -6, -6)
        radius = R_CARD + 4

        # soft halo, grows when hovered or when a file is dragged over
        p.setPen(Qt.NoPen)
        for i in range(1, 5):
            p.setBrush(rgba(ORO if self._drag else CREAM, 16 * h * (5 - i) / 4))
            p.drawRoundedRect(rect.adjusted(-i * 2, -i * 2, i * 2, i * 2), radius + i * 2, radius + i * 2)

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        paint_acrylic(self, p, path, tint_alpha=130, veil=16 + int(22 * h))
        p.setBrush(Qt.NoBrush)
        if self._drag:
            pen = QPen(rgba(ORO, 230), 2, Qt.CustomDashLine, Qt.RoundCap)
            pen.setDashPattern([6, 5])
            pen.setDashOffset(-self._t * 30)
            p.setPen(pen)
        else:
            p.setPen(glass_edge(rect, h, width=1.4, top=70, bottom=18))
        p.drawRoundedRect(rect, radius, radius)

        # icon bubble
        size = 64
        bx, by = rect.left() + 28, rect.center().y() - size / 2
        bubble = QRectF(bx, by, size, size)
        on = h > 0.5 or self._busy
        p.setPen(Qt.NoPen)
        if self._busy:
            pulse = 0.5 + 0.5 * math.sin(self._t * 4)
            p.setBrush(rgba(ORO, 40 + 40 * pulse))
            p.drawEllipse(bubble.adjusted(-5, -5, 5, 5))
        p.setBrush(ORO if on else rgba(CREAM, 34))
        p.drawEllipse(bubble)
        if self._busy:
            self._receipt(p, bubble)
        else:
            lift = -4 * h + (2 * math.sin(self._t * 6) if self._drag else 0)
            pen = QPen(INK if on else CREAM, 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            mx, my = bubble.center().x(), bubble.center().y() + lift
            p.drawLine(QPointF(mx, my + 12), QPointF(mx, my - 12))
            p.drawLine(QPointF(mx - 10, my - 2), QPointF(mx, my - 12))
            p.drawLine(QPointF(mx + 10, my - 2), QPointF(mx, my - 12))

        tx = bx + size + 24
        if self._busy:
            title = self.busy_title
            name = os.path.basename(self.busy_file)
            sub = ((name + "  ·  ") if name else "") + (trn("{n} left", "{n} left", self._busy_left)
                                                       if self._busy_left > 1 else tr("Almost there"))
        elif self._drag:
            title = tr("Drop to read them")
            sub = tr("PDFs only · they go straight into the list below")
        else:
            title = tr("Drop invoices, bills and boletos here")
            sub = tr("or click to browse · PDFs, several at once")
        p.setPen(CREAM)
        p.setFont(font(T_TITLE, QFont.DemiBold))
        fm = QFontMetrics(p.font())
        p.drawText(QRectF(tx, rect.center().y() - 34, rect.right() - tx - 16, 34),
                   Qt.AlignLeft | Qt.AlignVCenter, fm.elidedText(title, Qt.ElideRight, int(rect.right() - tx - 16)))
        p.setPen(SOFT)
        p.setFont(font(T_BODY))
        fm = QFontMetrics(p.font())
        p.drawText(QRectF(tx, rect.center().y() + 2, rect.right() - tx - 16, 26),
                   Qt.AlignLeft | Qt.AlignVCenter, fm.elidedText(sub, Qt.ElideMiddle, int(rect.right() - tx - 16)))

        if self._kb_focus:
            focus_ring(p, rect.adjusted(-3, -3, 3, 3), radius + 3)


# =====================
# LIST ROWS
# =====================
FLAG_ROLE = Qt.UserRole + 1       # True on a required cell that is still empty
CONF_ROLE = Qt.UserRole + 2       # 0..1: how sure the reader was of this cell
BORN_ROLE = Qt.UserRole + 3       # time.monotonic() when the row arrived (brief brass flash)
LOW_CONF = 0.6


class RowDelegate(QStyledItemDelegate):
    """Hairline between rows, a soft rounded red wash on required cells that are empty, an amber
    wash on values the reader wasn't sure of, and a brief brass flash on rows that just arrived."""

    def paint(self, painter, option, index):
        born = index.data(BORN_ROLE)
        if born:
            age = time.monotonic() - born
            if age < 1.2:
                painter.save()
                painter.fillRect(option.rect, rgba(ORO, 60 * (1 - age / 1.2)))
                painter.restore()
        flag, conf = index.data(FLAG_ROLE), index.data(CONF_ROLE)
        if flag or (conf is not None and conf < LOW_CONF):
            painter.save()
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(rgba(DANGER, 105) if flag else rgba(AMBER, 70))
            painter.drawRoundedRect(QRectF(option.rect).adjusted(6, 9, -6, -9), 12, 12)
            painter.restore()
        super().paint(painter, option, index)
        painter.save()
        painter.setPen(rgba(CREAM, 20))
        painter.drawLine(option.rect.bottomLeft(), option.rect.bottomRight())
        painter.restore()


# =====================
# EMPTY STATE
# =====================
class EmptyState(QWidget):
    """Friendly hint centred over the list while it has no rows."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(6)
        title = QLabel(tr("Nothing scanned yet"))
        title.setAlignment(Qt.AlignCenter)
        title.setFont(hand_font(40))
        title.setStyleSheet(f"color: {ORO.name()};")
        sub = QLabel(tr("Drop PDFs above: each one is read, checked and listed here for you to review."))
        sub.setAlignment(Qt.AlignCenter)
        sub.setFont(font(T_BODY))
        sub.setStyleSheet(f"color: {MUTED.name()};")
        lay.addWidget(title)
        lay.addWidget(sub)


# =====================
# TOAST
# =====================
class Toast(QWidget):
    """One line of feedback that slides up from the bottom, waits, and slides away."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.text, self.error = "", False
        self._f = font(T_BODY, QFont.Medium)
        self._v = 0.0
        self.anim = QVariantAnimation(self)
        self.anim.setEasingCurve(QEasingCurve.OutBack)
        self.anim.valueChanged.connect(self._step)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(lambda: self._go(0.0, 260, QEasingCurve.InCubic))
        self.hide()

    def _go(self, end, dur, curve=QEasingCurve.OutBack):
        self.anim.stop()
        self.anim.setEasingCurve(curve)
        self.anim.setStartValue(self._v)
        self.anim.setEndValue(end)
        self.anim.setDuration(ms(dur) or 1)
        self.anim.start()

    def _step(self, v):
        self._v = float(v)
        self._place()
        self.update()
        if self._v <= 0.001 and self.anim.endValue() == 0.0:
            self.hide()

    def _place(self):
        par = self.parentWidget()
        fm = QFontMetrics(self._f)
        maxw = max(320, par.width() - 160)
        w = min(maxw, fm.horizontalAdvance(self.text) + 86)
        h = 54
        y = par.height() - 150 + int((1 - min(1.0, self._v)) * 40)
        self.setGeometry((par.width() - w) // 2, y, w, h)

    def show_message(self, text, error=False, ms_=3200):
        self.text, self.error = text, error
        self._place()
        self.show()
        self.raise_()
        self._go(1.0, 380)
        self.timer.start(ms_)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(max(0.0, min(1.0, self._v)))
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        r = rect.height() / 2
        p.setPen(QPen(DANGER if self.error else rgba(CREAM, 70), 1))
        p.setBrush(QColor(24, 21, 19, 240))
        p.drawRoundedRect(rect, r, r)
        dot = QPointF(rect.left() + 26, rect.center().y())
        p.setPen(Qt.NoPen)
        p.setBrush(rgba(DANGER if self.error else ORO, 70))
        p.drawEllipse(dot, 8, 8)
        p.setBrush(DANGER if self.error else ORO)
        p.drawEllipse(dot, 4, 4)
        p.setPen(CREAM)
        p.setFont(self._f)
        fm = QFontMetrics(self._f)
        p.drawText(rect.adjusted(46, 0, -22, 0), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(self.text, Qt.ElideMiddle, int(rect.width() - 68)))


# =====================
# READER CHIP + SETTINGS SHEET
# =====================
class ReaderChip(HoverMixin, QAbstractButton):
    """Shows which reader scans the PDFs (AI model or local reader); click for Settings."""

    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedHeight(FIELD_H)
        self._init_hover()
        self.ai, self.title, self.sub = False, "", ""
        self._t = 0.0
        self._pulse = QTimer(self)
        self._pulse.timeout.connect(self._tick)

    def _tick(self):
        self._t += 0.05
        self.update()

    def set_state(self, ai, title, sub):
        self.ai, self.title, self.sub = ai, title, sub
        w = max(QFontMetrics(font(15, QFont.DemiBold)).horizontalAdvance(title),
                QFontMetrics(font(12)).horizontalAdvance(sub))
        self.setFixedWidth(w + 92)
        if ai and ms(1):
            self._pulse.start(50)
        else:
            self._pulse.stop()
        self.update()

    def sizeHint(self):
        return QSize(self.width(), FIELD_H)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self._hover
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        r = rect.height() / 2
        p.setBrush(glass_fill(rect, h, top=26, bottom=12, lift=26))
        p.setPen(glass_edge(rect, h))
        p.drawRoundedRect(rect, r, r)
        # status dot: brass + breathing halo when the AI is live
        c = QPointF(rect.left() + 24, rect.center().y())
        if self.ai:
            k = 0.5 + 0.5 * math.sin(self._t * 2.2)
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(ORO, 40 + 50 * k))
            p.drawEllipse(c, 7 + 4 * k, 7 + 4 * k)
        p.setPen(Qt.NoPen)
        p.setBrush(ORO if self.ai else rgba(CREAM, 120))
        p.drawEllipse(c, 4.5, 4.5)
        tx = rect.left() + 44
        p.setPen(CREAM)
        p.setFont(font(15, QFont.DemiBold))
        p.drawText(QRectF(tx, rect.top() + 4, rect.width() - 70, 21), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setPen(MUTED)
        p.setFont(font(12))
        p.drawText(QRectF(tx, rect.top() + 23, rect.width() - 70, 17), Qt.AlignLeft | Qt.AlignVCenter, self.sub)
        p.setPen(QPen(rgba(CREAM, 150 + 90 * h), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        x, y = rect.right() - 24 + 3 * h, rect.center().y()
        p.drawLine(QPointF(x - 4, y - 4), QPointF(x, y))
        p.drawLine(QPointF(x - 4, y + 4), QPointF(x, y))
        if self._kb_focus:
            focus_ring(p, rect.adjusted(-1.5, -1.5, 1.5, 1.5), r + 1.5)


class Sheet(GlassCard):
    radius = 30

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, self.radius, self.radius)
        paint_acrylic(self, p, path, tint_alpha=190, veil=18)
        p.setBrush(Qt.NoBrush)
        p.setPen(glass_edge(rect, 0, top=70, bottom=16))
        p.drawRoundedRect(rect, self.radius, self.radius)


class SidePanel(QWidget):
    """Overlay: dimmed scrim + a floating acrylic sheet sliding in from the right.
    Every panel in the app (settings, new entry, document details) moves and closes the same way:
    Esc or a click on the dimmed area closes it."""
    W = px(470)
    closed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.hide()
        self._fade = 0.0
        self.sheet = Sheet(self)
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def show_panel(self):
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self._anim.setEasingCurve(QEasingCurve.OutQuint)
        self._animate(1.0, 420)

    def close_panel(self):
        self._anim.setEasingCurve(QEasingCurve.InCubic)
        self._animate(0.0, 220)

    def _animate(self, end, dur):
        self._anim.stop()
        self._anim.setStartValue(self._fade)
        self._anim.setEndValue(end)
        self._anim.setDuration(ms(dur) or 1)
        self._anim.start()

    def _step(self, v):
        self._fade = v
        self._place()
        self.update()
        if v <= 0.001 and self._anim.endValue() == 0.0:
            self.hide()
            self.closed.emit()

    def _place(self):
        m = 18
        h = self.height() - 2 * m
        x = self.width() - self.W - m + int((1 - self._fade) * (self.W + 40))
        self.sheet.setGeometry(x, m, self.W, h)

    def resizeEvent(self, e):
        self._place()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 30, 30)
        p.fillPath(clip, rgba(INK, 120 * self._fade))
        r = QRectF(self.sheet.geometry())
        p.setPen(Qt.NoPen)
        for i in range(10, 0, -1):
            p.setBrush(QColor(0, 0, 0, int(9 * self._fade)))
            p.drawRoundedRect(r.adjusted(-i * 2, -i * 2 + 10, i * 2, i * 2 + 10), 30 + i * 2, 30 + i * 2)

    def mousePressEvent(self, e):
        if not self.sheet.geometry().contains(e.position().toPoint()):
            self.close_panel()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_panel()
        else:
            super().keyPressEvent(e)


def caption_label(text):
    l = QLabel(text)
    l.setFont(font(T_CAPTION - 1, QFont.DemiBold))
    l.setStyleSheet(f"color: {MUTED.name()}; padding-left: 6px; letter-spacing: 1px;")
    return l


def section_label(text):
    l = QLabel(text)
    l.setFont(hand_font(26))
    l.setStyleSheet(f"color: {ORO.name()};")
    return l


def switch_row(text, sw, hint=""):
    row = QHBoxLayout()
    col = QVBoxLayout()
    col.setSpacing(0)
    lbl = QLabel(text)
    lbl.setFont(font(15, QFont.Medium))
    lbl.setStyleSheet(f"color: {CREAM.name()};")
    col.addWidget(lbl)
    if hint:
        h = QLabel(hint)
        h.setFont(font(12))
        h.setWordWrap(True)
        h.setStyleSheet(f"color: {MUTED.name()};")
        col.addWidget(h)
    row.addLayout(col, 1)
    row.addWidget(sw, 0, Qt.AlignVCenter)
    return row


class SettingsPanel(SidePanel):
    """One sheet for everything that is set once: how documents are read, the language, the look."""
    saved = Signal()
    _tested = Signal(bool, str)
    _models = Signal(list, str)

    def __init__(self, parent):
        super().__init__(parent)
        outer = QVBoxLayout(self.sheet)
        outer.setContentsMargins(30, 26, 30, 26)
        outer.setSpacing(12)

        head = QHBoxLayout()
        title = QLabel(tr("Settings"))
        title.setFont(serif_font(30))
        title.setStyleSheet(f"color: {CREAM.name()};")
        close = GlassButton("✕", height=36, px=14, circle=True)
        close.setToolTip(tr("Close (Esc)"))
        close.clicked.connect(self.close_panel)
        head.addWidget(title)
        head.addStretch()
        head.addWidget(close)
        outer.addLayout(head)

        body = QWidget()
        body.setObjectName("settingsBody")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(10)

        # ---- reader ----
        lay.addWidget(section_label(tr("How documents are read")))
        sub = QLabel(tr("A vision AI model reads the page like a person does: layout, stamps, handwriting "
                        "and low-quality scans. Barcodes, access keys and PIX codes are always checked "
                        "on top, digit by digit."))
        sub.setWordWrap(True)
        sub.setFont(font(T_CAPTION))
        sub.setStyleSheet(f"color: {SOFT.name()};")
        lay.addWidget(sub)

        self.sw_ai = Switch()
        lay.addLayout(switch_row(tr("Read documents with AI"), self.sw_ai))
        self.ai_box = QWidget()
        al = QVBoxLayout(self.ai_box)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(8)
        al.addWidget(caption_label(tr("PROVIDER")))
        self.cb_provider = QComboBox()
        for key, prov in ai_vision.PROVIDERS.items():
            self.cb_provider.addItem(tr(prov["label"]), key)
        al.addWidget(self.cb_provider)
        al.addWidget(caption_label(tr("MODEL")))
        mrow = QHBoxLayout()
        mrow.setSpacing(8)
        self.cb_model = QComboBox()
        self.cb_model.setEditable(True)
        self.cb_model.setInsertPolicy(QComboBox.NoInsert)
        self.btn_fetch = GlassButton("↻", height=FIELD_H, px=17, circle=True)
        self.btn_fetch.setToolTip(tr("Load the vision models this provider offers"))
        mrow.addWidget(self.cb_model, 1)
        mrow.addWidget(self.btn_fetch)
        al.addLayout(mrow)
        self.lbl_key = caption_label(tr("API KEY"))
        al.addWidget(self.lbl_key)
        self.in_key = QLineEdit()
        self.in_key.setEchoMode(QLineEdit.Password)
        al.addWidget(self.in_key)
        self.lbl_url = caption_label(tr("SERVER ADDRESS"))
        al.addWidget(self.lbl_url)
        self.in_url = QLineEdit()
        self.in_url.setPlaceholderText("http://localhost:1234/v1")
        al.addWidget(self.in_url)
        self.sw_verify = Switch()
        al.addLayout(switch_row(tr("Second look at doubtful values"), self.sw_verify,
                                tr("One short extra call re-reads only what the model wasn't sure of")))
        self.sw_fallback = Switch()
        al.addLayout(switch_row(tr("Use the local reader if the AI fails"), self.sw_fallback))
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setFont(font(T_CAPTION))
        self.status.setMinimumHeight(30)
        al.addWidget(self.status)
        lay.addWidget(self.ai_box)
        self.sw_ocr = Switch()
        lay.addLayout(switch_row(tr("Local OCR for scanned PDFs"), self.sw_ocr,
                                 tr("Offline. Slower, and best on clean prints")))

        # ---- look & language ----
        lay.addSpacing(6)
        lay.addWidget(section_label(tr("Language and look")))
        from .finance_ui import Segmented
        self.seg_lang = Segmented(["Português (BR)", "English"], height=50)
        lay.addWidget(self.seg_lang)
        self.sw_motion = Switch()
        lay.addLayout(switch_row(tr("Reduce motion"), self.sw_motion,
                                 tr("No stamps, count-ups or big entrances")))
        self.sw_acrylic = Switch()
        lay.addLayout(switch_row(tr("Acrylic window (Windows)"), self.sw_acrylic))
        self.sw_acrylic.setEnabled(winfx.supported())
        ver = QLabel(f"Scontrino {__version__}")
        ver.setFont(font(12))
        ver.setStyleSheet(f"color: {MUTED.name()}; padding-left: 6px;")
        lay.addSpacing(6)
        lay.addWidget(ver)
        lay.addStretch()

        scroll = QScrollArea()
        scroll.setWidget(body)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea, QWidget#settingsBody { background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)
        outer.addWidget(scroll, 1)

        btns = QHBoxLayout()
        self.btn_test = GlassButton(tr("Test connection"))
        self.btn_save = GlassButton(tr("Save"), kind="primary", hpad=40)
        btns.addWidget(self.btn_test)
        btns.addStretch()
        btns.addWidget(self.btn_save)
        outer.addLayout(btns)

        self.cb_provider.currentIndexChanged.connect(self._provider_changed)
        self.btn_fetch.clicked.connect(self._fetch)
        self.btn_test.clicked.connect(self._test)
        self.btn_save.clicked.connect(self._save)
        self.sw_ai.toggled.connect(self._ai_toggled)
        self._tested.connect(self._on_tested)
        self._models.connect(self._on_models)
        self._keys = {}
        self._prev_provider = None
        self.lang_choice = i18n.lang()

    def _ai_toggled(self, on):
        self.ai_box.setVisible(on)
        self.btn_test.setVisible(on)

    # ----- data -----
    def load(self, st):
        self.settings = st
        self._keys = dict(st.api_keys)
        self.sw_ai.setChecked(st.enabled)
        self._ai_toggled(st.enabled)
        self.sw_fallback.setChecked(st.ocr_fallback)
        self.sw_verify.setChecked(st.verify)
        self.sw_ocr.setChecked(st.local_ocr)
        self.sw_motion.setChecked(st.reduce_motion)
        self.sw_acrylic.setChecked(st.window_acrylic and winfx.supported())
        self.seg_lang.set_index(0 if i18n.lang() == "pt" else 1, emit=False)
        self._prev_provider = None
        i = max(0, self.cb_provider.findData(st.provider))
        self.cb_provider.blockSignals(True)
        self.cb_provider.setCurrentIndex(i)
        self.cb_provider.blockSignals(False)
        self._provider_changed(keep_model=st.model)
        self.in_url.setText(st.base_url)

    def _current(self):
        prov = self.cb_provider.currentData()
        self._keys[prov] = self.in_key.text().strip()
        st = dataclasses.replace(self.settings)
        st.enabled = self.sw_ai.isChecked()
        st.provider = prov
        st.model = self.cb_model.currentText().strip()
        st.api_keys = {k: v for k, v in self._keys.items() if v}
        st.base_url = self.in_url.text().strip() if prov == "custom" or self.in_url.text().strip() != \
            ai_vision.PROVIDERS[prov]["base_url"] else ""
        st.ocr_fallback = self.sw_fallback.isChecked()
        st.verify = self.sw_verify.isChecked()
        st.local_ocr = self.sw_ocr.isChecked()
        st.reduce_motion = self.sw_motion.isChecked()
        st.window_acrylic = self.sw_acrylic.isChecked()
        return st

    def _provider_changed(self, *_, keep_model=None):
        if self._prev_provider:
            self._keys[self._prev_provider] = self.in_key.text().strip()
        key = self.cb_provider.currentData()
        prov = ai_vision.PROVIDERS[key]
        self._prev_provider = key
        self.cb_model.clear()
        self.cb_model.addItems(prov["models"])
        self.cb_model.setCurrentText(keep_model or (prov["models"][0] if prov["models"] else ""))
        self.in_key.setText(self._keys.get(key, ""))
        self.in_key.setPlaceholderText(tr(prov["key_hint"]))
        self.in_url.setText("" if key != "custom" else self.in_url.text())
        self.in_url.setPlaceholderText(prov["base_url"] or "http://localhost:1234/v1")
        custom = key == "custom"
        self.lbl_url.setVisible(custom)
        self.in_url.setVisible(custom)
        self.lbl_key.setVisible(key != "ollama")
        self.in_key.setVisible(key != "ollama")
        tip = {"nvidia": tr("Free key: build.nvidia.com → sign in → Get API Key. Nemotron 3.5 Super VL is a free endpoint."),
               "openrouter": tr("Free key: openrouter.ai → Keys. Models ending in :free cost nothing."),
               "ollama": tr("Install Ollama, then run:  ollama pull glm-ocr   (small, offline, made for documents)."),
               "custom": tr("Any OpenAI-compatible server: LM Studio, vLLM, DashScope, SiliconFlow…")}[key]
        self._status(tip, None)

    def _status(self, text, ok):
        color = SOFT if ok is None else (SAGE if ok else DANGER)
        self.status.setStyleSheet(f"color: {color.name()};")
        self.status.setText(text)

    def _fetch(self):
        st = self._current()
        self._status(tr("Loading models…"), None)
        threading.Thread(target=lambda: self._run_fetch(st), daemon=True).start()

    def _run_fetch(self, st):
        try:
            self._models.emit(ai_vision.list_models(st), "")
        except Exception as err:
            self._models.emit([], str(err))

    def _on_models(self, ids, err):
        if err:
            return self._status(tr("Couldn't load the list: {err}", err=err), False)
        cur = self.cb_model.currentText()
        self.cb_model.clear()
        self.cb_model.addItems(ids)
        self.cb_model.setCurrentText(cur)
        self._status(trn("{n} vision model available. You can also type any model id.",
                         "{n} vision models available. You can also type any model id.", len(ids)), True)

    def _test(self):
        st = self._current()
        self.btn_test.setEnabled(False)
        self._status(tr("Talking to {model}…", model=st.short_model()), None)
        threading.Thread(target=lambda: self._run_test(st), daemon=True).start()

    def _run_test(self, st):
        try:
            reply = ai_vision.test_connection(st)
            self._tested.emit(True, tr("Connected · {model} answered “{reply}”", model=st.short_model(), reply=reply))
        except Exception as err:
            self._tested.emit(False, str(err))

    def _on_tested(self, ok, msg):
        self.btn_test.setEnabled(True)
        self._status(msg, ok)

    def _save(self):
        st = self._current()
        if st.enabled:
            ok, why = st.ready()
            if not ok:
                return self._status(tr(why), False)
        try:
            st.save()
        except OSError as err:
            return self._status(tr("Couldn't save: {err}", err=err), False)
        self.settings = st
        self.lang_choice = "pt" if self.seg_lang.index() == 0 else "en"
        self.saved.emit()
        self.close_panel()

    def open_panel(self, st):
        self.load(st)
        self.show_panel()


# =====================
# DOCUMENT DETAILS SHEET
# =====================
def _brl(v):
    try:
        return "R$ " + core.fmt_money(float(v))
    except (TypeError, ValueError):
        return ""


class DetailsPanel(SidePanel):
    """Everything one scanned document said: the checks that passed or failed, who issued it and to
    whom, the amounts and taxes (ICMS, IPI, PIS, COFINS, ISS and the new IBS / CBS), installments,
    how to pay it (typed line, PIX), the main items. Long codes can be copied with one click."""
    W = px(520)

    def __init__(self, parent, notify):
        super().__init__(parent)
        self.notify = notify
        outer = QVBoxLayout(self.sheet)
        outer.setContentsMargins(30, 26, 30, 24)
        outer.setSpacing(10)
        head = QHBoxLayout()
        self.title = QLabel(tr("Document"))
        self.title.setFont(serif_font(28))
        self.title.setStyleSheet(f"color: {CREAM.name()};")
        close = GlassButton("✕", height=36, px=14, circle=True)
        close.setToolTip(tr("Close (Esc)"))
        close.clicked.connect(self.close_panel)
        head.addWidget(self.title, 1)
        head.addWidget(close)
        outer.addLayout(head)
        self.sub = QLabel("")
        self.sub.setFont(font(T_CAPTION))
        self.sub.setStyleSheet(f"color: {SOFT.name()};")
        self.sub.setWordWrap(True)
        outer.addWidget(self.sub)
        self.body = QWidget()
        self.body.setObjectName("detailsBody")
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(0, 4, 8, 4)
        self.lay.setSpacing(8)
        scroll = QScrollArea()
        scroll.setWidget(self.body)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea, QWidget#detailsBody { background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)
        outer.addWidget(scroll, 1)

    def _clear(self):
        while self.lay.count():
            it = self.lay.takeAt(0)
            w = it.widget()
            if w:
                w.hide()
                w.deleteLater()
            elif it.layout():
                while it.layout().count():
                    c = it.layout().takeAt(0).widget()
                    if c:
                        c.hide()
                        c.deleteLater()

    def _line(self, left, right, color=CREAM, bold=False):
        row = QHBoxLayout()
        a = QLabel(left)
        a.setFont(font(14))
        a.setStyleSheet(f"color: {SOFT.name()};")
        b = QLabel(right)
        b.setFont(font(14, QFont.DemiBold if bold else QFont.Medium))
        b.setStyleSheet(f"color: {color.name()};")
        b.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        b.setWordWrap(True)
        b.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row.addWidget(a)
        row.addWidget(b, 1)
        self.lay.addLayout(row)

    def _copy_row(self, label, value):
        row = QHBoxLayout()
        a = QLabel(f"<span style='color:{SOFT.name()}'>{label}</span><br>"
                   f"<span style='color:{CREAM.name()}; font-family:monospace'>{value}</span>")
        a.setFont(font(13))
        a.setWordWrap(True)
        a.setTextInteractionFlags(Qt.TextSelectableByMouse)
        b = GlassButton(tr("Copy"), height=36, px=13, hpad=16)

        def copy():
            QGuiApplication.clipboard().setText(re.sub(r"\s", "", value) if label != "PIX" else value)
            self.notify(tr("{what} copied", what=label))
        b.clicked.connect(copy)
        row.addWidget(a, 1)
        row.addWidget(b, 0, Qt.AlignVCenter)
        self.lay.addLayout(row)

    def open_for(self, name, x):
        from . import docintel
        self._clear()
        d = x.details or {}
        self.title.setText(name)
        src = {"ai": tr("Read by the AI model"), "ocr": tr("Read with local OCR"),
               "text": tr("Read from the PDF text")}[x.source]
        self.sub.setText(src + ("  ·  " + tr("verified by check digits") if x.verified else ""))

        # checks
        self.lay.addWidget(section_label(tr("Checks")))
        if not x.checks:
            self.lay.addWidget(self._muted(tr("Nothing on this document has a check digit to test.")))
        for c in x.checks:
            l = QLabel(("✓  " if c.ok else "!  ") + tr(c.text, **{k: (tr(v) if isinstance(v, str) and k == "field"
                                                                        else v) for k, v in c.args.items()}))
            l.setFont(font(14, QFont.Medium))
            l.setWordWrap(True)
            l.setStyleSheet(f"color: {(SAGE if c.ok else AMBER).name()};")
            self.lay.addWidget(l)
        low = [core.HEADERS[col].replace("\n", " ") for col, v in x.confidence.items()
               if v < LOW_CONF and col != core.COMP]
        if low:
            self.lay.addWidget(self._muted(tr("Please double-check: {fields}", fields=", ".join(low))))

        # parties
        forn, cnpj = (x.row[core.FORN], docintel.fmt_cnpj(d.get("cnpj_fornecedor", "")))
        dest = d.get("destinatario") if isinstance(d.get("destinatario"), dict) else {}
        if forn or dest:
            self.lay.addWidget(section_label(tr("Who")))
            if forn:
                self._line(tr("Issuer"), forn + (f"\n{cnpj}" if cnpj else ""), bold=True)
            if dest.get("nome"):
                self._line(tr("Buyer"), dest["nome"] + (f"\n{docintel.fmt_cnpj(dest.get('cnpj_cpf', ''))}"
                                                        if dest.get("cnpj_cpf") else ""))
            if d.get("natureza_operacao"):
                self._line(tr("Nature"), d["natureza_operacao"])

        # money
        self.lay.addWidget(section_label(tr("Amounts and taxes")))
        self._line(tr("Total"), "R$ " + x.row[core.VAL] if x.row[core.VAL] else "—", ORO_HI, True)
        names = {"produtos": "Products", "servicos": "Services", "frete": "Freight", "seguro": "Insurance",
                 "desconto": "Discount", "outras": "Other costs", "ipi": "IPI", "icms_st": "ICMS ST",
                 "total_nota": "Invoice total"}
        for k, lab in names.items():
            v = (d.get("totais") or {}).get(k) if isinstance(d.get("totais"), dict) else None
            if v:
                self._line(tr(lab), _brl(v))
        taxes = d.get("impostos") if isinstance(d.get("impostos"), dict) else {}
        tax_names = {"icms": "ICMS", "ipi": "IPI", "pis": "PIS", "cofins": "COFINS", "iss": "ISS",
                     "ibs": "IBS", "cbs": "CBS", "is": "Imposto Seletivo", "irrf": "IRRF", "inss": "INSS",
                     "csll": "CSLL", "tributos_aproximados": "Approximate taxes (Lei 12.741)"}
        shown = 0
        for k, lab in tax_names.items():
            v = taxes.get(k)
            if v:
                self._line(tr(lab), _brl(v), SOFT)
                shown += 1
        if d.get("retencoes"):
            self._line(tr("Withheld"), _brl(d["retencoes"]), AMBER)
        if not shown and x.source == "ai":
            self.lay.addWidget(self._muted(tr("No tax amounts printed on the document.")))
        elif not shown:
            self.lay.addWidget(self._muted(tr("Turn on the AI reader to read taxes, installments and items.")))

        inst = [p for p in (d.get("parcelas") or []) if isinstance(p, dict)]
        if inst:
            self.lay.addWidget(section_label(trn("{n} installment", "{n} installments", len(inst))))
            for p in inst:
                self._line(f"{p.get('numero') or '·'}  ·  {p.get('vencimento') or '—'}", _brl(p.get("valor")))

        pay = d.get("pagamento") if isinstance(d.get("pagamento"), dict) else {}
        if any(pay.get(k) for k in ("forma", "linha_digitavel", "pix_copia_cola", "banco")) or d.get("chave_acesso"):
            self.lay.addWidget(section_label(tr("How to pay")))
            if pay.get("forma"):
                self._line(tr("Method"), tr(pay["forma"].capitalize()) + (f" · {pay['banco']}" if pay.get("banco") else ""))
            if pay.get("linha_digitavel"):
                self._copy_row(tr("Typed line"), pay["linha_digitavel"])
            if pay.get("pix_copia_cola"):
                self._copy_row("PIX", pay["pix_copia_cola"])
            if d.get("chave_acesso"):
                k = re.sub(r"\D", "", d["chave_acesso"])
                self._copy_row(tr("Access key"), " ".join(k[i:i + 4] for i in range(0, len(k), 4)))

        items = [i for i in (d.get("itens") or []) if isinstance(i, dict) and i.get("descricao")]
        if items:
            self.lay.addWidget(section_label(tr("Items")))
            for it in items[:8]:
                q = it.get("quantidade")
                qty = f"{q:g} × " if isinstance(q, (int, float)) and q else ""
                self._line(qty + str(it["descricao"])[:60], _brl(it.get("valor_total")), SOFT)
        self.lay.addStretch()
        self.show_panel()

    def _muted(self, text):
        l = QLabel(text)
        l.setFont(font(13))
        l.setWordWrap(True)
        l.setStyleSheet(f"color: {MUTED.name()};")
        return l


# =====================
# TITLE (greeting + space name; click to switch space)
# =====================
class TitleSwitch(HoverMixin, QAbstractButton):
    """Handwritten greeting over the space name in Bodoni. The whole thing is a button that takes
    you back to choose a space; a small ⇄ appears on hover so it doesn't need its own button."""

    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._init_hover()
        self.greet, self.title = "", ""
        self._gf = hand_font(23)
        self._tf = serif_font(T_LARGE)
        self.setToolTip(tr("Switch space"))

    def set_text(self, greet, title):
        self.greet, self.title = greet, title
        self.updateGeometry()
        self.update()

    def set_large(self, large):
        self._tf = serif_font(T_LARGE if large else T_LARGE - 6)
        self.updateGeometry()

    def sizeHint(self):
        w = max(QFontMetrics(self._gf).horizontalAdvance(self.greet),
                QFontMetrics(self._tf).horizontalAdvance(self.title) + 44)
        return QSize(w + 8, QFontMetrics(self._gf).height() + QFontMetrics(self._tf).height() - 22)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        gfm, tfm = QFontMetrics(self._gf), QFontMetrics(self._tf)
        p.setFont(self._gf)
        p.setPen(ORO)
        p.drawText(QRectF(2, 0, self.width(), gfm.height()), Qt.AlignLeft | Qt.AlignVCenter, self.greet)
        y = gfm.height() - 22
        p.setFont(self._tf)
        p.setPen(mix(CREAM, CREAM_HI, self._hover))
        tw = tfm.horizontalAdvance(self.title)
        p.drawText(QRectF(2, y, tw + 4, tfm.height()), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        if self._hover > 0.01:                             # brass underline drawn in + the ⇄ hint
            uy = y + tfm.height() - 4
            p.setPen(QPen(rgba(ORO, 200 * self._hover), 2, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(3, uy), QPointF(3 + tw * self._hover, uy))
            p.setOpacity(self._hover)
            p.setFont(font(20, QFont.DemiBold))
            p.setPen(ORO)
            p.drawText(QRectF(tw + 14 + 6 * (1 - self._hover), y, 34, tfm.height()), Qt.AlignVCenter, "⇄")
        if self._kb_focus:
            focus_ring(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), 12)


# =====================
# MAIN WINDOW
# =====================
FILE_COL = 0                      # extra first column (source PDF), not exported
COL_PX = [px(v) for v in (215, 120, 112, 120, 125, 280, 130, 120, 135, 120, 108, 112, 135, 220)]
GLOW_BAND = 320                   # height of the animated ambient glow at the top of the window

# the model's suggested category (Portuguese) -> the book's categories, by space
AI_CATEGORY = {
    "company": {"Fornecedores": "Suppliers", "Frete": "Freight", "Serviços": "Services",
                "Impostos": "Taxes", "Aluguel": "Rent", "Energia": "Utilities", "Água": "Utilities",
                "Telefone/Internet": "Utilities"},
    "personal": {"Aluguel": "Housing", "Energia": "Utilities", "Água": "Utilities",
                 "Telefone/Internet": "Utilities", "Mercado": "Groceries", "Saúde": "Health",
                 "Educação": "Education", "Assinaturas": "Subscriptions", "Transporte": "Transport",
                 "Cartão de crédito": "Credit card"},
}


class App(QWidget):
    parsed = Signal(str, object)             # path, core.Extraction
    stage = Signal(str, str)                 # path, "ai" | "ocr" | "verify"
    fallback = Signal(str, str)              # path, why the AI was skipped
    failed = Signal(str, str)                # path, error
    batch_done = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1320, screen.width() - 40), min(880, screen.height() - 40))
        self.setMinimumSize(1000, 700)
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAcceptDrops(True)
        self.setStyleSheet(STYLE)

        self.drag_pos = None
        self._shown_once = False
        self._pending = 0
        self._paths = set()
        self._extra = {}                      # path -> core.Extraction
        self._t0 = time.monotonic()
        self.ai = ai_vision.AiSettings.load()
        MOTION["reduced"] = self.ai.reduce_motion
        self._acrylic = False
        self._backdrop_blur = None

        from . import finance_ui                   # imports widgets from this module
        self._fui = finance_ui
        self.mode = None
        self.ledger = None
        self._act = None
        self._work_lang = None
        self._mode_file = os.path.join(paths.data_dir(), "last_mode.txt")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 22, 40, 26)
        layout.setSpacing(16)
        layout.addWidget(self.top_bar())

        # page 0: welcome (language, then Company / Personal) · page 1: the workspace, built on demand
        self.pages = QStackedWidget()
        self._new_welcome(first_run=i18n.saved() is None)
        layout.addWidget(self.pages, 1)

        self.toast = Toast(self)
        self.stamp = RubberStamp(self)
        self.settings_panel = SettingsPanel(self)
        self.settings_panel.saved.connect(self._settings_saved)

        # the sea: under every other child, full window. Lively on welcome, calm in a space.
        self.waves = finance_ui.WaveField(self)
        self.waves.lower()

        for i in range(4):
            sc = QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self)
            sc.activated.connect(lambda i=i: self.pages.currentIndex() == 1 and self.tabs.set_index(i))
        sc = QShortcut(QKeySequence.New, self)
        sc.activated.connect(self._shortcut_new)
        sc = QShortcut(QKeySequence("Ctrl+,"), self)
        sc.activated.connect(self.open_settings)
        self.grip = QSizeGrip(self)
        self.grip.setFixedSize(18, 18)
        self.grip.setStyleSheet("background: transparent;")
        self.parsed.connect(self.on_parsed)
        self.failed.connect(self.on_failed)
        self.stage.connect(self.on_stage)
        self.fallback.connect(lambda p, why: self.toast.show_message(
            tr("{file}: {why} · used the local reader", file=os.path.basename(p), why=why), error=True, ms_=5500))
        self.batch_done.connect(self.on_batch_done)

        glow = QTimer(self)
        glow.timeout.connect(self._tick_backdrop)
        glow.start(50)

    # ---------- welcome ----------
    def _new_welcome(self, first_run=False, stage=None):
        old = getattr(self, "welcome", None)
        self.welcome = self._fui.WelcomePage(self._read_last_mode(), first_run=first_run, stage=stage)
        self.welcome.chosen.connect(self.open_mode)
        self.welcome.language.connect(self.set_language)
        self.pages.insertWidget(0, self.welcome)
        if old is not None:
            if self.pages.currentWidget() is old:
                self.pages.setCurrentIndex(0)
            self.pages.removeWidget(old)
            old.deleteLater()

    def _has_work(self):
        return hasattr(self, "work")

    def set_language(self, code):
        """Chosen on the welcome screen or in Settings: everything is redrawn in that language
        (the scan list keeps its rows)."""
        if self._pending and code != i18n.lang():
            self.toast.show_message(tr("Wait for the files being read, then change the language"), error=True)
            return
        changed = code != i18n.lang() or i18n.saved() is None
        i18n.set_lang(code)
        if not changed:
            self.welcome.show_stage("mode")
            return
        self._retranslate_chrome()
        self._new_welcome(stage="mode")
        self.pages.setCurrentIndex(0)
        self.welcome.play()
        if hasattr(self, "work"):
            self._teardown_work()

    # ---------- top bar ----------
    def top_bar(self):
        bar = QFrame()
        bar.setFixedHeight(48)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.logo = LogoMark(36)
        self.logo.clicked.connect(self.back_to_welcome)
        lay.addWidget(self.logo, 0, Qt.AlignVCenter)
        lay.addStretch()

        self.btn_settings = GlassButton("⚙", height=42, px=17, circle=True)
        self.btn_settings.setFocusPolicy(Qt.NoFocus)
        self.btn_settings.clicked.connect(self.open_settings)
        btn_min = GlassButton("—", height=42, px=15, circle=True)
        btn_close = GlassButton("✕", height=42, px=15, circle=True)
        for b in (btn_min, btn_close):
            b.setFocusPolicy(Qt.NoFocus)             # window chrome, not part of the tab order
        btn_min.clicked.connect(self.showMinimized)
        btn_close.clicked.connect(self.fade_close)
        self._chrome = (btn_min, btn_close)
        lay.addWidget(self.btn_settings)
        lay.addWidget(btn_min)
        lay.addWidget(btn_close)
        self._retranslate_chrome()
        return bar

    def _retranslate_chrome(self):
        self.logo.setToolTip(tr("Scontrino {v} · home", v=__version__))
        self.btn_settings.setToolTip(tr("Settings (Ctrl+,)"))
        self._chrome[0].setToolTip(tr("Minimize"))
        self._chrome[1].setToolTip(tr("Close"))

    def open_settings(self):
        self.settings_panel.open_panel(self.ai)

    # ---------- workspace (built on first use, rebuilt when the language changes) ----------
    def _build_work(self):
        fui = self._fui
        work = self.work = QWidget()
        wl = QVBoxLayout(work)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(16)
        head = QHBoxLayout()
        head.setSpacing(14)
        self.title_sw = TitleSwitch()
        self.title_sw.clicked.connect(self.back_to_welcome)
        head.addWidget(self.title_sw, 0, Qt.AlignBottom)
        head.addStretch()
        self.btn_new = GlassButton(tr("＋  New"), kind="primary", height=58, hpad=30)
        self.btn_new.clicked.connect(self._primary)
        head.addWidget(self.btn_new, 0, Qt.AlignBottom)
        self.tabs = fui.Segmented([tr(t) for t in fui.TAB_LABELS])
        for i, b in enumerate(self.tabs.buttons):
            b.setToolTip(f"Ctrl+{i + 1}")
        self.tabs.changed.connect(self.show_tab)
        head.addWidget(self.tabs, 0, Qt.AlignBottom)
        wl.addLayout(head)

        scan = self.scan_page = QWidget()
        sl = QVBoxLayout(scan)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(16)
        self.drop = DropZone()
        self.drop.clicked.connect(self.browse)
        sl.addWidget(self.drop)
        sl.addLayout(self.controls())
        self.list_card = self.build_list()
        sl.addWidget(self.list_card, 1)
        sl.addLayout(self.footer())

        self.tab_stack = QStackedWidget()
        self.tab_stack.addWidget(scan)
        wl.addWidget(self.tab_stack, 1)
        self.pages.addWidget(work)

        self.entry = fui.EntrySheet(self, self.toast.show_message)
        self.entry.saved.connect(self._entry_saved)
        self.details = DetailsPanel(self, self.toast.show_message)
        self._work_lang = i18n.lang()
        self._refresh_chip()
        self._sync_actions()
        self.stamp.raise_()
        self.toast.raise_()

    def _teardown_work(self):
        """Throw the workspace away (language change); keep the scanned rows for the new one."""
        keep = [(self.table.item(r, FILE_COL).data(Qt.UserRole), self.collect_rows()[r])
                for r in range(self.table.rowCount()) if self.table.item(r, FILE_COL)]
        self._kept_rows = keep
        for w in (self.entry, self.details):
            w.hide()
            w.deleteLater()
        self.pages.removeWidget(self.work)
        self.work.deleteLater()
        del self.work
        if self.ledger:
            self.ledger.close()
            self.ledger = None
        self.mode = None
        self._work_lang = None

    def _restore_rows(self):
        for path, row in getattr(self, "_kept_rows", []):
            x = self._extra.get(path) or core.Extraction(row, [], "text")
            x.row = row
            self._insert_row(path, x, flash=False)
        self._kept_rows = []
        self.refresh_summary()

    # ---------- modes (company / personal) ----------
    def _read_last_mode(self):
        try:
            with open(self._mode_file, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return None

    def open_mode(self, mode):
        from . import finance
        if self._work_lang != i18n.lang() and hasattr(self, "work"):
            self._teardown_work()
        if not hasattr(self, "work"):
            self._build_work()
            self._restore_rows()
        if self.ledger:
            self.ledger.close()
        self.mode = mode
        self.ledger = finance.Ledger.for_mode(mode, paths.data_dir())
        try:
            with open(self._mode_file, "w", encoding="utf-8") as f:
                f.write(mode)
        except OSError:
            pass

        # rebuild the finance tabs for this book (the scan tab stays as it is, last)
        fui, note = self._fui, self.toast.show_message
        for i in reversed(range(self.tab_stack.count())):
            w = self.tab_stack.widget(i)
            if w is not self.scan_page:
                self.tab_stack.removeWidget(w)
                w.deleteLater()
        self.overview_page = fui.OverviewPage(self.ledger, mode, note)
        self.bills_page = fui.BillsPage(self.ledger, mode, note, self.stamp)
        self.income_page = fui.IncomePage(self.ledger, mode, note)
        self.overview_page.go_bills.connect(lambda: self.tabs.set_index(fui.T_BILLS))
        self.overview_page.go_income.connect(lambda: self.tabs.set_index(fui.T_INCOME))
        self.overview_page.btn_xlsx.clicked.connect(self.export_report)
        self.bills_page.go_scan.connect(lambda: self.tabs.set_index(fui.T_SCAN))
        for k, pg in enumerate((self.overview_page, self.bills_page, self.income_page)):
            pg.changed.connect(self._update_badges)
            if hasattr(pg, "new_entry"):
                pg.new_entry.connect(self.new_entry)
            self.tab_stack.insertWidget(k, pg)

        manual = finance.MANUAL_ENTRY[mode]
        hour = datetime.now().hour
        greeting = tr("Good morning") if hour < 12 else tr("Good afternoon") if hour < 18 else tr("Good evening")
        self.title_sw.set_text(greeting, tr(f"{finance.MODES[mode]} finance"))
        self.in_tipo.clear()
        self.in_tipo.addItems(TIPOS if mode == "company" else ["Conta", "Boleto", "Fatura", "NF"])
        self.bill_cat.clear()
        self.bill_cat.addItem(tr("Auto category"), "")
        self.bill_cat.insertSeparator(1)
        for c in finance.BILL_CATEGORIES[mode]:
            self.bill_cat.addItem(tr(c), c)
        # the AP spreadsheet and its two fields are a company thing: personal users never see them
        self.btn_export.setVisible(mode == "company")
        self.box_user.setVisible(mode == "company")
        self.box_tipo.setVisible(mode == "company")
        self.waves.set_calm(True)
        self.pages.setCurrentWidget(self.work)
        self._update_badges()
        has_data = bool(self.ledger.bills() or self.ledger.incomes())
        self.tabs.set_index(fui.T_OVERVIEW if has_data or manual else fui.T_SCAN, animate=False)
        self.setFocus(Qt.OtherFocusReason)       # no stray keyboard ring after the page swap
        stagger_in([self.title_sw, self.btn_new, self.tabs], 0, 60, 380, 10)
        self._enter_page(self.tab_stack.currentWidget(), 160)

    def new_entry(self, kind):
        if self.ledger:
            self.entry.open_for(self.ledger, self.mode, kind)

    def _update_primary(self):
        """One primary action, always in the same spot; its label follows the tab."""
        act = self._fui.primary_action(self.mode, self.tabs.index()) if self.mode else None
        self.btn_new.setVisible(act is not None)
        if act:
            self.btn_new.setText(act[0])
            self.btn_new.setToolTip(act[2])
            self._act = act[1]

    def _primary(self):
        if self._act == "scan":
            self.tabs.set_index(self._fui.T_SCAN)
        else:
            self.new_entry(self._act)

    def _shortcut_new(self):
        if self.pages.currentIndex() == 0 or not self.mode:
            return
        fui = self._fui
        if fui.finance.MANUAL_ENTRY[self.mode]:
            self.new_entry(fui.INCOME if self.tabs.index() == fui.T_INCOME else fui.BILL)
        else:
            self.new_entry(fui.INCOME)

    def _entry_saved(self, kind):
        fui = self._fui
        for pg in (self.overview_page, self.bills_page, self.income_page):
            pg.refresh()
        self._update_badges()
        target = fui.T_BILLS if kind == fui.BILL else fui.T_INCOME
        if self.tabs.index() != fui.T_OVERVIEW:          # Overview already shows the effect
            self.tabs.set_index(target)

    def back_to_welcome(self):
        if self.pages.currentIndex() == 0:
            self.welcome.show_stage("mode")
            return
        self.welcome.last_mode = self.mode
        self.pages.setCurrentIndex(0)
        self.waves.set_calm(False)
        self.welcome.play()

    def _enter_page(self, page, delay=0):
        """Each tab comes in the same way: its cards rise one after another."""
        if page is None:
            return
        parts = getattr(page, "entrance", lambda: [page])()
        stagger_in(parts, delay, 70, 420, 18)

    def show_tab(self, i):
        self.tab_stack.setCurrentIndex(i)
        self._update_primary()
        page = self.tab_stack.currentWidget()
        if page is not self.scan_page and hasattr(page, "refresh"):
            page.refresh()
        if self.pages.currentIndex() == 1:
            self._enter_page(page)

    def _update_badges(self):
        if not self.ledger:
            return
        s = self.ledger.summary()
        n = s.overdue_count + s.due_soon_count
        self.tabs.set_badge(self._fui.T_BILLS, f"· {n}" if n else "")

    def export_report(self):
        default = os.path.join(os.path.dirname(paths.default_export_path()),
                               f"Scontrino_{self.mode}_{datetime.now():%Y-%m}.xlsx")
        path, _ = QFileDialog.getSaveFileName(self, tr("Export finance report"), default, "Excel (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            self.ledger.export_xlsx(path, title=tr(f"{self.mode.title()} finance"))
        except PermissionError:
            return self.toast.show_message(tr("Can't write the file. Is it open in Excel?"), error=True)
        self.toast.show_message(tr("Report saved in {file}", file=os.path.basename(path)))

    # ---------- controls ----------
    def controls(self):
        row = QHBoxLayout()
        row.setSpacing(18)

        def field(caption, widget, tip=None):
            box = QWidget()
            col = QVBoxLayout(box)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(7)
            l = QLabel(caption)
            l.setFont(font(T_CAPTION, QFont.DemiBold))
            l.setStyleSheet(f"color: {MUTED.name()}; padding-left: 6px;")
            col.addWidget(l)
            col.addWidget(widget)
            if tip:
                widget.setToolTip(tip)
            return box

        self.in_user = QLineEdit()
        self.in_user.setPlaceholderText(core.DEFAULT_LANCADO_POR)
        self.in_user.setFixedSize(250, FIELD_H)
        self.in_user.setText(core.DEFAULT_LANCADO_POR)

        self.in_tipo = QComboBox()
        self.in_tipo.setEditable(True)
        self.in_tipo.addItems(TIPOS)
        self.in_tipo.setFixedSize(190, FIELD_H)

        self.btn_details = GlassButton(tr("Details"))
        self.btn_details.setToolTip(tr("Everything read from the selected document: checks, taxes, "
                                       "installments, how to pay (double-click a row works too)"))
        self.btn_details.clicked.connect(self.show_details)
        self.btn_rm = GlassButton(tr("Remove"))
        self.btn_clear = GlassButton(tr("Clear all"))
        self.btn_rm.clicked.connect(self.remove_selected)
        self.btn_clear.clicked.connect(self.clear_all)

        self.chip = ReaderChip()
        self.chip.setToolTip(tr("How PDFs are read: an AI vision model or the local reader. Click to change."))
        self.chip.clicked.connect(self.open_settings)

        self.box_user = field(tr("ENTERED BY"), self.in_user, tr("Who registers these invoices (goes in the XLSX)"))
        self.box_tipo = field(tr("DEFAULT TYPE"), self.in_tipo,
                              tr("Used when the PDF doesn't say if it is an NF, CT-e or fatura"))
        row.addWidget(field(tr("READER"), self.chip))
        row.addWidget(self.box_user)
        row.addWidget(self.box_tipo)
        row.addStretch()
        actions = QHBoxLayout()
        actions.setSpacing(10)
        actions.addWidget(self.btn_details)
        actions.addWidget(self.btn_rm)
        actions.addWidget(self.btn_clear)
        bottom = QVBoxLayout()
        bottom.addSpacing(T_CAPTION + 7 + 4)       # align the buttons with the fields, not the captions
        bottom.addLayout(actions)
        row.addLayout(bottom)
        return row

    # ---------- list ----------
    def build_list(self):
        card = GlassCard()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.addWidget(self.build_table())
        return card

    def build_table(self):
        t = QTableWidget(0, len(core.HEADERS) + 1)
        labels = [tr("SOURCE PDF")] + [" ".join(h.split()) for h in core.HEADERS]
        t.setHorizontalHeaderLabels(labels)
        t.setAlternatingRowColors(False)
        t.setShowGrid(False)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.ExtendedSelection)
        t.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
                          | QAbstractItemView.AnyKeyPressed)
        t.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        t.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(60)
        t.horizontalHeader().setHighlightSections(False)
        t.horizontalHeader().setFixedHeight(50)
        t.setFont(font(15))
        t.setFrameShape(QFrame.NoFrame)
        t.setFocusPolicy(Qt.StrongFocus)
        t.setWordWrap(False)
        t.setTextElideMode(Qt.ElideRight)
        t.setItemDelegate(RowDelegate(t))

        head_fm = QFontMetrics(font(T_CAPTION, QFont.DemiBold))
        for i, label in enumerate(labels):
            t.setColumnWidth(i, max(COL_PX[i], head_fm.horizontalAdvance(label) + 40))
            c = i - 1                                   # same alignment as the data below it
            if i == FILE_COL:
                al = Qt.AlignLeft
            elif c == core.VAL:
                al = Qt.AlignRight
            elif c in core.DATE_COLS or c in (core.NF, core.PED, core.CTE, core.TIPO):
                al = Qt.AlignCenter
            else:
                al = Qt.AlignLeft
            t.horizontalHeaderItem(i).setTextAlignment(al | Qt.AlignVCenter)
        t.itemChanged.connect(self.on_item_changed)
        t.itemSelectionChanged.connect(self._sync_actions)
        t.itemDoubleClicked.connect(lambda it: it.column() == FILE_COL and self.show_details())

        sc = QShortcut(QKeySequence.Delete, t)
        sc.setContext(Qt.WidgetShortcut)
        sc.activated.connect(self.remove_selected)

        self.empty = EmptyState(t.viewport())
        t.viewport().installEventFilter(self)
        self.table = t
        self._flash = QTimer(self)                     # repaints the brass flash of new rows
        self._flash.timeout.connect(lambda: (t.viewport().update(),
                                             self._flash.stop() if time.monotonic() - getattr(self, "_born", 0) > 1.3
                                             else None))
        return t

    def eventFilter(self, obj, ev):
        if hasattr(self, "table") and obj is self.table.viewport() and ev.type() == QEvent.Resize:
            self.empty.setGeometry(self.table.viewport().rect())
        return super().eventFilter(obj, ev)

    # ---------- footer ----------
    def footer(self):
        row = QHBoxLayout()
        row.setSpacing(20)
        left = QVBoxLayout()
        left.setSpacing(2)
        self.summary = QLabel("")
        self.summary.setFont(font(T_TITLE, QFont.DemiBold))
        self.hint = QLabel("")
        self.hint.setFont(font(T_CAPTION))
        self.hint.setStyleSheet(f"color: {MUTED.name()};")
        left.addWidget(self.summary)
        left.addWidget(self.hint)

        self.btn_export = GlassButton(tr("Export XLSX"), height=58, px=18, weight=QFont.Bold, hpad=40)
        self.btn_export.setToolTip(tr("Accounts-payable spreadsheet (appends to an existing file)"))
        self.btn_export.clicked.connect(self.export)

        self.bill_cat = QComboBox()
        self.bill_cat.setFixedSize(px(235), 58)
        self.bill_cat.setToolTip(tr("Category for the bills you add from this list.\n"
                                    "Auto category files each bill by its supplier: what you chose "
                                    "before for that supplier, the document type, or rules "
                                    "(Enel → Utilities, CT-e → Freight…)"))
        self.btn_to_bills = GlassButton(tr("Add to bills"), kind="primary", height=58, px=18,
                                        weight=QFont.Bold, hpad=40)
        self.btn_to_bills.setToolTip(tr("Save these documents as bills to pay, with their due dates "
                                        "(installments become one bill each)"))
        self.btn_to_bills.clicked.connect(self.add_to_bills)
        row.addLayout(left)
        row.addStretch()
        row.addWidget(self.bill_cat)
        row.addWidget(self.btn_export)
        row.addWidget(self.btn_to_bills)
        self.refresh_summary()
        return row

    # ---------- cell flagging ----------
    def _flag(self, item):
        col = item.column() - 1
        bad = col in core.REQUIRED and not item.text().strip()
        item.setData(FLAG_ROLE, bad)

    def on_item_changed(self, item):
        if item.column() == FILE_COL:
            return
        self.table.blockSignals(True)
        self._flag(item)
        item.setData(CONF_ROLE, None)                 # the user typed it: it is what they say
        self.table.blockSignals(False)
        self.refresh_summary()

    def _sync_actions(self):
        """Only offer what makes sense right now."""
        if not self._has_work() or not hasattr(self, "btn_rm"):
            return
        n = self.table.rowCount() if hasattr(self, "table") else 0
        rows = {i.row() for i in self.table.selectedIndexes()} if n else set()
        self.btn_rm.setVisible(bool(rows))
        self.btn_details.setVisible(len(rows) == 1)
        self.btn_clear.setVisible(n > 0)
        self.btn_export.setEnabled(n > 0)
        if hasattr(self, "btn_to_bills"):
            self.btn_to_bills.setEnabled(n > 0)
        if hasattr(self, "empty"):
            self.empty.setVisible(n == 0)

    def refresh_summary(self):
        if not self._has_work() and hasattr(self, "_kept_rows"):
            return
        n = self.table.rowCount() if hasattr(self, "table") else 0
        total, doubt = 0.0, 0
        for r in range(n):
            it = self.table.item(r, core.VAL + 1)
            try:
                total += core.parse_money(it.text()) or 0.0 if it else 0.0
            except ValueError:
                pass
            for c in range(1, self.table.columnCount()):
                cell = self.table.item(r, c)
                if cell and (cell.data(FLAG_ROLE) or (cell.data(CONF_ROLE) is not None
                                                      and cell.data(CONF_ROLE) < LOW_CONF)):
                    doubt += 1
                    break
        if n:
            self.summary.setText(trn("{n} document", "{n} documents", n) + f"  ·  R$ {core.fmt_money(total)}")
            self.summary.setStyleSheet(f"color: {CREAM.name()};")
            self.hint.setText((trn("{n} needs a look (red: missing, amber: unsure)",
                                   "{n} need a look (red: missing, amber: unsure)", doubt) + " · " if doubt else "")
                              + tr("double-click a cell to edit, the file name for details"))
        else:
            self.summary.setText(tr("Nothing scanned yet"))
            self.summary.setStyleSheet(f"color: {MUTED.name()};")
            self.hint.setText(tr("Add a PDF to get started"))
        self._sync_actions()

    # ---------- adding files ----------
    def browse(self):
        paths_, _ = QFileDialog.getOpenFileNames(self, tr("Select invoice PDFs"), "", "PDF (*.pdf)")
        if paths_:
            self.add_files(paths_)

    def add_files(self, files):
        new = [p for p in files if p.lower().endswith(".pdf") and p not in self._paths]
        if not new:
            self.toast.show_message(tr("Those PDFs are already in the list"), error=True)
            return
        self._paths.update(new)
        self._pending += len(new)
        ai = dataclasses.replace(self.ai) if self.ai.enabled else None
        self.drop.busy_title = tr("The AI is reading…") if ai else tr("Reading PDFs…")
        self.drop.set_busy(True, self._pending, new[0])
        user, tipo = self.in_user.text().strip(), self.in_tipo.currentText().strip()
        use_ocr = self.ai.local_ocr and ocr.enabled()
        threading.Thread(target=self._worker, args=(new, user, tipo, use_ocr, ai), daemon=True).start()

    def _worker(self, files, user, tipo, use_ocr, ai=None):
        for p in files:
            try:
                self.stage.emit(p, "start")
                x = core.extract_document(
                    p, user, tipo, dump_dir=paths.logs_dir(), use_ocr=use_ocr,
                    on_ocr=lambda p=p: self.stage.emit(p, "ocr"),
                    ai_settings=ai, on_ai=lambda p=p: self.stage.emit(p, "ai"),
                    on_verify=lambda p=p: self.stage.emit(p, "verify"))
                if x.note:
                    self.fallback.emit(p, x.note)
                self.parsed.emit(p, x)
            except Exception as err:
                self.failed.emit(p, str(err))
        self.batch_done.emit()

    def on_stage(self, path, what):
        """The drop zone says what is happening to which file; no toasts for this."""
        if not self._has_work():
            return
        self.drop.busy_title = {"start": self.drop.busy_title, "ai": tr("The AI is reading…"),
                                "ocr": tr("Running OCR on a scan…"),
                                "verify": tr("Taking a second look…")}.get(what, self.drop.busy_title)
        self.drop.set_busy(True, self._pending, path)

    # ---------- reader settings ----------
    def _refresh_chip(self):
        if not self._has_work():
            return
        if self.ai.enabled:
            prov = tr(ai_vision.PROVIDERS.get(self.ai.provider, {}).get("label", "")).split(" · ")[0]
            self.chip.set_state(True, f"AI · {self.ai.short_model()}", prov)
        else:
            self.chip.set_state(False, tr("Local reader"),
                                tr("Text + OCR · click to use AI") if self.ai.local_ocr else tr("Text only · OCR off"))

    def _settings_saved(self):
        self.ai = self.settings_panel.settings
        MOTION["reduced"] = self.ai.reduce_motion
        self._refresh_chip()
        self._apply_acrylic()
        if self.settings_panel.lang_choice != i18n.lang():
            mode = self.mode
            self.set_language(self.settings_panel.lang_choice)
            if mode:
                QTimer.singleShot(ms(380), lambda: self.open_mode(mode))
            return
        self.toast.show_message(tr("AI reader on · {model}", model=self.ai.short_model()) if self.ai.enabled
                                else tr("Settings saved · local reader"))

    def _apply_acrylic(self):
        want = self.ai.window_acrylic and winfx.supported()
        if want and not self._acrylic:
            self._acrylic = winfx.enable_acrylic(self.winId())
        elif not want and self._acrylic:
            winfx.disable_acrylic(self.winId())
            self._acrylic = False
        self._tick_backdrop()
        self.update()

    def _one_done(self):
        self._pending = max(0, self._pending - 1)
        if self._pending and self._has_work():
            self.drop.set_busy(True, self._pending)

    def _insert_row(self, path, x, flash=True):
        t = self.table
        t.blockSignals(True)
        r = t.rowCount()
        t.insertRow(r)
        tag = {"ai": "  · AI", "ocr": "  · OCR"}.get(x.source, "") + ("  ✓" if x.verified else "")
        f = QTableWidgetItem(os.path.basename(path) + tag)
        f.setFlags(f.flags() & ~Qt.ItemIsEditable)
        tip = path
        if x.source == "ocr":
            tip += "\n" + tr("Read with OCR: please double-check the values.")
        elif x.source == "ai":
            tip += "\n" + tr("Read by {model}.", model=self.ai.model)
        if x.verified:
            tip += "\n" + tr("Some values are proven by check digits (barcode, access key, PIX).")
        f.setToolTip(tip + "\n" + tr("Double-click for everything read from it."))
        f.setForeground(ORO if x.source == "ai" else rgba(CREAM, 150))
        f.setData(Qt.UserRole, path)
        born = time.monotonic() if flash and ms(1) else None
        f.setData(BORN_ROLE, born)
        t.setItem(r, FILE_COL, f)
        for c, text in enumerate(x.row):
            it = QTableWidgetItem(text)
            if c == core.VAL:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            elif c in core.DATE_COLS or c in (core.NF, core.PED, core.CTE, core.TIPO):
                it.setTextAlignment(Qt.AlignCenter)
            if c in core.REQUIRED and not text:
                it.setToolTip(tr("Not found in the PDF. Please fill in."))
            conf = x.confidence.get(c)
            if conf is not None and text and conf < LOW_CONF:
                it.setData(CONF_ROLE, conf)
                it.setToolTip(tr("The reader wasn't sure of this value ({pct}%). Please check it.",
                                 pct=round(conf * 100)))
            it.setData(BORN_ROLE, born)
            t.setItem(r, c + 1, it)
            self._flag(it)
        t.blockSignals(False)
        if born:
            self._born = born
            self._flash.start(40)
        return r

    def on_parsed(self, path, x):
        self._one_done()
        self._extra[path] = x
        if not self._has_work():                       # language switch in between: keep it for later
            self._kept_rows = getattr(self, "_kept_rows", []) + [(path, x.row)]
            return
        self._insert_row(path, x)
        self.table.scrollToBottom()
        self.refresh_summary()
        name = os.path.basename(path)
        problems = [c for c in x.checks if not c.ok]
        if x.missing:
            self.toast.show_message(tr("{file}: check {fields}", file=name, fields=", ".join(x.missing)), error=True)
        elif problems:
            c = problems[0]
            self.toast.show_message(f"{name}: " + tr(c.text, **c.args), error=True, ms_=4500)
        elif x.source == "ocr":
            self.toast.show_message(tr("{file}: read with OCR, please double-check", file=name), ms_=4500)

    def on_failed(self, path, err):
        self._one_done()
        self._paths.discard(path)
        self.toast.show_message(f"{os.path.basename(path)}: {tr(err)}", error=True, ms_=5000)

    def on_batch_done(self):
        self._pending = 0
        if self._has_work():
            self.drop.set_busy(False)

    def show_details(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        if len(rows) != 1:
            return
        it = self.table.item(rows[0], FILE_COL)
        path = it.data(Qt.UserRole) if it else ""
        x = self._extra.get(path)
        if x is None:
            return
        x.row = self.collect_rows()[rows[0]]
        self.details.open_for(os.path.basename(path), x)

    # ---------- table actions ----------
    def _drop_paths_of_rows(self, rows):
        for r in rows:
            it = self.table.item(r, FILE_COL)
            if it:
                self._paths.discard(it.data(Qt.UserRole))

    def remove_selected(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        self._drop_paths_of_rows(rows)
        for r in rows:
            self.table.removeRow(r)
        self.refresh_summary()

    def clear_all(self):
        self.table.setRowCount(0)
        self._paths.clear()
        self.refresh_summary()

    def collect_rows(self):
        return [[(self.table.item(r, c + 1).text() if self.table.item(r, c + 1) else "")
                 for c in range(len(core.HEADERS))]
                for r in range(self.table.rowCount())]

    # ---------- scanned documents -> bills ----------
    def _installments(self, x):
        out = []
        for p in (x.details.get("parcelas") or []) if x else []:
            if not isinstance(p, dict):
                continue
            from .docintel import _num
            out.append((str(p.get("numero") or "").strip(), core.parse_date(str(p.get("vencimento") or "")),
                        _num(p.get("valor"))))
        return out

    def add_to_bills(self):
        if not self.ledger:
            return
        rows = self.collect_rows()
        added, dup, done = 0, 0, []
        for r, row in enumerate(rows):
            src = self.table.item(r, FILE_COL)
            path = src.data(Qt.UserRole) if src else ""
            x = self._extra.get(path)
            try:
                cat = self.bill_cat.currentData()
                if not cat:                                   # Auto category
                    hint = " ".join((row[core.TIPO], "CT-e" if row[core.CTE].strip() else "",
                                     row[core.ADIC]))
                    cat = self.ledger.suggest_category(row[core.FORN], "bill", hint)[0]
                    if not cat and x:
                        cat = AI_CATEGORY[self.mode].get(str(x.details.get("categoria_sugerida") or ""))
                    cat = cat or ("Suppliers" if self.mode == "company" else "Other")
                new = self.ledger.add_bill_from_row(row, category=cat, source=path,
                                                    installments=self._installments(x))
            except ValueError as err:
                self.table.selectRow(r)
                self.toast.show_message(tr("Row {n} · {err}", n=r + 1, err=err), error=True, ms_=5000)
                break
            done.append(r)
            if new:
                added += 1
            else:
                dup += 1
        self._drop_paths_of_rows(done)
        for r in sorted(done, reverse=True):
            self.table.removeRow(r)
        self.refresh_summary()
        self._update_badges()
        if added or dup:
            msg = trn("{n} bill added", "{n} bills added", added)
            if dup:
                msg += " · " + trn("{n} already in your bills", "{n} already in your bills", dup)
            self.toast.show_message(msg)
            if added:
                c = self.list_card.mapTo(self, self.list_card.rect().center())
                self.stamp.slam("REGISTRATO", trn("{n} bill added", "{n} bills added", added), ORO, c)
            if not self.table.rowCount():
                QTimer.singleShot(ms(900), lambda: self.tabs.set_index(self._fui.T_BILLS))

    # ---------- export ----------
    def export(self):
        rows = self.collect_rows()
        if not rows:
            self.toast.show_message(tr("Nothing to export yet"), error=True)
            return

        for r, row in enumerate(rows):
            try:
                core.convert_row(row)
            except ValueError as err:
                self.table.selectRow(r)
                self.table.scrollToItem(self.table.item(r, 1))
                self.toast.show_message(tr("Row {n} · {err}", n=r + 1, err=err), error=True, ms_=5000)
                return

        path, _ = QFileDialog.getSaveFileName(
            self, tr("Export XLSX (an existing file will be appended to)"), paths.default_export_path(),
            "Excel (*.xlsx)", options=QFileDialog.Option.DontConfirmOverwrite)
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            n, appended = core.export_xlsx(rows, path)
        except PermissionError:
            self.toast.show_message(tr("Can't write the file. Is it open in Excel?"), error=True, ms_=5000)
            return
        except Exception as err:
            self.toast.show_message(tr("Export failed: {err}", err=err), error=True, ms_=5000)
            return

        self.toast.show_message((trn("{n} row appended to {file}", "{n} rows appended to {file}", n, file=os.path.basename(path))
                                 if appended else trn("{n} row saved in {file}", "{n} rows saved in {file}", n,
                                                      file=os.path.basename(path))))
        self.clear_all()

    # ---------- window ----------
    def fade_close(self):
        self._close_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._close_anim.setDuration(ms(200) or 1)
        self._close_anim.setEndValue(0.0)
        self._close_anim.finished.connect(QApplication.quit)
        self._close_anim.start()

    def showEvent(self, e):
        super().showEvent(e)
        if self._shown_once:
            return
        self._shown_once = True
        self.welcome.play()
        self.logo.stamp_in(250)
        self._apply_acrylic()
        if ms(1):
            self.setWindowOpacity(0.0)
            self._open_anim = QPropertyAnimation(self, b"windowOpacity", self)
            self._open_anim.setDuration(420)
            self._open_anim.setEndValue(1.0)
            self._open_anim.start()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "title_sw"):            # large title steps down on narrow windows
            self.title_sw.set_large(self.width() >= 1200)
        self.grip.move(self.width() - self.grip.width() - 8, self.height() - self.grip.height() - 8)
        if hasattr(self, "waves"):
            self.waves.setGeometry(self.rect())
        for sp in self.findChildren(SidePanel):
            if sp.isVisible():
                sp.setGeometry(self.rect())
        if hasattr(self, "stamp") and self.stamp.isVisible():
            self.stamp.setGeometry(self.rect())
        self._tick_backdrop()

    # ---------- backdrop: ambient glow + bokeh, also the source the acrylic panels blur ----------
    BACKDROP_SCALE = 8          # the glow is soft anyway: render it at 1/8 size, upscale smoothly
    BOKEH = [(0.18, 0.30, 46, 0.11, 0.7), (0.72, 0.18, 34, 0.07, 1.3), (0.86, 0.55, 58, 0.05, 2.1),
             (0.40, 0.70, 28, 0.09, 2.9), (0.08, 0.62, 40, 0.06, 3.7), (0.58, 0.40, 22, 0.13, 4.4),
             (0.30, 0.12, 30, 0.08, 5.2)]

    def _render_backdrop(self, w, h):
        """Glow layer at low resolution. Transparent base when the Windows acrylic is on,
        so the blurred desktop shows through."""
        k = self.BACKDROP_SCALE
        img = QImage(max(1, w // k), max(1, h // k), QImage.Format_ARGB32_Premultiplied)
        img.fill(rgba(INK, 200) if self._acrylic else INK)
        p = QPainter(img)
        p.scale(1 / k, 1 / k)
        t = (time.monotonic() - self._t0) if ms(1) else 0.0

        def glow(cx, cy, radius, color, alpha):
            g = QRadialGradient(cx, cy, radius)
            g.setColorAt(0, rgba(color, alpha))
            g.setColorAt(1, rgba(color, 0))
            p.fillRect(0, 0, w, h, g)

        glow(w * (0.26 + 0.08 * math.sin(t * 0.35)), 110 + 30 * math.cos(t * 0.3), w * 0.46, FOREST, 210)
        glow(w * (0.82 + 0.05 * math.cos(t * 0.25)), 80 + 20 * math.sin(t * 0.22), w * 0.24, ORO, 22)
        glow(w * 0.95, h * 0.98, w * 0.34, FOREST_DEEP, 190)
        glow(w * 0.05, h * 0.9, w * 0.22, OLIVE, 90)
        welcome = getattr(self, "pages", None) is not None and self.pages.currentIndex() == 0
        if welcome:                                  # slow golden bokeh drifting up on the welcome screen
            for bx, by, r, speed, ph in self.BOKEH:
                y = ((by - t * speed * 0.05) % 1.2) - 0.1
                x = bx + 0.02 * math.sin(t * 0.4 + ph)
                a = 26 * (0.6 + 0.4 * math.sin(t * 0.7 + ph))
                glow(w * x, h * y, r * 2.2, ORO, a)
        if hasattr(self, "waves"):
            self._fui.paint_sea(p, w, h, self._fui.sea_time(), self.waves.calm, strength=0.8, crests=False)
        p.end()
        return img

    def _tick_backdrop(self):
        w, h = self.width(), self.height()
        if w < 10 or h < 10 or self.isMinimized():
            return
        self._backdrop = self._render_backdrop(w, h)
        self._backdrop_blur = self._backdrop.scaled(max(1, self._backdrop.width() // 4),
                                                    max(1, self._backdrop.height() // 4),
                                                    Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        if getattr(self, "pages", None) is not None and self.pages.currentIndex() == 0:
            self.update()                            # the welcome screen is light: repaint it all
        else:
            self.update(0, 0, w, GLOW_BAND)

    def _floating_cards(self):
        cards = []
        panels = self.findChildren(SidePanel)
        for c in self.findChildren(GlassCard):
            if c.isVisible() and getattr(c, "floating", False) and c.window() is self \
                    and not any(sp.isAncestorOf(c) for sp in panels):
                cards.append(QRectF(c.mapTo(self, QPoint(0, 0)), QSize(c.width(), c.height())))
        return cards

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 30, 30)
        p.setClipPath(clip)
        if getattr(self, "_backdrop", None) is not None:
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.drawImage(QRectF(self.rect()), self._backdrop)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        else:
            p.fillPath(clip, INK)

        p.setPen(Qt.NoPen)
        for r in self._floating_cards():
            if not r.intersects(QRectF(e.rect())):
                continue
            for i in range(8, 0, -1):
                p.setBrush(QColor(0, 0, 0, 7))
                p.drawRoundedRect(r.adjusted(-i * 1.6, -i * 1.0 + 8, i * 1.6, i * 2.2 + 8),
                                  R_CARD + i * 1.5, R_CARD + i * 1.5)

        p.setClipping(False)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(rgba(CREAM, 22), 1))
        p.drawRoundedRect(rect, 30, 30)

    # ---------- drag & drop of PDFs ----------
    @staticmethod
    def _pdfs(mime):
        return [u.toLocalFile() for u in mime.urls()
                if u.isLocalFile() and u.toLocalFile().lower().endswith(".pdf")]

    def dragEnterEvent(self, e):
        if self.mode and self._has_work() and self._pdfs(e.mimeData()):
            e.acceptProposedAction()
            if self.pages.currentIndex() == 1 and self.tabs.index() != self._fui.T_SCAN:
                self.tabs.set_index(self._fui.T_SCAN)
            self.drop.set_drag(True)

    def dragLeaveEvent(self, e):
        if self._has_work():
            self.drop.set_drag(False)

    def dropEvent(self, e):
        if not self._has_work():
            return
        self.drop.set_drag(False)
        files = self._pdfs(e.mimeData())
        if files and self.mode:
            e.acceptProposedAction()
            if self.pages.currentIndex() != 1:
                self.pages.setCurrentWidget(self.work)
                self.waves.set_calm(True)
            self.tabs.set_index(self._fui.T_SCAN)
            self.add_files(files)

    # ---------- drag window ----------
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag_pos = e.globalPosition().toPoint()

    def mouseMoveEvent(self, e):
        if self.drag_pos is not None:
            delta = e.globalPosition().toPoint() - self.drag_pos
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self.drag_pos = e.globalPosition().toPoint()

    def mouseReleaseEvent(self, e):
        self.drag_pos = None
