"""
Finance screens: the welcome (Company / Personal) picker with its wave backdrop, the tab bar,
the New entry sheet, and the Bills, Income and Overview pages. They share the glass widgets and
palette of the scanner screen.

UX rules followed on every page, so learning one page teaches the others:
  · one primary action per page, top right, always in the same place;
  · actions only appear when they make sense for what is selected;
  · nothing destructive happens on a single click (Delete asks for a second click);
  · empty lists say what to do next, in one sentence.
"""
import math
import os
import threading
import time
from datetime import date, timedelta

from PySide6.QtCore import (QAbstractAnimation, QEasingCurve, QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl,
                            QVariantAnimation, Signal)
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QKeySequence,
                           QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient,
                           QShortcut, QTransform)
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QButtonGroup, QComboBox,
                               QFileDialog, QFrame, QGraphicsOpacityEffect, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu, QScrollArea,
                               QSizePolicy, QTableWidget, QTableWidgetItem, QToolTip, QVBoxLayout, QWidget)

from . import core, daily_tip, finance, i18n
from .app import (FitLabel, GlassButton, GlassCard, HoverMixin, RowDelegate, SidePanel, Switch, fade_in,
                  focus_ring, glass_edge, glass_fill, paint_acrylic, stagger_in)
from .i18n import tr, trc, trn
from .theme import (AMBER, CREAM, CREAM_HI, DANGER, FIELD_H, FOREST, INK, MUTED, OLIVE, ORO, ORO_HI, R_CARD,
                    SAGE, SOFT, T_BODY, T_CAPTION, T_LARGE, T_TITLE, css, font, hand_font, mix, ms, px,
                    rgba, serif_font)

OK_GREEN = QColor("#A8D5A2")          # money in: soft sage, readable on ink
ID_ROLE = Qt.UserRole + 7
DOC_ROLE = Qt.UserRole + 8

# tab order: where you stand → what you owe → what came in → the tool that brings documents in
T_OVERVIEW, T_BILLS, T_INCOME, T_SCAN = range(4)
TAB_LABELS = ["Net balance", "Bills", "Income", "Scan"]          # by tab index
# the dock reads as the sum it stands for: Income − Bills = Net balance, then Scan on its own
DOCK_ORDER = [T_INCOME, T_BILLS, T_OVERVIEW, T_SCAN]

BILL, INCOME = "bill", "income"
DIM_GREY = QColor("#7C867F")

# category colours: one calm, green-leaning family (the brand stays monochrome + sage);
# a category keeps its colour everywhere: table dot, ring slice, legend
CAT_PALETTE = [QColor(c) for c in ("#86B596", "#E8EDE7", "#4F9C8C", "#D9C7A0", "#B5CF8A",
                                   "#8DB9C4", "#E3A984", "#5E8466", "#C4B6D6", "#A9B8AE",
                                   "#CDBB86", "#6FB0A0")]


def category_color(mode, cat):
    if cat in ("Other", "Everything else"):
        return DIM_GREY
    cats = [c for c in finance.BILL_CATEGORIES[mode] + finance.INCOME_CATEGORIES[mode]
            if c != "Other"]
    cats = list(dict.fromkeys(cats))
    i = cats.index(cat) if cat in cats else abs(hash(cat))
    return CAT_PALETTE[i % len(CAT_PALETTE)]


_ICONS = {}


def category_icon(mode, cat):
    key = (mode, cat)
    if key not in _ICONS:
        pm = QPixmap(28, 28)
        pm.setDevicePixelRatio(2)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(category_color(mode, cat))
        p.drawEllipse(QRectF(2, 2, 10, 10))
        p.end()
        _ICONS[key] = QIcon(pm)
    return _ICONS[key]


def money(v):
    return ("-R$ " if v < 0 else "R$ ") + core.fmt_money(abs(v))


def caption(text):
    l = QLabel(text)
    l.setFont(font(T_CAPTION, QFont.DemiBold))
    l.setStyleSheet(f"color: {MUTED.name()}; padding-left: 6px;")
    return l


def muted(text, px=T_CAPTION, color=MUTED):
    l = QLabel(text)
    l.setFont(font(px))
    l.setStyleSheet(f"color: {color.name()};")
    return l


def field(text, widget):
    col = QVBoxLayout()
    col.setSpacing(7)
    col.addWidget(caption(text))
    col.addWidget(widget)
    return col


def line_edit(placeholder="", width=None, text=""):
    e = QLineEdit(text)
    e.setPlaceholderText(placeholder)
    e.setFixedHeight(FIELD_H)
    if width:
        e.setFixedWidth(width)
    return e


def combo(items, width=None):
    c = QComboBox()
    c.addItems(items)
    c.setFixedHeight(FIELD_H)
    if width:
        c.setFixedWidth(width)
    return c


class _FitColumns(QWidget):
    """Hides optional columns, lowest priority first, when the table gets too narrow to show
    them next to a readable stretch column; brings them back when there is room again."""

    def __init__(self, table, widths, stretch, optional, min_stretch=170):
        super().__init__(table)
        self.hide()
        self.t, self.widths, self.stretch = table, widths, stretch
        self.optional, self.min_stretch = list(optional), px(min_stretch)
        table.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() in (ev.Type.Resize, ev.Type.Show):
            QTimer.singleShot(0, self.fit)       # after the viewport has its new size
        return False

    def fit(self):
        avail = self.t.viewport().width()
        hidden = set()
        def need():
            return sum(px(w) for i, w in enumerate(self.widths)
                       if i != self.stretch and i not in hidden) + self.min_stretch
        for col in self.optional:
            if need() <= avail:
                break
            hidden.add(col)
        for i in range(len(self.widths)):
            self.t.setColumnHidden(i, i in hidden)


def make_table(headers, widths, right=(), center=(), stretch=1, optional=()):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setShowGrid(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.ExtendedSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(60)
    t.horizontalHeader().setHighlightSections(False)
    t.horizontalHeader().setFixedHeight(50)
    t.setFont(font(15))
    t.setFrameShape(QFrame.NoFrame)
    t.setWordWrap(False)
    t.setTextElideMode(Qt.ElideRight)
    t.setIconSize(QSize(14, 14))
    t.setItemDelegate(RowDelegate(t))
    for i, w in enumerate(widths):
        t.setColumnWidth(i, px(w))
        al = Qt.AlignRight if i in right else Qt.AlignCenter if i in center else Qt.AlignLeft
        t.horizontalHeaderItem(i).setTextAlignment(al | Qt.AlignVCenter)
    t.horizontalHeader().setStretchLastSection(False)
    t.horizontalHeader().setSectionResizeMode(stretch, QHeaderView.Stretch)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t._right, t._center = right, center
    t._fit = _FitColumns(t, widths, stretch, optional)
    return t


def put_row(t, values, row_id, colors=None, doc="", icons=None, tips=None):
    r = t.rowCount()
    t.insertRow(r)
    for c, v in enumerate(values):
        it = QTableWidgetItem(v)
        if icons and c in icons:
            it.setIcon(icons[c])
        if tips and c in tips:
            it.setToolTip(tips[c])
        it.setData(ID_ROLE, row_id)
        it.setData(DOC_ROLE, doc)
        if c in t._right:
            it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        elif c in t._center:
            it.setTextAlignment(Qt.AlignCenter)
        if colors and c in colors:
            it.setForeground(colors[c])
        t.setItem(r, c, it)


def selected_rows(t):
    return sorted({i.row() for i in t.selectedIndexes()})


def selected_ids(t):
    return sorted({t.item(r, 0).data(ID_ROLE) for r in selected_rows(t)})


def selected_docs(t):
    return [d for d in dict.fromkeys(t.item(r, 0).data(DOC_ROLE) for r in selected_rows(t)) if d]


def open_document(path, notify):
    if path and os.path.exists(path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
    else:
        notify("That document was moved or deleted", error=True)


def card(inner_layout, margins=(14, 12, 14, 12)):
    c = GlassCard()
    inner_layout.setContentsMargins(*margins)
    c.setLayout(inner_layout)
    return c


def ease(t):
    """0..1 → 0..1, cubic ease-out."""
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


# =====================
# WELCOME · waves
# =====================
_SEA_T0 = time.monotonic()

# (baseline as a share of height, amplitude px, wavelength px, speed, colour, alpha)
# lively = the welcome screen; calm = behind a space, lower and quieter so tables stay legible
SEA_LIVELY = [
    (0.66, 26, 980, 0.16, FOREST, 120),
    (0.72, 22, 720, -0.22, SAGE, 32),
    (0.79, 18, 560, 0.30, CREAM, 12),
    (0.86, 14, 430, -0.38, SAGE, 24),
]
SEA_CALM = [
    (0.80, 18, 1100, 0.07, FOREST, 120),
    (0.85, 15, 820, -0.10, SAGE, 22),
    (0.90, 12, 640, 0.13, CREAM, 9),
    (0.95, 10, 480, -0.16, SAGE, 18),
]


def sea_time():
    """One clock for every painter of the sea (the crisp layer and the blurred acrylic copy)."""
    return time.monotonic() - _SEA_T0


def _lerp(a, b, t):
    return a + (b - a) * t


def sea_top(h, calm):
    """y where the highest wave can reach: everything above it never changes."""
    return min(_lerp(a[0], b[0], calm) * h - _lerp(a[1], b[1], calm) * 1.5
               for a, b in zip(SEA_LIVELY, SEA_CALM))


def paint_sea(p, w, h, t, calm=0.0, strength=1.0, crests=True):
    """Layered sine waves filling the bottom of a w × h area. calm: 0 lively … 1 calm.
    The phase is integrated per layer as speed × t, so changing calm mid-flight never jumps."""
    for a, b in zip(SEA_LIVELY, SEA_CALM):
        base = _lerp(a[0], b[0], calm)
        amp = _lerp(a[1], b[1], calm)
        length = _lerp(a[2], b[2], calm)
        speed = _lerp(a[3], b[3], calm)
        color = a[4]
        alpha = _lerp(a[5], b[5], calm) * strength
        y0 = h * base
        k = 2 * math.pi / length

        def y(x):
            return (y0 + amp * math.sin(k * x + t * speed * 2 * math.pi)
                    + amp * 0.35 * math.sin(k * 2.3 * x - t * speed * 3.1))

        path = QPainterPath()
        path.moveTo(0, y(0))
        step = 10
        for x in range(step, int(w) + step, step):
            path.lineTo(x, y(x))
        crest = QPainterPath(path)
        path.lineTo(w, h)
        path.lineTo(0, h)
        path.closeSubpath()
        top = y0 - amp * 1.4
        g = QLinearGradient(0, top, 0, h)
        g.setColorAt(0, rgba(color, alpha))
        g.setColorAt(1, rgba(color, alpha * 0.15))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawPath(path)
        if crests:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(rgba(CREAM, 26 * strength), 1.2))
            p.drawPath(crest)


class WaveField(QWidget):
    """The slow sea behind the whole app. Lively on the welcome screen; calm (lower, slower,
    fainter, fewer frames) behind a space, so it never competes with the numbers. Repaints only
    the band the waves can reach, never takes the mouse, and sleeps while the window is minimised."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.calm = 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._morph = QVariantAnimation(self)
        self._morph.setDuration(900)
        self._morph.setEasingCurve(QEasingCurve.InOutCubic)
        self._morph.valueChanged.connect(self._set)

    def set_calm(self, on):
        self._morph.stop()
        self._morph.setStartValue(self.calm)
        self._morph.setEndValue(1.0 if on else 0.0)
        self._morph.start()

    def _set(self, v):
        self.calm = float(v)
        self.timer.setInterval(33 if self.calm < 0.5 else 60)   # ~30 fps lively, ~16 fps calm
        self.update()

    def _tick(self):
        if self.window().isMinimized():
            return
        top = int(max(0, sea_top(self.height(), self.calm) - 4))
        self.update(0, top, self.width(), self.height() - top)

    def showEvent(self, e):
        self.timer.start(33 if self.calm < 0.5 else 60)
        super().showEvent(e)

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 30, 30)
        p.setClipPath(clip)
        paint_sea(p, self.width(), self.height(), sea_time(), self.calm)


class HandwrittenTitle(QWidget):
    """A line of fine handwriting that writes itself in from left to right, then gets a sage swash."""

    def __init__(self, text, px=76):
        super().__init__()
        self.text = text
        self.f = hand_font(px)
        self.write = 0.0      # 0..1, set by the welcome clock
        self.swash = 0.0
        fm = QFontMetrics(self.f)
        self.setFixedHeight(fm.height() + 30)
        self.setMinimumWidth(fm.horizontalAdvance(text) + 60)

    def set_text(self, text):
        self.text = text
        self.setMinimumWidth(QFontMetrics(self.f).horizontalAdvance(text) + 60)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fm = QFontMetrics(self.f)
        tw = fm.horizontalAdvance(self.text)
        x0 = (self.width() - tw) / 2
        base = fm.ascent() + 6
        path = QPainterPath()
        path.addText(x0, base, self.f, self.text)

        # the ink edge: opaque behind the pen, a short soft fade just ahead of it
        fade = 60
        pen_x = x0 - fade + (tw + 2 * fade) * self.write
        g = QLinearGradient(pen_x, 0, pen_x + fade, 0)
        g.setColorAt(0, rgba(CREAM, 255))
        g.setColorAt(1, rgba(CREAM, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawPath(path)
        if 0.02 < self.write < 0.98:                 # a sage nib glinting where the pen is
            nib = QPointF(min(x0 + tw, pen_x + fade * 0.4), base - fm.ascent() * 0.35)
            rg = QRadialGradient(nib, 22)
            rg.setColorAt(0, rgba(ORO_HI, 150))
            rg.setColorAt(1, rgba(ORO_HI, 0))
            p.setBrush(rg)
            p.drawEllipse(nib, 22, 22)

        if self.swash > 0:                           # loose underline, drawn like a pen stroke
            y = base + 14
            sw = QPainterPath()
            sw.moveTo(x0 + tw * 0.06, y + 2)
            sw.cubicTo(x0 + tw * 0.30, y + 16, x0 + tw * 0.62, y - 10, x0 + tw * 0.96, y + 4)
            pts = [sw.pointAtPercent(i / 60 * self.swash) for i in range(61)]
            stroke = QPainterPath(pts[0])
            for pt in pts[1:]:
                stroke.lineTo(pt)
            p.setPen(QPen(rgba(ORO, 210), 3.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(stroke)


class ChoiceCard(HoverMixin, QAbstractButton):
    """Big glass tile on the welcome screen. It tilts toward the cursor (a little perspective),
    rises in on the welcome clock, and teaches its keyboard shortcut in the corner."""

    def __init__(self, key, title, lines, monogram=None, icon=None):
        super().__init__()
        self.key, self.title, self.lines = key, title, lines
        self.monogram, self.icon = monogram, icon
        self.rise = 1.0                                   # entrance: 0 hidden → 1 in place
        self._tilt = QPointF(0, 0)                        # -1..1 where the cursor is on the card
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setMinimumSize(360, 300)
        self._init_hover()

    def sizeHint(self):
        return QSize(420, 320)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.click()
        elif e.key() in (Qt.Key_Left, Qt.Key_Right):
            self.focusNextPrevChild(e.key() == Qt.Key_Right)
        else:
            super().keyPressEvent(e)

    def mouseMoveEvent(self, e):
        if ms(1):
            pos = e.position()
            self._tilt = QPointF((pos.x() / max(1, self.width())) * 2 - 1,
                                 (pos.y() / max(1, self.height())) * 2 - 1)
            self.update()
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        self._tilt = QPointF(0, 0)
        super().leaveEvent(e)

    def _icon(self, p, c, color):
        p.setPen(QPen(color, 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        x, y = c.x(), c.y()
        if self.icon == "company":                       # building with windows
            p.drawRoundedRect(QRectF(x - 14, y - 16, 28, 32), 3, 3)
            for dx in (-6, 6):
                for dy in (-8, 0):
                    p.drawPoint(QPointF(x + dx, y + dy))
            p.drawLine(QPointF(x - 4, y + 16), QPointF(x - 4, y + 9))
            p.drawLine(QPointF(x + 4, y + 16), QPointF(x + 4, y + 9))
            p.drawLine(QPointF(x - 4, y + 9), QPointF(x + 4, y + 9))
        elif self.icon == "personal":                    # person
            p.drawEllipse(QPointF(x, y - 8), 7, 7)
            p.drawArc(QRectF(x - 14, y + 2, 28, 26), 0, 180 * 16)
        elif self.monogram:                              # language: a bold monogram
            p.setPen(color)
            p.setFont(serif_font(26))
            p.drawText(QRectF(x - 40, y - 30, 80, 60), Qt.AlignCenter, self.monogram)

    def paintEvent(self, e):
        if self.rise <= 0.001:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(min(1.0, self.rise))
        h = self._hover
        rect = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        c = rect.center()
        # perspective tilt toward the cursor + the entrance rise
        t = QTransform()
        t.translate(c.x(), c.y() + (1 - self.rise) * 30)
        t.rotate(-self._tilt.x() * 5 * h, Qt.YAxis)
        t.rotate(self._tilt.y() * 4 * h, Qt.XAxis)
        s = (0.985 if self.isDown() else 1.0) * (1 + 0.012 * h)
        t.scale(s, s)
        t.translate(-c.x(), -c.y())
        p.setTransform(t)
        rad = R_CARD + 6
        p.setPen(Qt.NoPen)
        for i in range(1, 5):
            p.setBrush(rgba(ORO, 13 * h * (5 - i) / 4))
            p.drawRoundedRect(rect.adjusted(-i * 2, -i * 2, i * 2, i * 2), rad + i * 2, rad + i * 2)
        p.setBrush(glass_fill(rect, h, top=26, bottom=10, lift=30))
        p.setPen(glass_edge(rect, h, width=1.3, top=70, bottom=22))
        p.drawRoundedRect(rect, rad, rad)
        if h > 0.01:                                     # a light spot that follows the cursor
            spot = QPointF(c.x() + self._tilt.x() * rect.width() / 2, c.y() + self._tilt.y() * rect.height() / 2)
            rg = QRadialGradient(spot, rect.width() * 0.7)
            rg.setColorAt(0, rgba(CREAM, 26 * h))
            rg.setColorAt(1, rgba(CREAM, 0))
            clip = QPainterPath()
            clip.addRoundedRect(rect, rad, rad)
            p.save()
            p.setClipPath(clip)
            p.fillRect(rect, rg)
            p.restore()

        bubble = QRectF(rect.left() + 34, rect.top() + 34, 76, 76)
        p.setPen(Qt.NoPen)
        p.setBrush(mix(rgba(CREAM, 40), ORO, h) if h > 0.01 else rgba(CREAM, 40))
        p.drawEllipse(bubble)
        self._icon(p, bubble.center(), INK if h > 0.5 else CREAM)

        kr = QRectF(rect.right() - 34 - 34, rect.top() + 34, 34, 34)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(rgba(ORO if h > 0.5 else CREAM, 60 + 120 * h), 1.2))
        p.drawRoundedRect(kr, 10, 10)
        p.setPen(mix(MUTED, ORO_HI, h))
        p.setFont(font(T_CAPTION + 2, QFont.DemiBold))
        p.drawText(kr, Qt.AlignCenter, self.key)

        x = rect.left() + 36
        p.setPen(mix(CREAM, CREAM_HI, h))
        p.setFont(serif_font(27))
        p.drawText(QRectF(x, bubble.bottom() + 20, rect.width() - 60, 48),
                   Qt.AlignLeft | Qt.AlignVCenter, self.title)
        size, avail = T_BODY, rect.width() - 60        # shrink a touch rather than clip a long line
        while size > T_CAPTION and max(QFontMetrics(font(size)).horizontalAdvance("·  " + t)
                                       for t in self.lines) > avail:
            size -= 0.5
        p.setFont(font(size))
        p.setPen(SOFT)
        y = bubble.bottom() + 76
        for line in self.lines:
            p.drawText(QRectF(x, y, rect.width() - 60, 26), Qt.AlignLeft | Qt.AlignVCenter,
                       "·  " + line)
            y += 28

        if self._kb_focus:
            focus_ring(p, rect.adjusted(-3, -3, 3, 3), rad + 3)


ModeCard = ChoiceCard          # the 1.x name


class WelcomePage(QWidget):
    """Two short steps on a slow sea, each one gesture on one clock:
      1. Bem-vindo / Welcome: Português or English (first run, or the language pill);
      2. Welcome to Synvox: Company or Personal finance.
    Keys 1 / 2 choose, arrows + Enter work too."""
    chosen = Signal(str)          # mode
    language = Signal(str)        # "pt" | "en"

    DURATION = 2600       # ms, whole entrance

    def __init__(self, last_mode=None, first_run=False, stage=None):
        super().__init__()
        self.last_mode = last_mode
        self.stage = stage or ("lang" if first_run else "mode")
        self.setFocusPolicy(Qt.StrongFocus)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 10)
        lay.setSpacing(4)
        lay.addStretch(1)

        self.hello = HandwrittenTitle("", 76)
        lay.addWidget(self.hello)
        self.q = FitLabel("", min_scale=0.7)      # shrinks a little on a narrow window
        self.q.setFont(serif_font(T_LARGE - 4))
        self.q.setStyleSheet(f"color: {CREAM.name()};")
        self.sub = FitLabel("", min_scale=0.7)
        self.sub.setFont(font(T_BODY))
        self.sub.setStyleSheet(f"color: {SOFT.name()};")
        self._fades = []
        for w in (self.q, self.sub):
            w.setAlignment(Qt.AlignCenter)
            fx = QGraphicsOpacityEffect(w)
            w.setGraphicsEffect(fx)
            self._fades.append(fx)
            lay.addWidget(w)
        lay.addSpacing(18)

        row = QHBoxLayout()
        row.setSpacing(28)
        row.addStretch()
        self.cards = {
            "pt": ChoiceCard("1", "Português", ["Brasil · R$ · DD/MM/AAAA", "Toda a interface em português",
                                                "Dá para trocar depois"], monogram="Pt"),
            "en": ChoiceCard("2", "English", ["Same app, same books", "Brazilian documents, English UI",
                                              "You can switch any time"], monogram="En"),
            "company": ChoiceCard("1", tr("Company finance"),
                                  [tr("Scan supplier invoices (NF, CT-e)"),
                                   tr("Every entry backed by a document"),
                                   tr("Accounts payable, balance, XLSX")], icon="company"),
            "personal": ChoiceCard("2", tr("Personal finance"),
                                   [tr("Add bills and income by hand"),
                                    tr("Or scan your bills and boletos"),
                                    tr("See your balance and what's due")], icon="personal"),
        }
        for key, c in self.cards.items():
            if key in ("pt", "en"):
                c.clicked.connect(lambda _=False, k=key: self.language.emit(k))
            else:
                c.clicked.connect(lambda _=False, m=key: self.chosen.emit(m))
            row.addWidget(c)
        row.addStretch()
        lay.addLayout(row)

        foot = QHBoxLayout()
        foot.addStretch()
        self.last = QLabel("")
        self.last.setAlignment(Qt.AlignCenter)
        self.last.setFont(font(T_CAPTION))
        self.last.setStyleSheet(f"color: {MUTED.name()};")
        self.btn_lang = GlassButton(f"{i18n.LANGS[i18n.lang()]}  ⇄", height=36, px=13, hpad=16)
        self.btn_lang.setToolTip(tr("Change the language"))
        self.btn_lang.clicked.connect(lambda: self.show_stage("lang"))
        foot.addWidget(self.last)
        foot.addSpacing(14)
        foot.addWidget(self.btn_lang)
        foot.addStretch()
        self.foot = QWidget()
        self.foot.setLayout(foot)
        fx = QGraphicsOpacityEffect(self.foot)
        self.foot.setGraphicsEffect(fx)
        self._fades.append(fx)
        lay.addSpacing(12)
        lay.addWidget(self.foot)
        lay.addStretch(2)

        for k in ("1", "2"):
            sc = QShortcut(QKeySequence(k), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda k=k: self._key(k))

        self.clock = QVariantAnimation(self)
        self.clock.setStartValue(0.0)
        self.clock.setEndValue(float(self.DURATION))
        self.clock.setDuration(self.DURATION)
        self.clock.valueChanged.connect(self._frame)
        self._apply_stage()
        self._frame(float(self.DURATION))          # fully drawn until play() is called

    def _visible_cards(self):
        keys = ("pt", "en") if self.stage == "lang" else ("company", "personal")
        return [self.cards[k] for k in keys]

    def _key(self, k):
        cards = self._visible_cards()
        cards[0 if k == "1" else 1].click()

    def _apply_stage(self):
        lang = self.stage == "lang"
        # hide first, then show: four cards visible at once, even for a moment, would set a
        # minimum four cards wide and the window would grow to it
        show = [c for key, c in self.cards.items() if (key in ("pt", "en")) == lang]
        for c in self.cards.values():
            if c not in show:
                c.setVisible(False)
        for c in show:
            c.setVisible(True)
        if lang:
            self.hello.set_text("Bem-vindo  ·  Welcome")
            self.q.setText("Escolha seu idioma  ·  Choose your language")
            self.sub.setText("O Synvox lê notas, contas e boletos, e cuida do seu saldo.  ·  "
                             "Synvox reads invoices, bills and boletos, and keeps your balance.")
            self.btn_lang.hide()
            self.last.setText("1 · Português     2 · English")
            cur = self.cards[i18n.lang()]
            cur.setFocus(Qt.ShortcutFocusReason)
        else:
            self.hello.set_text(tr("Welcome to Synvox"))
            self.q.setText(tr("What are we managing today?"))
            self.sub.setText(tr("Each space keeps its own bills, income and balance. You can switch any time."))
            self.btn_lang.show()
            self.set_last(self.last_mode)

    def show_stage(self, stage):
        """Animated switch between the two steps: the cards sink away, the new ones rise."""
        if stage == self.stage:
            self.play()
            return
        if not ms(1):
            self.stage = stage
            self._apply_stage()
            self._frame(float(self.DURATION))
            return
        out = QVariantAnimation(self)
        out.setStartValue(1.0)
        out.setEndValue(0.0)
        out.setDuration(260)
        out.setEasingCurve(QEasingCurve.InCubic)

        def step(v):
            v = float(v)
            for c in self._visible_cards():
                c.rise = v
                c.update()
            for fx in self._fades:
                fx.setOpacity(min(fx.opacity(), v))
            self.hello.write = v
            self.hello.swash = v
            self.hello.update()

        def done():
            self.stage = stage
            self._apply_stage()
            self.play()
        out.valueChanged.connect(step)
        out.finished.connect(done)
        self._out = out
        out.start()

    def set_last(self, mode):
        self.last_mode = mode
        hint = tr("Press 1 or 2 to choose · arrows and Enter work too")
        if mode in finance.MODES:
            self.last.setText(tr("Last time you used {mode}", mode=tr(finance.MODES[mode])) + "  ·  " + hint)
            self.cards[mode].setFocus(Qt.ShortcutFocusReason)     # ring = "Enter opens this"
        else:
            self.last.setText(hint)
            self.setFocus()

    def play(self):
        if self.stage == "mode":
            self.set_last(self.last_mode)
        self.clock.stop()
        if not ms(1):
            self._frame(float(self.DURATION))
            return
        self._frame(0.0)
        self.clock.start()

    def _frame(self, t):
        def win(a, b):
            return ease((t - a) / (b - a))

        self.hello.write = win(0, 1500)
        self.hello.swash = win(1250, 2000)
        self.hello.update()
        self._fades[0].setOpacity(win(700, 1300))      # question
        self._fades[1].setOpacity(win(900, 1500))      # subtitle
        self._fades[2].setOpacity(win(2000, 2600))     # foot
        for i, c in enumerate(self._visible_cards()):
            c.rise = QEasingCurve(QEasingCurve.OutBack).valueForProgress(win(1150 + 140 * i, 1850 + 140 * i)) \
                if t < self.DURATION else 1.0
            c.update()


# =====================
# SEGMENTED CONTROL (tabs, filters, kind toggle)
# =====================
class SegButton(HoverMixin, QAbstractButton):
    """One segment. It paints only its label: the selected pill is drawn by the parent and glides
    between segments, and each label darkens as the pill slides under it."""

    def __init__(self, text, height=42):
        super().__init__()
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._f = font(T_BODY if height >= 44 else 15, QFont.DemiBold)
        self._h = height
        self.setFixedHeight(height)
        self._init_hover()

    def sizeHint(self):
        return QSize(QFontMetrics(self._f).horizontalAdvance(self.text()) + 44, self._h)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        r = rect.height() / 2
        seg = self.parentWidget()
        cover = 0.0
        ind = getattr(seg, "_ind", None)
        if ind is not None and ind.width() > 0:
            mine = QRectF(self.geometry())
            inter = ind.intersected(mine)
            cover = max(0.0, min(1.0, inter.width() / max(1.0, mine.width())))
        if self._hover > 0.01 and cover < 0.5:
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(CREAM, 22 * self._hover))
            p.drawRoundedRect(rect, r, r)
        p.setPen(mix(mix(SOFT, CREAM, self._hover), INK, cover))
        if self._kb_focus:
            p.save()
            focus_ring(p, rect, r)
            p.restore()
        p.setFont(self._f)
        p.drawText(rect, Qt.AlignCenter, self.text())


class Segmented(QFrame):
    changed = Signal(int)

    def __init__(self, labels, height=58):
        super().__init__()
        self.setFixedHeight(height)
        lay = QHBoxLayout(self)
        pad = 5 if height >= 50 else 4
        lay.setContentsMargins(pad, pad, pad, pad)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for i, label in enumerate(labels):
            b = SegButton(label, height - 2 * pad)
            self.group.addButton(b, i)
            lay.addWidget(b)
            self.buttons.append(b)
        self.buttons[0].setChecked(True)
        self._ind = QRectF()
        self._glide = QVariantAnimation(self)
        self._glide.setEasingCurve(QEasingCurve.OutBack)
        self._glide.valueChanged.connect(self._move)
        self.group.idClicked.connect(self._clicked)

    def _clicked(self, i):
        self._slide_to(i, True)
        self.changed.emit(i)

    def _target(self, i):
        return QRectF(self.buttons[i].geometry()).adjusted(2, 2, -2, -2)

    def _slide_to(self, i, animate):
        target = self._target(i)
        if not animate or not ms(1) or self._ind.width() <= 0 or not self.isVisible():
            self._glide.stop()
            self._ind = target
            self._repaint()
            return
        self._glide.stop()
        self._glide.setStartValue(self._ind)
        self._glide.setEndValue(target)
        self._glide.setDuration(380)
        self._glide.start()

    def _move(self, r):
        self._ind = QRectF(r)
        self._repaint()

    def _repaint(self):
        self.update()
        for b in self.buttons:
            b.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, lambda: self._slide_to(max(0, self.index()), False))

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, lambda: self._slide_to(max(0, self.index()), False))

    def index(self):
        return self.group.checkedId()

    def set_index(self, i, emit=True, animate=True):
        self.buttons[i].setChecked(True)
        self._slide_to(i, animate)
        if emit:
            self.changed.emit(i)

    def set_badge(self, i, text):
        base = self.buttons[i].text().split("  ")[0]
        self.buttons[i].setText(f"{base}  {text}" if text else base)
        self.buttons[i].updateGeometry()
        QTimer.singleShot(0, lambda: self._slide_to(max(0, self.index()), False))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(glass_fill(rect, 0, top=18, bottom=8, lift=0))
        p.setPen(glass_edge(rect, 0, top=50, bottom=16))
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        if self._ind.width() > 0:
            r = self._ind.height() / 2
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(ORO, 40))
            p.drawRoundedRect(self._ind.adjusted(-1, 1, 1, 3), r, r)
            p.setBrush(CREAM)
            p.drawRoundedRect(self._ind, r, r)
            sheen = QLinearGradient(self._ind.topLeft(), self._ind.bottomLeft())
            sheen.setColorAt(0, QColor(255, 255, 255, 90))
            sheen.setColorAt(0.6, QColor(255, 255, 255, 0))
            p.setBrush(sheen)
            p.drawRoundedRect(self._ind, r, r)


def dock_icon(p, tab, rect, color):
    """Line icons drawn on a 20 × 20 grid: an inbox (income), a receipt (bills), a wallet
    (net balance) and a viewfinder (scan)."""
    p.save()
    p.translate(rect.topLeft())
    p.scale(rect.width() / 20, rect.height() / 20)
    pen = QPen(color, 1.7)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    path = QPainterPath()
    if tab == T_INCOME:
        path.moveTo(10, 2.5)
        path.lineTo(10, 11.5)
        path.moveTo(6.2, 8)
        path.lineTo(10, 11.8)
        path.lineTo(13.8, 8)
        path.moveTo(2.8, 12)
        path.lineTo(2.8, 17)
        path.lineTo(17.2, 17)
        path.lineTo(17.2, 12)
    elif tab == T_BILLS:
        path.moveTo(4.5, 2.5)
        path.lineTo(15.5, 2.5)
        path.lineTo(15.5, 17.5)
        for k, x in enumerate((13.7, 11.8, 10, 8.2, 6.3, 4.5)):
            path.lineTo(x, 16 if k % 2 == 0 else 17.5)
        path.closeSubpath()
        path.moveTo(7.5, 7)
        path.lineTo(12.5, 7)
        path.moveTo(7.5, 10.5)
        path.lineTo(11, 10.5)
    elif tab == T_OVERVIEW:
        path.addRoundedRect(QRectF(2.5, 5.5, 15, 11.5), 2.6, 2.6)
        path.moveTo(4.5, 5.5)
        path.lineTo(13.2, 2.8)
        path.lineTo(14.2, 5.5)
        path.addRoundedRect(QRectF(12, 9.2, 5.5, 4.2), 1.6, 1.6)
    else:
        for x, y, dx, dy in ((3, 3, 1, 1), (17, 3, -1, 1), (3, 17, 1, -1), (17, 17, -1, -1)):
            path.moveTo(x, y + 4.2 * dy)
            path.lineTo(x, y)
            path.lineTo(x + 4.2 * dx, y)
        path.moveTo(5.5, 10)
        path.lineTo(14.5, 10)
    p.drawPath(path)
    if tab == T_OVERVIEW:
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(14.6, 11.3), 0.95, 0.95)
    p.restore()


class DockButton(HoverMixin, QAbstractButton):
    """One place in the dock: an icon beside its name. Like SegButton it paints only itself; the
    selected pill belongs to the dock and glides, and the label turns ink as the pill slides under."""

    def __init__(self, tab, text, height):
        super().__init__()
        self.tab = tab
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)    # the wide dock shares its width
        self._f = font(15, QFont.DemiBold)
        self.badge = 0
        self.badge_color = DANGER
        self._init_hover()

    def sizeHint(self):
        return QSize(QFontMetrics(self._f).horizontalAdvance(self.text()) + 30 + 22 + 26, self.height())

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        r = rect.height() / 2
        dock = self.parentWidget()
        cover = 0.0
        ind = getattr(dock, "_ind", None)
        if ind is not None and ind.width() > 0:
            mine = QRectF(self.geometry())
            cover = max(0.0, min(1.0, ind.intersected(mine).width() / max(1.0, mine.width())))
        if self.isDown():
            c = rect.center()
            p.translate(c)
            p.scale(0.96, 0.96)
            p.translate(-c)
        if self._hover > 0.01 and cover < 0.5:
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(CREAM, 20 * self._hover))
            p.drawRoundedRect(rect, r, r)
        if self._kb_focus:
            focus_ring(p, rect, r)
        color = mix(mix(SOFT, CREAM, self._hover), INK, cover)
        tw = QFontMetrics(self._f).horizontalAdvance(self.text())
        x = rect.center().x() - (20 + 9 + tw) / 2
        icon = QRectF(x, rect.center().y() - 10, 20, 20)
        dock_icon(p, self.tab, icon, color)
        p.setPen(color)
        p.setFont(self._f)
        p.drawText(QRectF(icon.right() + 9, rect.top(), tw + 4, rect.height()),
                   Qt.AlignVCenter | Qt.AlignLeft, self.text())
        if self.badge:
            t = str(self.badge) if self.badge < 10 else "9+"
            bf = font(11, QFont.Bold)
            bw = max(17, QFontMetrics(bf).horizontalAdvance(t) + 9)
            br = QRectF(icon.right() - 12, icon.top() - 8, bw, 17)
            p.setPen(QPen(mix(INK, CREAM, 0.08 + 0.85 * cover), 2))       # a ring cut out of what's behind
            p.setBrush(self.badge_color)
            p.drawRoundedRect(br, 8.5, 8.5)
            p.setPen(INK)
            p.setFont(bf)
            p.drawText(br, Qt.AlignCenter, t)


class DockSign(QLabel):
    """The quiet − and = between the dock's places."""

    def __init__(self, sign):
        super().__init__(sign)
        self.setFont(font(17, QFont.DemiBold))
        self.setAlignment(Qt.AlignCenter)
        self.setFixedWidth(16)
        self.setStyleSheet(f"color: {css(CREAM, 0.30)};")


class Dock(GlassCard):
    """Floating navigation at the bottom of a space: Income − Bills = Net balance, then Scan.
    It spans the page's width and its places share it, so it grows and shrinks with the window.
    Same contract as Segmented (index, set_index, changed, buttons by tab index, set_badge)."""
    changed = Signal(int)
    H = 66

    def __init__(self, labels):
        super().__init__()
        self.radius = self.H / 2
        self.setFixedHeight(self.H)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = [None] * len(labels)
        for k, tab in enumerate(DOCK_ORDER):
            if k in (1, 2):
                lay.addWidget(DockSign("−" if k == 1 else "="))
            elif k == 3:
                line = QFrame()
                line.setFixedSize(1, 28)
                line.setStyleSheet(f"background: {css(CREAM, 0.16)};")
                lay.addSpacing(8)
                lay.addWidget(line, 0, Qt.AlignVCenter)
                lay.addSpacing(8)
            b = DockButton(tab, labels[tab], self.H - 16)
            self.group.addButton(b, tab)
            lay.addWidget(b)
            self.buttons[tab] = b
        self.buttons[DOCK_ORDER[2]].setChecked(True)
        self._ind = QRectF()
        self._glide = QVariantAnimation(self)
        self._glide.setEasingCurve(QEasingCurve.OutBack)
        self._glide.valueChanged.connect(self._move)
        self.group.idClicked.connect(self._clicked)

    # same motion as Segmented
    def _clicked(self, i):
        self._slide_to(i, True)
        self.changed.emit(i)

    def _target(self, i):
        return QRectF(self.buttons[i].geometry()).adjusted(2, 2, -2, -2)

    def _slide_to(self, i, animate):
        target = self._target(i)
        if not animate or not ms(1) or self._ind.width() <= 0 or not self.isVisible():
            self._glide.stop()
            self._ind = target
            self._repaint()
            return
        self._glide.stop()
        self._glide.setStartValue(self._ind)
        self._glide.setEndValue(target)
        self._glide.setDuration(420)
        self._glide.start()

    def _move(self, r):
        self._ind = QRectF(r)
        self._repaint()

    def _repaint(self):
        self.update()
        for b in self.buttons:
            b.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, lambda: self._slide_to(max(0, self.index()), False))

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, lambda: self._slide_to(max(0, self.index()), False))

    def index(self):
        return self.group.checkedId()

    def set_index(self, i, emit=True, animate=True):
        self.buttons[i].setChecked(True)
        self._slide_to(i, animate)
        if emit:
            self.changed.emit(i)

    def set_badge(self, i, n, alert=False):
        """A count on the icon: terracotta when something is overdue, amber when it's only due soon."""
        b = self.buttons[i]
        b.badge = n
        b.badge_color = DANGER if alert else AMBER
        b.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, self.radius, self.radius)
        paint_acrylic(self, p, path, tint_alpha=185, veil=16)
        p.setBrush(Qt.NoBrush)
        p.setPen(glass_edge(rect, 0, top=80, bottom=18))
        p.drawRoundedRect(rect, self.radius, self.radius)
        if self._ind.width() > 0:
            r = self._ind.height() / 2
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(ORO, 46))
            p.drawRoundedRect(self._ind.adjusted(-1, 1, 1, 3), r, r)
            p.setBrush(CREAM)
            p.drawRoundedRect(self._ind, r, r)
            sheen = QLinearGradient(self._ind.topLeft(), self._ind.bottomLeft())
            sheen.setColorAt(0, QColor(255, 255, 255, 90))
            sheen.setColorAt(0.6, QColor(255, 255, 255, 0))
            p.setBrush(sheen)
            p.drawRoundedRect(self._ind, r, r)


# =====================
# SMALL SHARED PIECES
# =====================
class ConfirmButton(GlassButton):
    """Destructive action in two clicks: the first arms it (terracotta, 'Click again…'),
    the second does it. It disarms itself after a few seconds or when the selection changes."""
    confirmed = Signal()

    def __init__(self, text, armed_text=None):
        armed_text = armed_text or tr("Click again to delete")
        super().__init__(text)
        self.base, self.armed_text = text, armed_text
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.timeout.connect(self.disarm)
        self.clicked.connect(self._click)

    def _click(self):
        if self.kind == "danger":
            self.disarm()
            self.confirmed.emit()
        else:
            self.kind = "danger"
            self.setText(self.armed_text)
            self._t.start(3500)
            self.update()

    def disarm(self):
        self._t.stop()
        self.kind = "glass"
        self.setText(self.base)
        self.update()


class EmptyHint(QWidget):
    """One-line guidance centred over an empty table."""

    def __init__(self, table):
        super().__init__(table.viewport())
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(6)
        self.title = QLabel()
        self.title.setFont(hand_font(40))
        self.title.setStyleSheet(f"color: {ORO.name()};")
        self.sub = QLabel()
        self.sub.setFont(font(T_BODY))
        self.sub.setStyleSheet(f"color: {MUTED.name()};")
        for l in (self.title, self.sub):
            l.setAlignment(Qt.AlignCenter)
            lay.addWidget(l)
        table.viewport().installEventFilter(self)
        self._vp = table.viewport()

    def set(self, title, sub, visible):
        self.title.setText(title)
        self.sub.setText(sub)
        self.setGeometry(self._vp.rect())
        self.setVisible(visible)

    def eventFilter(self, obj, ev):
        if ev.type() == ev.Type.Resize:
            self.setGeometry(self._vp.rect())
        return False


def page_header(left_widget, action):
    """Top row shared by Bills and Income: filters / context on the left, THE action on the right."""
    row = QHBoxLayout()
    row.setSpacing(14)
    row.addWidget(left_widget, 0, Qt.AlignVCenter)
    row.addStretch()
    if action is not None:
        if isinstance(action, QWidget):
            row.addWidget(action, 0, Qt.AlignVCenter)
        else:
            row.addLayout(action)
    return row


# =====================
# NEW ENTRY SHEET
# =====================
class EntrySheet(SidePanel):
    """One place to type a bill or an income by hand.
    Personal books: Bill or Income. Company books: Income only, and only with a document
    attached (company bills come in through Scan, where the PDF is the document)."""
    saved = Signal(str)          # BILL | INCOME

    def __init__(self, parent, notify):
        super().__init__(parent)
        self.notify = notify
        self.ledger, self.mode, self.kind, self.doc = None, "personal", BILL, ""

        outer = QVBoxLayout(self.sheet)
        outer.setContentsMargins(30, 26, 30, 24)
        outer.setSpacing(12)

        head = QHBoxLayout()
        self.title = QLabel(tr("New entry"))
        self.title.setFont(hand_font(42))
        self.title.setStyleSheet(f"color: {CREAM.name()};")
        close = GlassButton("✕", height=40, px=14, circle=True)
        close.setToolTip(tr("Close (Esc)"))
        close.clicked.connect(self.close_panel)
        head.addWidget(self.title)
        head.addStretch()
        head.addWidget(close)
        outer.addLayout(head)
        self.intro = muted("", T_CAPTION + 1, SOFT)
        self.intro.setWordWrap(True)
        outer.addWidget(self.intro)

        self.kind_seg = Segmented([tr("Bill to pay"), trc("kind", "Income")], height=52)
        self.kind_seg.changed.connect(lambda i: self._set_kind(BILL if i == 0 else INCOME))
        outer.addWidget(self.kind_seg)

        # the form scrolls if the window is short; the buttons below never do
        body = QWidget()
        form = QVBoxLayout(body)
        form.setContentsMargins(0, 4, 4, 4)
        form.setSpacing(8)

        self.f_amount = QLineEdit()
        self.f_amount.setPlaceholderText("R$ 0,00")
        self.f_amount.setObjectName("amount")
        self.f_amount.setFixedHeight(72)
        # look: QLineEdit#amount in theme.STYLE (big money field, still a pill)
        self.c_amount = caption(tr("AMOUNT"))
        form.addWidget(self.c_amount)
        form.addWidget(self.f_amount)
        form.addSpacing(4)

        self.c_name = caption("")
        self.f_name = line_edit()
        form.addWidget(self.c_name)
        form.addWidget(self.f_name)
        form.addSpacing(4)

        self.c_date = caption("")
        self.f_date = line_edit(tr("DD/MM/YYYY"))
        drow = QHBoxLayout()
        drow.setSpacing(8)
        drow.addWidget(self.f_date, 1)
        self.chip_a = GlassButton("", height=42, px=14, hpad=14)
        self.chip_b = GlassButton("", height=42, px=14, hpad=14)
        for c in (self.chip_a, self.chip_b):
            c.setFocusPolicy(Qt.NoFocus)
            drow.addWidget(c)
        self.chip_a.clicked.connect(lambda: self._chip(0))
        self.chip_b.clicked.connect(lambda: self._chip(1))
        form.addWidget(self.c_date)
        form.addLayout(drow)
        form.addWidget(muted(tr("Tip: type 15 for the 15th of this month, or 15/01 for January 15")))
        form.addSpacing(4)

        self.f_cat = combo([])
        self.f_cat.activated.connect(self._cat_picked)        # only fires for the user's own pick
        crow = QHBoxLayout()
        crow.addWidget(caption(tr("CATEGORY")))
        crow.addStretch()
        self.cat_hint = muted("", T_CAPTION, ORO)
        crow.addWidget(self.cat_hint)
        form.addLayout(crow)
        form.addWidget(self.f_cat)
        form.addSpacing(6)

        self.sw = Switch()
        self.sw_label = QLabel()
        self.sw_label.setFont(font(T_BODY, QFont.Medium))
        self.sw_label.setStyleSheet(f"color: {CREAM.name()};")
        self.sw_help = muted("")
        srow = QHBoxLayout()
        stext = QVBoxLayout()
        stext.setSpacing(0)
        stext.addWidget(self.sw_label)
        stext.addWidget(self.sw_help)
        srow.addLayout(stext)
        srow.addStretch()
        srow.addWidget(self.sw)
        form.addLayout(srow)
        form.addSpacing(6)

        # company only: the document behind the entry
        self.doc_box = QWidget()
        dl = QVBoxLayout(self.doc_box)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(7)
        dl.addWidget(caption(tr("DOCUMENT (REQUIRED)")))
        drow2 = QHBoxLayout()
        self.btn_doc = GlassButton(tr("Attach document…"), height=FIELD_H, px=15, hpad=20)
        self.btn_doc.clicked.connect(self._pick_doc)
        self.doc_name = muted("", 14, SOFT)
        self.doc_name.setWordWrap(True)
        self.doc_name.setMinimumWidth(10)
        drow2.addWidget(self.btn_doc)
        drow2.addWidget(self.doc_name, 1)
        dl.addLayout(drow2)
        form.addWidget(self.doc_box)

        self.f_notes = line_edit(tr("Optional"))
        form.addWidget(caption(tr("NOTES")))
        form.addWidget(self.f_notes)
        form.addStretch()

        scroll = QScrollArea()
        scroll.setWidget(body)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body.setObjectName("entryForm")
        scroll.setStyleSheet("QScrollArea, QWidget#entryForm { background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)
        body.setAutoFillBackground(False)
        outer.addWidget(scroll, 1)

        # live sentence: says what will happen before it happens
        self.preview = QLabel()
        self.preview.setWordWrap(True)
        self.preview.setFont(font(15, QFont.Medium))
        self.preview.setMinimumHeight(40)
        outer.addWidget(self.preview)

        btns = QHBoxLayout()
        cancel = GlassButton(tr("Cancel"))
        cancel.clicked.connect(self.close_panel)
        self.btn_save = GlassButton(tr("Add"), kind="primary", hpad=40)
        self.btn_save.setToolTip("Enter")
        self.btn_save.clicked.connect(self.save)
        btns.addWidget(cancel)
        btns.addStretch()
        btns.addWidget(self.btn_save)
        outer.addLayout(btns)

        for e in (self.f_amount, self.f_name, self.f_date, self.f_notes):
            e.returnPressed.connect(self.save)
            e.textChanged.connect(self._update_preview)
        self.f_name.textChanged.connect(self._auto_category)
        self._cat_auto = True
        self.sw.toggled.connect(self._update_preview)
        self.f_cat.currentIndexChanged.connect(self._update_preview)

    # ----- open -----
    def open_for(self, ledger, mode, kind=BILL):
        self.ledger, self.mode = ledger, mode
        manual = finance.MANUAL_ENTRY[mode]
        kind = kind if manual else INCOME
        self.kind_seg.setVisible(manual)
        self.doc_box.setVisible(not manual)
        self.doc = ""
        self.doc_name.setText(tr("Receipt, NF de serviço, contract…"))
        self.doc_name.setStyleSheet(f"color: {SOFT.name()};")
        if manual:
            self.title.setText(tr("New entry"))
            self.intro.setText(tr("Type it once. It lands in Bills or Income and updates your balance."))
        else:
            self.title.setText(tr("Income with document"))
            self.intro.setText(tr("Company entries need a document behind them. Bills come in "
                                  "through Scan; income needs its receipt or invoice."))
        for e in (self.f_amount, self.f_name, self.f_notes):
            e.clear()
        self.kind_seg.set_index(0 if kind == BILL else 1, emit=False)
        self._set_kind(kind)
        self.show_panel()
        self.f_amount.setFocus()

    def _set_kind(self, kind):
        self.kind = kind
        bill = kind == BILL
        self.c_name.setText(tr("WHO DO YOU PAY?") if bill else tr("WHERE IS IT FROM?"))
        self.f_name.setPlaceholderText(tr("Landlord, Enel, Vivo…") if bill else
                                       (tr("Client, bank…") if self.mode == "company"
                                        else tr("Employer, client…")))
        self.c_date.setText(tr("DUE DATE") if bill else tr("RECEIVED ON"))
        self.chip_a.setText(tr("Today"))
        self.chip_b.setText(tr("In 7 days") if bill else tr("Yesterday"))
        self.f_date.setText("" if bill else core.fmt_date(date.today()))
        cats = (finance.BILL_CATEGORIES if bill else finance.INCOME_CATEGORIES)[self.mode]
        self.f_cat.blockSignals(True)
        self.f_cat.clear()
        for c in cats:
            self.f_cat.addItem(tr(c), c)
        self.f_cat.blockSignals(False)
        self._cat_auto = True
        self._auto_category()
        self.sw.setChecked(False)
        self.sw_label.setText(tr("Already paid") if bill else tr("Repeats every month"))
        self.sw_help.setText(tr("Counts as paid today") if bill else
                             tr("Used for the end-of-month forecast"))
        self.btn_save.setText(tr("Add bill") if bill else tr("Add income"))
        self._update_preview()

    def _cat_picked(self, *_):
        self._cat_auto = False
        self.cat_hint.setText("")

    def _auto_category(self, *_):
        """Pick the category from the name while the user hasn't chosen one: first what they
        filed this name under before, then the keyword rules."""
        if not self._cat_auto or self.ledger is None:
            return
        name = self.f_name.text().strip()
        cat, how = self.ledger.suggest_category(name, self.kind) if name else (None, None)
        self.f_cat.blockSignals(True)
        if cat and self.f_cat.findData(cat) >= 0:
            self.f_cat.setCurrentIndex(self.f_cat.findData(cat))
            self.cat_hint.setText(tr("✦ auto · like last time") if how == "learned"
                                  else tr("✦ auto · from the name"))
        else:
            self.f_cat.setCurrentIndex(max(0, self.f_cat.findData("Other")))
            self.cat_hint.setText("")
        self.f_cat.blockSignals(False)
        self._update_preview()

    def _chip(self, i):
        today = date.today()
        if i == 0:
            d = today
        else:
            d = today + timedelta(days=7) if self.kind == BILL else today - timedelta(days=1)
        self.f_date.setText(core.fmt_date(d))

    def _pick_doc(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Attach the document for this income"), "",
                                              tr("Documents") + " (*.pdf *.png *.jpg *.jpeg *.xml);;"
                                              + tr("All files") + " (*)")
        if path:
            self.doc = path
            self.doc_name.setText(os.path.basename(path))
            self.doc_name.setStyleSheet(f"color: {CREAM.name()};")
            self._update_preview()

    # ----- read + check -----
    def _values(self):
        """(values, problem, widget_to_fix). problem is None when the entry can be saved."""
        try:
            amt = core.parse_money(self.f_amount.text())
        except ValueError:
            amt = None
        name = self.f_name.text().strip()
        d = finance.parse_user_date(self.f_date.text())
        v = dict(amount=amt, name=name, date=d, category=self.f_cat.currentData() or "Other",
                 flag=self.sw.isChecked(), notes=self.f_notes.text().strip())
        if not amt or amt <= 0:
            return v, tr("Type the amount, e.g. 150,00"), self.f_amount
        if not name:
            return v, (tr("Who is the bill from?") if self.kind == BILL
                       else tr("Where did the money come from?")), self.f_name
        if self.f_date.text().strip() and not d:
            return v, tr("That date doesn't exist. Try DD/MM/YYYY."), self.f_date
        if self.kind == INCOME and not d:
            return v, tr("When did it arrive? Press Today if it was today."), self.f_date
        if not finance.MANUAL_ENTRY[self.mode] and not self.doc:
            return v, tr("Attach the document first."), self.btn_doc
        return v, None, None

    def _update_preview(self, *_):
        v, problem, _w = self._values()
        if not (self.f_amount.text().strip() or self.f_name.text().strip()):
            self._say(tr("Fill in the amount and the name; the rest is optional."), MUTED)
            return
        if problem:
            self._say(problem, MUTED)
            return
        if self.kind == BILL:
            if v["flag"]:
                where = tr("in Bills as Paid, and comes off your balance today")
            elif v["date"]:
                st = finance.Bill(0, "", "", 0, None, v["date"], None, "", "", "").status()
                where = tr("in Bills as {status}, due {date}", status=tr(st), date=core.fmt_date(v["date"]))
            else:
                where = tr("in Bills as Open, with no due date")
            self._say(tr("{name} · {amount} goes {where}.", name=v["name"], amount=money(v["amount"]),
                         where=where), SOFT)
        else:
            rep = " " + tr("Repeats monthly.") if v["flag"] else ""
            self._say(tr("{amount} from {name} goes in Income on {date}.", amount=money(v["amount"]),
                         name=v["name"], date=core.fmt_date(v["date"])) + rep, SOFT)

    def _say(self, text, color):
        self.preview.setText(text)
        self.preview.setStyleSheet(f"color: {color.name()};")

    def save(self):
        v, problem, widget = self._values()
        if problem:
            self._say(problem, DANGER)
            widget.setFocus()
            return
        if self.kind == BILL:
            today = date.today()
            self.ledger.add_bill(v["name"], v["amount"], due=v["date"] or (today if v["flag"] else None),
                                 category=v["category"], notes=v["notes"],
                                 paid_on=today if v["flag"] else None)
            self.notify(tr("Bill added · {name} · {amount}", name=v["name"], amount=money(v["amount"])))
        else:
            self.ledger.add_income(v["name"], v["amount"], received=v["date"],
                                   category=v["category"], recurring=v["flag"], notes=v["notes"],
                                   document=self.doc)
            self.notify(tr("Income added · {amount} from {name}", amount=money(v["amount"]), name=v["name"]))
        self.saved.emit(self.kind)
        self.close_panel()


def pick_category(page, kind):
    """Category menu under a page's Category button; moves the selected rows. What you choose
    is what Synvox learns: the next entry with the same name lands in the same category."""
    ids = selected_ids(page.table)
    if not ids:
        return
    cats = (finance.BILL_CATEGORIES if kind == BILL else finance.INCOME_CATEGORIES)[page.mode]
    menu = QMenu(page)
    head = menu.addAction(tr("Move {n} to…", n=len(ids)))
    head.setEnabled(False)
    menu.addSeparator()
    for c in cats:
        a = menu.addAction(category_icon(page.mode, c), tr(c))
        a.setData(c)
    btn = page.btn_cat
    act = menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))
    if act is None or act is head:
        return
    page.ledger.set_category(kind, ids, act.data())
    page.notify(tr("{n} moved to {cat} · same names will follow next time", n=len(ids), cat=act.text()))
    page.refresh()
    page.changed.emit()


def primary_action(mode, tab):
    """The one primary button in the header, by space and tab: (label, kind, tooltip) or None.
    Personal books are typed by hand; company books only take what has a document."""
    if finance.MANUAL_ENTRY[mode]:
        return {T_OVERVIEW: (tr("＋  New"), BILL, tr("Add a bill or an income by hand (Ctrl+N)")),
                T_BILLS: (tr("＋  New bill"), BILL, tr("Type a bill by hand (Ctrl+N)")),
                T_INCOME: (tr("＋  New income"), INCOME, tr("Type an income by hand (Ctrl+N)"))}.get(tab)
    return {T_BILLS: (tr("Scan invoices"), "scan", tr("Bills come from scanned documents (Ctrl+4)")),
            T_INCOME: (tr("＋  Income with document"), INCOME,
                       tr("Company income needs its receipt or invoice attached (Ctrl+N)"))}.get(tab)


# =====================
# BILLS
# =====================
STATUS_COLOR = {finance.OVERDUE: DANGER, finance.DUE_SOON: CREAM_HI, finance.OPEN: SOFT,
                finance.PAID: OK_GREEN}
FILTERS = ["To pay", finance.OVERDUE, finance.DUE_SOON, finance.PAID, "All"]


class BillsPage(QWidget):
    changed = Signal()
    new_entry = Signal(str)       # ask the window to open the entry sheet
    go_scan = Signal()

    def __init__(self, ledger, mode, notify, stamp=None):
        super().__init__()
        self.ledger, self.mode, self.notify, self.stamp = ledger, mode, notify, stamp
        self.manual = finance.MANUAL_ENTRY[mode]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        self.filter = Segmented([trc("filter", f) for f in FILTERS], height=52)
        self.filter.changed.connect(lambda *_: self.refresh())
        note = None if self.manual else muted(tr("Company bills come from scanned documents"), 14)
        if note is not None:                       # wraps on a narrow window instead of widening it
            note.setWordWrap(True)
            note.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addLayout(page_header(self.filter, note))

        inner = QVBoxLayout()
        # personal: no invoice numbers, so no NUMBER column; due and paid dates share one
        # column that says it in words ("In 3 days", "2 days late", "Paid 03/12")
        if self.manual:
            self.cols = ["STATUS", "NAME", "CATEGORY", "AMOUNT", "WHEN", "NOTES"]
            widths = [130, 220, 180, 140, 150, 200]
        else:
            self.cols = ["STATUS", "SUPPLIER", "NUMBER", "CATEGORY", "AMOUNT", "WHEN", "NOTES"]
            widths = [130, 220, 110, 160, 140, 150, 150]
        c = self.cols.index
        self.table = make_table([tr(h) for h in self.cols], widths, right=(c("AMOUNT"),),
                                center=tuple(c(x) for x in ("STATUS", "NUMBER", "WHEN") if x in self.cols),
                                optional=tuple(c(x) for x in ("NOTES", "NUMBER") if x in self.cols))
        self.table.itemSelectionChanged.connect(self._sync)
        self.table.itemDoubleClicked.connect(lambda *_: self.toggle_paid())
        sc = QShortcut(QKeySequence.Delete, self.table)
        sc.setContext(Qt.WidgetShortcut)
        sc.activated.connect(self.delete)
        self.empty = EmptyHint(self.table)
        inner.addWidget(self.table)
        self.list_card = card(inner)
        lay.addWidget(self.list_card, 1)

        foot = QHBoxLayout()
        foot.setSpacing(10)
        self.total = QLabel("")
        self.total.setFont(font(T_TITLE, QFont.DemiBold))
        self.hint = muted("")
        left = QVBoxLayout()
        left.setSpacing(2)
        left.addWidget(self.total)
        left.addWidget(self.hint)
        foot.addLayout(left)
        foot.addStretch()
        self.btn_doc = GlassButton(tr("Open document"))
        self.btn_doc.clicked.connect(lambda: [open_document(d, self.notify)
                                              for d in selected_docs(self.table)[:3]])
        self.btn_paid = GlassButton(tr("Mark paid"), kind="primary")
        self.btn_unpaid = GlassButton(tr("Mark unpaid"))
        self.btn_cat = GlassButton(tr("Category  ▾"))
        self.btn_cat.setToolTip(tr("Move the selected bills to another category. "
                                   "New bills with the same name will follow."))
        self.btn_del = ConfirmButton(tr("Delete"))
        self.btn_paid.clicked.connect(lambda: self.set_paid(True))
        self.btn_unpaid.clicked.connect(lambda: self.set_paid(False))
        self.btn_cat.clicked.connect(lambda: pick_category(self, BILL))
        self.btn_del.confirmed.connect(self.delete)
        for b in (self.btn_doc, self.btn_cat, self.btn_unpaid, self.btn_del, self.btn_paid):
            foot.addWidget(b)
        lay.addLayout(foot)
        self.foot_row = foot
        self.refresh()

    def entrance(self):
        return [self.filter, self.list_card]

    def _status_filter(self):
        f = FILTERS[max(0, self.filter.index())]
        if f == "All":
            return None
        if f == "To pay":
            return (finance.OVERDUE, finance.DUE_SOON, finance.OPEN)
        return f

    def refresh(self):
        t = self.table
        t.setRowCount(0)
        everything = self.ledger.bills()
        bills = self.ledger.bills(self._status_filter())
        ci = self.cols.index
        today = date.today()
        for b in bills:
            st = b.status(today)
            vals = {"STATUS": tr(st), "NAME": b.supplier, "SUPPLIER": b.supplier, "NUMBER": b.number,
                    "CATEGORY": tr(b.category), "AMOUNT": money(b.amount),
                    "WHEN": when_text(b, today), "NOTES": b.notes}
            colors = {0: STATUS_COLOR[st]}
            if st == finance.PAID:
                colors = {c: MUTED for c in range(len(self.cols))} | {0: OK_GREEN}
            elif st == finance.OVERDUE:
                colors[ci("WHEN")] = DANGER
            tip = (tr("Due {date}", date=core.fmt_date(b.due) or "—")
                   + (" · " + tr("paid {date}", date=core.fmt_date(b.paid_on)) if b.paid_on else ""))
            put_row(t, [vals[c] for c in self.cols], b.id, colors=colors, doc=b.source,
                    icons={ci("CATEGORY"): category_icon(self.mode, b.category)},
                    tips={ci("WHEN"): tip, ci("NOTES"): b.notes})
        # counts on the filter pills: the page explains itself
        counts = {s: 0 for s in (finance.OVERDUE, finance.DUE_SOON, finance.OPEN, finance.PAID)}
        for b in everything:
            counts[b.status()] += 1
        to_pay = counts[finance.OVERDUE] + counts[finance.DUE_SOON] + counts[finance.OPEN]
        for i, n in enumerate((to_pay, counts[finance.OVERDUE], counts[finance.DUE_SOON])):
            self.filter.set_badge(i, str(n) if n else "")

        n = len(bills)
        total = sum(b.amount for b in bills)
        self.total.setText(trn("{n} bill", "{n} bills", n) + f"  ·  {money(total)}" if n
                           else tr("Nothing here"))
        self.total.setStyleSheet(f"color: {(CREAM if n else MUTED).name()};")
        if not everything:
            self.empty.set(tr("No bills yet"),
                           tr("Press ＋ New bill to type one, or scan a bill in the Scan tab.")
                           if self.manual else tr("Scan supplier invoices and add them to your bills."),
                           True)
        elif not bills:
            self.empty.set(tr("All clear"), tr("No bills match this filter."), True)
        else:
            self.empty.set("", "", False)
        self._sync()

    def _sync(self):
        ids = set(selected_ids(self.table))
        self.btn_del.disarm()
        paid = {b.id for b in self.ledger.bills() if b.paid_on}
        self.btn_paid.setVisible(bool(ids - paid))
        self.btn_unpaid.setVisible(bool(ids & paid))
        self.btn_cat.setVisible(bool(ids))
        self.btn_del.setVisible(bool(ids))
        self.btn_doc.setVisible(bool(selected_docs(self.table)))
        if ids:
            self.hint.setText(tr("{n} selected · double-click switches paid / unpaid · Del deletes",
                                 n=len(ids)))
        else:
            self.hint.setText(tr("Select a bill to mark it paid, recategorize or delete it"))

    def set_paid(self, paid):
        ids = selected_ids(self.table)
        for i in ids:
            self.ledger.set_paid(i, date.today() if paid else None)
        if ids:
            self.notify(trn("{n} bill marked paid", "{n} bills marked paid", len(ids)) if paid else
                        trn("{n} bill marked unpaid", "{n} bills marked unpaid", len(ids)))
            if paid and self.stamp is not None:
                total = sum(b.amount for b in self.ledger.bills() if b.id in ids)
                c = self.list_card.mapTo(self.window(), self.list_card.rect().center())
                self.stamp.slam(tr("PAID"), money(total), SAGE, c)
        self.refresh()
        self.changed.emit()

    def toggle_paid(self):
        ids = selected_ids(self.table)
        if len(ids) != 1:
            return
        paid = {b.id: b.paid_on for b in self.ledger.bills()}.get(ids[0])
        self.set_paid(not paid)

    def delete(self):
        ids = selected_ids(self.table)
        for i in ids:
            self.ledger.delete_bill(i)
        if ids:
            self.notify(trn("Deleted {n} bill", "Deleted {n} bills", len(ids)))
        self.refresh()
        self.changed.emit()


# =====================
# INCOME
# =====================
class IncomePage(QWidget):
    changed = Signal()
    new_entry = Signal(str)

    def __init__(self, ledger, mode, notify):
        super().__init__()
        self.ledger, self.mode, self.notify = ledger, mode, notify
        self.manual = finance.MANUAL_ENTRY[mode]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        self.context = muted("", T_BODY, SOFT)
        self.context.setFixedHeight(52)               # same height as the Bills filter row
        lay.addLayout(page_header(self.context, None))

        inner = QVBoxLayout()
        heads = ["RECEIVED", "SOURCE", "CATEGORY", "AMOUNT", "MONTHLY", "NOTES"]
        widths = [140, 300, 170, 160, 110, 200]
        if not self.manual:
            heads.append("DOCUMENT")
            widths.append(200)
        self.table = make_table([tr(h) for h in heads], widths, right=(3,), center=(0, 4),
                                optional=(5, 4) if self.manual else (5, 6, 4))
        self.table.itemSelectionChanged.connect(self._sync)
        if not self.manual:
            self.table.itemDoubleClicked.connect(
                lambda it: open_document(it.data(DOC_ROLE), self.notify))
        sc = QShortcut(QKeySequence.Delete, self.table)
        sc.setContext(Qt.WidgetShortcut)
        sc.activated.connect(self.delete)
        self.empty = EmptyHint(self.table)
        inner.addWidget(self.table)
        self.list_card = card(inner)
        lay.addWidget(self.list_card, 1)

        foot = QHBoxLayout()
        foot.setSpacing(10)
        self.total = QLabel("")
        self.total.setFont(font(T_TITLE, QFont.DemiBold))
        self.hint = muted("")
        left = QVBoxLayout()
        left.setSpacing(2)
        left.addWidget(self.total)
        left.addWidget(self.hint)
        foot.addLayout(left)
        foot.addStretch()
        self.btn_doc = GlassButton(tr("Open document"))
        self.btn_doc.clicked.connect(lambda: [open_document(d, self.notify)
                                              for d in selected_docs(self.table)[:3]])
        self.btn_cat = GlassButton(tr("Category  ▾"))
        self.btn_cat.setToolTip(tr("Move the selected entries to another category. "
                                   "New entries with the same name will follow."))
        self.btn_cat.clicked.connect(lambda: pick_category(self, INCOME))
        self.btn_del = ConfirmButton(tr("Delete"))
        self.btn_del.confirmed.connect(self.delete)
        foot.addWidget(self.btn_doc)
        foot.addWidget(self.btn_cat)
        foot.addWidget(self.btn_del)
        lay.addLayout(foot)
        self.refresh()

    def entrance(self):
        return [self.context, self.list_card]

    def refresh(self):
        t = self.table
        t.setRowCount(0)
        items = self.ledger.incomes()
        for i in items:
            vals = [core.fmt_date(i.received), i.source, tr(i.category), money(i.amount),
                    "↻ " + tr("yes") if i.recurring else "", i.notes]
            if not self.manual:
                vals.append(os.path.basename(i.document) or "—")
            put_row(t, vals, i.id, colors={3: OK_GREEN}, doc=i.document,
                    icons={2: category_icon(self.mode, i.category)}, tips={5: i.notes})
        today = date.today()
        month = sum(i.amount for i in items if (i.received.year, i.received.month)
                    == (today.year, today.month))
        rec = sum(1 for i in items if i.recurring)
        self.context.setText(trn("{n} monthly source feeds the forecast",
                                 "{n} monthly sources feed the forecast", rec) if rec else
                             tr("Turn on “Repeats every month” for regular income to see a forecast"))
        self.total.setText(tr("This month") + f"  ·  {money(month)}" if items else tr("No income yet"))
        self.total.setStyleSheet(f"color: {(CREAM if items else MUTED).name()};")
        self.empty.set(tr("No income yet"),
                       tr("Press ＋ New income to add your salary or any money that came in.")
                       if self.manual else
                       tr("Press ＋ Income with document and attach the receipt or invoice."),
                       not items)
        self._sync()

    def _sync(self):
        n = len(selected_ids(self.table))
        self.btn_del.disarm()
        self.btn_del.setVisible(bool(n))
        self.btn_cat.setVisible(bool(n))
        self.btn_doc.setVisible(bool(selected_docs(self.table)))
        if n:
            self.hint.setText(tr("{n} selected · Del deletes", n=n)
                              + ("" if self.manual else " · " + tr("double-click opens the document")))
        else:
            self.hint.setText(tr("Select an entry to recategorize or delete it") if self.manual else
                              tr("Select an entry to open its document or delete it"))

    def delete(self):
        ids = selected_ids(self.table)
        for i in ids:
            self.ledger.delete_income(i)
        if ids:
            self.notify(trn("Deleted {n} entry", "Deleted {n} entries", len(ids)))
        self.refresh()
        self.changed.emit()


# =====================
# OVERVIEW
# =====================
MOOD_COLOR = {"good": OK_GREEN, "warn": CREAM_HI, "bad": DANGER, "info": SOFT}


class ElideLabel(QLabel):
    """One-line label that ends in … instead of being cut when there is no room."""

    def __init__(self, text=""):
        super().__init__()
        self._full = text
        self.setMinimumWidth(10)
        self.setToolTip(text)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.setText(QFontMetrics(self.font()).elidedText(self._full, Qt.ElideRight, self.width()))

    def sizeHint(self):
        return QSize(QFontMetrics(self.font()).horizontalAdvance(self._full) + 2,
                     super().sizeHint().height())


def hand_label(text, size=32, color=ORO):
    l = QLabel(text)
    l.setFont(hand_font(size))
    l.setStyleSheet(f"color: {color.name()};")
    return l


class Metric(QWidget):
    """Caption over a big number over a quiet line: the right side of the Today card.
    Money counts up (or down) to its new value, like a till."""

    def __init__(self, label):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(caption(label))
        self.v = QLabel("")
        self.v.setFont(font(30, QFont.Bold))
        self.v.setContentsMargins(6, 0, 0, 0)
        self.s = muted("", T_CAPTION, SOFT)
        self.s.setContentsMargins(6, 0, 0, 0)
        lay.addWidget(self.v)
        lay.addWidget(self.s)
        self._val = None
        self._count = QVariantAnimation(self)
        self._count.setEasingCurve(QEasingCurve.OutCubic)
        self._count.valueChanged.connect(lambda v: self.v.setText(money(float(v))))

    def set(self, value, sub="", color=CREAM):
        self._count.stop()
        self.v.setText(value)
        self.v.setStyleSheet(f"color: {color.name()};")
        self.s.setText(sub)
        self.s.setVisible(bool(sub))

    def set_money(self, amount, sub="", color=CREAM):
        start = self._val if self._val is not None else 0.0
        self._val = amount
        self.v.setStyleSheet(f"color: {color.name()};")
        self.s.setText(sub)
        self.s.setVisible(bool(sub))
        self._count.stop()
        if not ms(1) or abs(amount - start) < 0.005:
            self.v.setText(money(amount))
            return
        self._count.setStartValue(float(start))
        self._count.setEndValue(float(amount))
        self._count.setDuration(900)
        self._count.start()


def money_short(v):
    """Whole reais, for numbers read at a glance: 'R$ 1.678', '−R$ 624'."""
    n = int(abs(v) + 0.5)                      # half up, like a till (Python's round() goes to even)
    text = "R$ " + f"{n:,}".replace(",", ".")
    return ("−" + text) if v < -0.5 else text


def tile_icon(p, kind, c, r, color):
    """Small line icons centred on c: alert (!), check, clock, flow (in and out arrows)."""
    p.save()
    pen = QPen(color, 1.9)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    x, y = c.x(), c.y()
    if kind == "alert":
        p.drawLine(QPointF(x, y - r * 0.5), QPointF(x, y + r * 0.12))
        p.setBrush(color)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(x, y + r * 0.48), 1.4, 1.4)
    elif kind == "check":
        path = QPainterPath()
        path.moveTo(x - r * 0.45, y + r * 0.02)
        path.lineTo(x - r * 0.12, y + r * 0.34)
        path.lineTo(x + r * 0.48, y - r * 0.32)
        p.drawPath(path)
    elif kind == "clock":
        p.drawEllipse(c, r * 0.58, r * 0.58)
        p.drawLine(QPointF(x, y), QPointF(x, y - r * 0.34))
        p.drawLine(QPointF(x, y), QPointF(x + r * 0.26, y + r * 0.14))
    else:                                         # flow: in (down, left) and out (up, right)
        for dx, up in ((-r * 0.26, False), (r * 0.26, True)):
            top, bot = y - r * 0.48, y + r * 0.48
            p.drawLine(QPointF(x + dx, top), QPointF(x + dx, bot))
            tip = top if up else bot
            k = 1 if up else -1
            p.drawLine(QPointF(x + dx - r * 0.2, tip + k * r * 0.22), QPointF(x + dx, tip))
            p.drawLine(QPointF(x + dx + r * 0.2, tip + k * r * 0.22), QPointF(x + dx, tip))
    p.restore()


class StatTile(HoverMixin, QAbstractButton):
    """One status of the day, number first: a coloured icon, two words, a big value and a count.
    The value counts up when it changes; hover lifts the tile; a click opens what's behind it."""

    def __init__(self, caption, icon):
        super().__init__()
        self.caption, self.icon = caption, icon
        self.setFixedHeight(px(64))
        self.setMinimumWidth(px(130))
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._init_hover()
        self.tone, self.count, self.value, self.empty = SOFT, 0, 0.0, ""
        self.ins = self.outs = 0.0
        self._shown = 0.0
        self._grow = 1.0
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def _step(self, v):
        self._grow = float(v)
        self._shown = self._from + (self.value - self._from) * self._grow
        self.update()

    def _animate(self, start):
        self._from = start
        self._anim.stop()
        if not ms(1):
            self._step(1.0)
            return
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(900)
        self._anim.start()

    def set_money(self, amount, count, tone, empty, icon=None, tip=""):
        start = self._shown
        self.value, self.count, self.tone, self.empty = amount, count, tone, empty
        if icon:
            self.icon = icon
        self.setToolTip(tip)
        self._animate(start)

    def set_flow(self, ins, outs, tip=""):
        self.ins, self.outs, self.tone = ins, outs, SAGE
        self.value = ins - outs
        self.setToolTip(tip)
        self._animate(0.0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self._hover
        rect = QRectF(self.rect()).adjusted(1, 3 - 2 * h, -1, -1 - 2 * h)
        if self.isDown():
            c = rect.center()
            p.translate(c)
            p.scale(0.97, 0.97)
            p.translate(-c)
        r = 20
        narrow = rect.width() < px(190)            # small windows: smaller icon and number
        ir = 12 if narrow else 17
        path = QPainterPath()
        path.addRoundedRect(rect, r, r)
        p.fillPath(path, rgba(CREAM, 9 + 10 * h))
        icon_c = QPointF(rect.left() + (21 if narrow else 30), rect.center().y())
        glow = QRadialGradient(icon_c, rect.height() * 1.25)
        glow.setColorAt(0, rgba(self.tone, 50 + 30 * h))
        glow.setColorAt(1, rgba(self.tone, 0))
        p.fillPath(path, glow)
        p.setPen(glass_edge(rect, h, top=56, bottom=14))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rect, r, r)
        if self._kb_focus:
            focus_ring(p, rect, r)

        p.setPen(Qt.NoPen)
        p.setBrush(rgba(self.tone, 46 + 20 * h))
        p.drawEllipse(icon_c, ir, ir)
        tile_icon(p, self.icon, icon_c, ir, mix(self.tone, CREAM_HI, 0.15))
        if self.count:                             # the count sits on the icon, like the dock's badge
            t = str(self.count) if self.count < 10 else "9+"
            f_b = font(11, QFont.Bold)
            bw = max(18, QFontMetrics(f_b).horizontalAdvance(t) + 9)
            br = QRectF(icon_c.x() + ir * 0.2, icon_c.y() - ir - 6, bw, 18)
            p.setPen(QPen(mix(INK, CREAM, 0.1), 2))
            p.setBrush(self.tone)
            p.drawRoundedRect(br, 9, 9)
            p.setPen(INK)
            p.setFont(f_b)
            p.drawText(br, Qt.AlignCenter, t)

        x = rect.left() + (45 if narrow else 62)
        right = rect.right() - (8 if narrow else 14)
        f_cap = font(T_CAPTION - 1, QFont.DemiBold)
        p.setFont(f_cap)
        p.setPen(MUTED)
        cap_w = right - x
        p.drawText(QRectF(x, rect.top() + 7, max(0, cap_w), 18), Qt.AlignVCenter | Qt.AlignLeft,
                   QFontMetrics(f_cap).elidedText(self.caption, Qt.ElideRight, int(max(0, cap_w))))

        if self.icon == "flow":                    # two bars on one scale: what came in, what goes out
            top = max(self.ins, self.outs, 1.0)
            f_v = font(T_CAPTION, QFont.Bold)
            p.setFont(f_v)
            lw = max(QFontMetrics(f_v).horizontalAdvance(money_short(v)) for v in (self.ins, self.outs))
            bar_w = right - x - lw - 10
            for k, (v, color) in enumerate(((self.ins, OK_GREEN),
                                            (self.outs, DANGER if self.outs > self.ins else CREAM))):
                y = rect.top() + 27 + k * 16
                if bar_w > 10:
                    p.setPen(Qt.NoPen)
                    p.setBrush(rgba(CREAM, 16))
                    p.drawRoundedRect(QRectF(x, y + 4, bar_w, 6), 3, 3)
                    p.setBrush(color)
                    p.drawRoundedRect(QRectF(x, y + 4, max(6.0, bar_w * v / top * self._grow), 6), 3, 3)
                p.setPen(color)
                p.drawText(QRectF(right - lw - 2, y - 2, lw + 2, 18), Qt.AlignVCenter | Qt.AlignRight,
                           money_short(v))
            return

        if self.count:
            p.setPen(CREAM)
            text = money_short(self.value)        # sized on the final value, so it doesn't jump
        else:
            p.setPen(self.tone)
            text = self.empty
        size = 21
        while size > 14 and QFontMetrics(font(size, QFont.Bold)).horizontalAdvance(text) > right - x:
            size -= 1                              # shrink to fit rather than cut the number
        f_val = font(size, QFont.Bold)
        p.setFont(f_val)
        if self.count:
            text = money_short(self._shown)
        p.drawText(QRectF(x, rect.top() + 24, right - x, 30), Qt.AlignVCenter | Qt.AlignLeft,
                   QFontMetrics(f_val).elidedText(text, Qt.ElideRight, int(right - x)))


class MonthStrip(QWidget):
    """The month on one line: day 1 to the last day, the part already lived filled in, a pulsing dot on
    today, every bill (light) and income (green) still to come as a dot on its day, sized by the amount,
    and the stretch where the balance would be below zero in terracotta. Hover a dot to read it."""

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setFixedHeight(px(44))
        self.today = date.today()
        self.days = []                 # [(date, [Flow])] with something happening that day
        self.red = None                # (from, to) dates where the balance is below zero
        self.short_by = 0.0
        self.after, self.start = {}, 0.0
        self.end = 0.0
        self.month_end = self.today
        self._hover = None
        self._grow = 1.0
        self._pulse = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(900)
        self._anim.valueChanged.connect(lambda v: (setattr(self, "_grow", float(v)), self.update()))
        self._beat = QVariantAnimation(self)
        self._beat.setStartValue(0.0)
        self._beat.setEndValue(1.0)
        self._beat.setDuration(2400)
        self._beat.setLoopCount(-1)
        self._beat.valueChanged.connect(lambda v: (setattr(self, "_pulse", float(v)), self.update()))

    def set_data(self, ahead, today):
        self.today, self.month_end, self.end = today, ahead.month_end, ahead.end
        by_day = {}
        for f in ahead.flows:
            by_day.setdefault(f.when, []).append(f)
        self.days = sorted(by_day.items())
        self.red = None
        self.short_by = ahead.short_by
        if ahead.short_on:
            back = next((f.when for f in ahead.flows if f.when >= ahead.short_on and f.after >= 0), None)
            self.red = (ahead.short_on, back or ahead.month_end)
        # balance at the end of each day with movements, to colour the line ahead
        self.after = {d: fl[-1].after for d, fl in self.days}
        self.start = ahead.start
        self._grow = 1.0
        if ms(1):
            self._anim.start()
            if self._beat.state() != QAbstractAnimation.Running:
                self._beat.start()
        self.update()

    def hideEvent(self, e):
        self._beat.stop()
        super().hideEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        if ms(1) and self._beat.state() != QAbstractAnimation.Running:
            self._beat.start()

    # geometry
    def _end_block(self):
        f = font(T_BODY + 1, QFont.Bold)
        return max(QFontMetrics(f).horizontalAdvance(money_short(self.end)),
                   QFontMetrics(font(T_CAPTION - 2, QFont.DemiBold)).horizontalAdvance(tr("MONTH ENDS"))) + 4

    def _x(self, d):
        x0, x1 = 10.0, self.width() - self._end_block() - 26.0
        n = max(1, self.month_end.day - 1)
        return x0 + (x1 - x0) * (d.day - 1) / n

    def _radius(self, flows, biggest):
        v = max(abs(f.amount) for f in flows)
        return 3.5 + 4.5 * math.sqrt(v / biggest) if biggest else 4.0

    def mouseMoveEvent(self, e):
        x = e.position().x()
        best, dist = None, 12.0
        for d, flows in self.days:
            dd = abs(self._x(d) - x)
            if dd < dist:
                best, dist = d, dd
        if best != self._hover:
            self._hover = best
            self.update()
        if best is None:
            QToolTip.hideText()
            return
        flows = dict(self.days)[best]
        lines = [f"{best:%d/%m}"]
        for f in flows:
            sign = "+ " if f.kind == finance.INCOME_KIND else "− "
            lines.append(f"{f.name}  {sign}{money(abs(f.amount))}")
        lines.append(tr("balance after: {total}", total=money(flows[-1].after)))
        QToolTip.showText(e.globalPosition().toPoint(), "\n".join(lines), self)

    def leaveEvent(self, e):
        self._hover = None
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y = 17.0
        x0, x_today = self._x(self.today.replace(day=1)), self._x(self.today)
        x1 = self._x(self.month_end)
        g = self._grow

        # track, the part of the month already lived, and the red stretch
        p.setPen(Qt.NoPen)
        p.setBrush(rgba(CREAM, 18))
        p.drawRoundedRect(QRectF(x0 - 3, y - 3, x1 - x0 + 6, 6), 3, 3)
        lived = QLinearGradient(x0, 0, x_today, 0)
        lived.setColorAt(0, rgba(SAGE, 40))
        lived.setColorAt(1, rgba(SAGE, 190))
        p.setBrush(lived)
        p.drawRoundedRect(QRectF(x0 - 3, y - 3, (x_today - x0) * g + 6, 6), 3, 3)
        # ahead of today the line is terracotta on the days the balance would be below zero
        bal, d0 = self.start, self.today
        stops = [d for d, _fl in self.days if d > self.today] + [self.month_end]
        if self.today in self.after:
            bal = self.after[self.today]
        for d1 in stops:
            if bal < 0:
                a, b = self._x(d0), self._x(d1)
                p.setBrush(rgba(DANGER, 220))
                p.drawRoundedRect(QRectF(a - 1, y - 4, max(8.0, (b - a) * g + 2), 8), 4, 4)
            bal = self.after.get(d1, bal)
            d0 = d1

        # today: a dot that breathes
        halo = 9 + 7 * self._pulse
        p.setBrush(rgba(CREAM, 70 * (1 - self._pulse)))
        p.drawEllipse(QPointF(x_today, y), halo, halo)
        p.setBrush(CREAM)
        p.drawEllipse(QPointF(x_today, y), 5.5, 5.5)

        # what's still to come: a dot per day on the line, sized by the amount (bills light, terracotta
        # when late; income green). Today's sit beside the today dot; a bill and an income on the
        # same day sit side by side.
        biggest = max((abs(f.amount) for _d, fl in self.days for f in fl), default=0)
        for k, (d, flows) in enumerate(self.days):
            appear = max(0.0, min(1.0, g * 1.6 - k * 0.08))
            if appear <= 0:
                continue
            x = self._x(d)
            bills = [f for f in flows if f.kind != finance.INCOME_KIND]
            ins = [f for f in flows if f.kind == finance.INCOME_KIND]
            on = d == self._hover
            sinks = any(f.late for f in bills) or (bills and flows[-1].after < 0)   # late, or into the red
            for group, side, color in ((bills, -1, DANGER if sinks else CREAM), (ins, 1, OK_GREEN)):
                if not group:
                    continue
                rad = self._radius(group, biggest) * appear * (1.25 if on else 1.0)
                if d == self.today:
                    cx = x + side * (6.5 + rad)
                elif bills and ins:
                    cx = x + side * rad * 0.7
                else:
                    cx = x
                p.setPen(QPen(rgba(INK, 230), 2))
                p.setBrush(color)
                p.drawEllipse(QPointF(cx, y), rad, rad)

        # labels under the line: 1, today, the last day, and how short it gets where it turns red
        f_d = font(T_CAPTION - 1, QFont.DemiBold)
        fm = QFontMetrics(f_d)
        p.setFont(f_d)
        ly = y + 11
        tw = fm.horizontalAdvance(tr("today {day}", day=self.today.day)) + 4
        taken = [(x_today - tw / 2, x_today + tw / 2)]
        p.setPen(CREAM)
        p.drawText(QRectF(x_today - tw / 2, ly, tw, 16), Qt.AlignCenter, tr("today {day}", day=self.today.day))
        if self.red:
            t = tr("{date}: {total}", date=f"{self.red[0]:%d/%m}", total=money_short(-self.short_by))
            w = fm.horizontalAdvance(t) + 4
            x = max(self._x(self.red[0]) - w / 2, taken[0][1] + 8)
            p.setPen(DANGER)
            p.drawText(QRectF(x, ly, w, 16), Qt.AlignCenter, t)
            taken.append((x, x + w))
        for d in (self.today.replace(day=1), self.month_end):
            t = str(d.day)
            w = fm.horizontalAdvance(t) + 4
            a = self._x(d) - w / 2
            if any(a < hi + 6 and a + w > lo - 6 for lo, hi in taken):
                continue
            p.setPen(MUTED)
            p.drawText(QRectF(a, ly, w, 16), Qt.AlignCenter, t)

        # where the month ends
        bw = self._end_block()
        bx = self.width() - bw - 2
        p.setPen(MUTED)
        p.setFont(font(T_CAPTION - 2, QFont.DemiBold))
        p.drawText(QRectF(bx, 0, bw, 14), Qt.AlignRight | Qt.AlignVCenter, tr("MONTH ENDS"))
        p.setPen(DANGER if self.end < 0 else OK_GREEN)
        p.setFont(font(T_BODY + 1, QFont.Bold))
        p.drawText(QRectF(bx, 13, bw, 24), Qt.AlignRight | Qt.AlignVCenter, money_short(self.end))


class TodayCard(GlassCard):
    """Today at a glance, with as few words as possible: the date in handwriting and one headline,
    three tiles (overdue, due in the next 7 days, in × out this month) and the month on one line.
    The brief's full sentences are in the headline's tooltip."""
    show_bills = Signal(str)          # a bill status to filter by
    show_income = Signal()

    def __init__(self):
        super().__init__()
        col = QVBoxLayout(self)
        col.setContentsMargins(px(24), 8, px(24), 10)
        col.setSpacing(4)
        self.date = hand_label("", 30)
        col.addWidget(self.date)
        self.headline = QLabel("")
        self.headline.setFont(font(T_TITLE - 2, QFont.Bold))
        self.headline.setWordWrap(True)
        col.addWidget(self.headline)
        col.addSpacing(4)
        tiles = QHBoxLayout()
        tiles.setSpacing(10)
        self.t_over = StatTile(tr("OVERDUE"), "alert")
        self.t_week = StatTile(tr("NEXT 7 DAYS"), "clock")
        self.t_flow = StatTile(tr("IN × OUT"), "flow")
        self.t_over.clicked.connect(lambda: self.show_bills.emit(finance.OVERDUE))
        self.t_week.clicked.connect(lambda: self.show_bills.emit(finance.DUE_SOON))
        self.t_flow.clicked.connect(self.show_income.emit)
        for t in (self.t_over, self.t_week, self.t_flow):
            tiles.addWidget(t, 1)
        col.addLayout(tiles)
        col.addSpacing(8)
        self.strip = MonthStrip()
        col.addWidget(self.strip)

    def set(self, b, s, month_out, ahead, today):
        self.date.setText(b.date_label)
        self.headline.setText(b.headline)
        self.headline.setStyleSheet(f"color: {(CREAM if b.mood in ('good', 'info') else MOOD_COLOR[b.mood]).name()};")
        self.headline.setToolTip("\n".join("·  " + t for t, _tone in b.lines))
        over = [t for t, tone in b.lines if tone == "bad"]
        self.t_over.set_money(s.overdue_total, s.overdue_count, DANGER if s.overdue_count else OK_GREEN,
                              tr("None"), "alert" if s.overdue_count else "check",
                              over[0] if s.overdue_count and over else tr("Nothing overdue"))
        self.t_week.set_money(s.due_soon_total, s.due_soon_count, AMBER if s.due_soon_count else OK_GREEN,
                              tr("None"), "clock",
                              trn("{n} bill due in the next 7 days · {total}",
                                  "{n} bills due in the next 7 days · {total}", s.due_soon_count,
                                  total=money(s.due_soon_total)) if s.due_soon_count
                              else tr("Nothing due in the next 7 days"))
        self.t_flow.set_flow(s.month_income, month_out,
                             tr("This month: {inc} in, {out} in bills", inc=money(s.month_income),
                                out=money(month_out)))
        self.strip.set_data(ahead, today)


class MoneyCard(GlassCard):
    """The two numbers that answer "how am I doing?": the net balance and what can be spent per day
    without going below zero at any point this month."""

    def __init__(self, mode="personal"):
        super().__init__()
        col = QVBoxLayout(self)
        col.setContentsMargins(px(28), 14, px(22), 16)
        col.setSpacing(10)
        self.m_bal = Metric(tr("NET BALANCE"))
        self.m_bal.setToolTip(tr("What you have today: starting balance + income received − bills paid"))
        self.m_day = Metric(tr("SAFE TO SPEND PER DAY") if mode == "personal" else tr("DAILY HEADROOM"))
        top = QHBoxLayout()
        top.addWidget(self.m_bal, 1)
        self.btn_xlsx = GlassButton("XLSX  ↓", height=34, px=13, hpad=14)
        self.btn_xlsx.setToolTip(tr("Export report XLSX"))
        top.addWidget(self.btn_xlsx, 0, Qt.AlignTop)
        col.addLayout(top)
        col.addWidget(self.m_day)
        col.addStretch()
        # set once, so it sits quietly under the number it feeds
        foot = QHBoxLayout()
        foot.setSpacing(8)
        foot.addWidget(muted(tr("Starting balance") + "  R$", T_CAPTION + 1, MUTED))
        self.f_open = line_edit("0,00", px(112))
        self.f_open.setObjectName("compact")
        self.f_open.setFixedHeight(38)
        self.f_open.setToolTip(tr("What you had before you began tracking · Enter saves"))
        foot.addWidget(self.f_open)
        foot.addStretch()
        col.addLayout(foot)

    def set(self, b):
        self.m_bal.set_money(b.balance, "", DANGER if b.balance < 0 else CREAM)
        if b.projected < 0:
            self.m_day.set_money(0, tr("short by {total} this month", total=money(-b.projected)), DANGER)
        elif b.short_on:
            self.m_day.set_money(0, tr("money runs short on {date}", date=f"{b.short_on:%d/%m}"), DANGER)
        else:
            self.m_day.set_money(b.safe_per_day,
                                 trn("for the {n} day left this month", "for the {n} days left this month",
                                     b.days_left), OK_GREEN)


def month_word(m):
    """Month name as it sits inside a sentence: 'dezembro' in Portuguese, 'December' in English."""
    name = i18n.month_name(m)
    return name.lower() if i18n.lang() == "pt" else name


def month_short(m):
    """'nov' / 'Nov'."""
    return month_word(m)[:3]


class CategoryRow(HoverMixin, QAbstractButton):
    """One bill category this month: what it costs, and a bar measured against a tick. The tick is
    last month's amount, or the monthly limit once one is set (then the bar turns amber near it and
    terracotta past it). Click to set or change the limit."""

    def __init__(self, item, label, color, prev, editable=True):
        super().__init__()
        self.item, self.label, self.color, self.prev = item, label, color, prev
        self.editable = editable
        self.setFixedHeight(px(42))
        self.setCursor(Qt.PointingHandCursor if editable else Qt.ArrowCursor)
        self.setFocusPolicy(Qt.StrongFocus if editable else Qt.NoFocus)
        self._init_hover()
        self._grow = 1.0
        if ms(1):
            self._grow = 0.0
            self._anim = QVariantAnimation(self)
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.setDuration(700)
            self._anim.setEasingCurve(QEasingCurve.OutCubic)
            self._anim.valueChanged.connect(lambda v: (setattr(self, "_grow", float(v)), self.update()))
            QTimer.singleShot(120, self._anim.start)
        it = item
        if it.limit:
            tip = tr("{cat}: {total} of a {limit} limit this month · click to change it",
                     cat=label, total=money(it.month), limit=money(it.limit))
        elif editable:
            tip = tr("{cat}: {total} this month, {last} in {month} · click to set a monthly limit",
                     cat=label, total=money(it.month), last=money(it.last), month=prev)
        else:
            tip = tr("{cat}: {total} this month, {last} in {month}", cat=label, total=money(it.month),
                     last=money(it.last), month=prev)
        self.setToolTip(tip)

    def enterEvent(self, e):
        if self.editable:
            super().enterEvent(e)

    def _delta(self):
        """(text, colour) on the right of the bar."""
        it = self.item
        if it.limit:
            if it.month > it.limit:
                return tr("{total} over the limit", total=money(it.month - it.limit)), DANGER
            return tr("{total} left", total=money(it.limit - it.month)), \
                AMBER if it.month >= 0.85 * it.limit else SOFT
        if it.last <= 0:
            return tr("new this month"), MUTED
        pct = round(100 * (it.month - it.last) / it.last)
        if abs(pct) < 3:
            return tr("same as {month}", month=self.prev), MUTED
        if pct > 0:
            return tr("▲ {pct}% vs {month}", pct=pct, month=self.prev), AMBER if pct >= 15 else SOFT
        return tr("▼ {pct}% vs {month}", pct=-pct, month=self.prev), OK_GREEN

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        it, h = self.item, self._hover
        rect = QRectF(self.rect()).adjusted(0, 1, 0, -1)
        if h > 0.01:
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(CREAM, 13 * h))
            p.drawRoundedRect(rect, 14, 14)
        if self._kb_focus:
            focus_ring(p, rect, 14)
        x0, x1 = rect.left() + 12, rect.right() - 12
        top = rect.top() + 2

        # line 1: dot, name, amount (and the limit)
        f_name, f_amt, f_small = font(15, QFont.DemiBold), font(15, QFont.DemiBold), font(T_CAPTION, QFont.Medium)
        p.setPen(Qt.NoPen)
        p.setBrush(self.color)
        p.drawEllipse(QPointF(x0 + 5, top + 11), 5, 5)
        right = x1
        if it.limit:
            lim = tr("of {total}", total=money(it.limit))
            lw = QFontMetrics(f_small).horizontalAdvance(lim)
            p.setPen(MUTED)
            p.setFont(f_small)
            p.drawText(QRectF(right - lw, top, lw + 1, 22), Qt.AlignVCenter | Qt.AlignRight, lim)
            right -= lw + 7
        amt = money(it.month)
        aw = QFontMetrics(f_amt).horizontalAdvance(amt)
        p.setPen(CREAM)
        p.setFont(f_amt)
        p.drawText(QRectF(right - aw - 1, top, aw + 2, 22), Qt.AlignVCenter | Qt.AlignRight, amt)
        name_w = right - aw - 14 - (x0 + 20)
        p.setPen(mix(SOFT, CREAM, 0.6 + 0.4 * h))
        p.setFont(f_name)
        p.drawText(QRectF(x0 + 20, top, max(0, name_w), 22), Qt.AlignVCenter | Qt.AlignLeft,
                   QFontMetrics(f_name).elidedText(self.label, Qt.ElideRight, int(max(0, name_w))))

        # line 2: the bar against its tick, and what it means on the right
        text, tone = self._delta()
        f_delta = font(T_CAPTION, QFont.DemiBold)
        dw = QFontMetrics(f_delta).horizontalAdvance(text)
        p.setPen(tone)
        p.setFont(f_delta)
        y2 = top + 22
        p.drawText(QRectF(x1 - dw - 1, y2 - 2, dw + 2, 18), Qt.AlignVCenter | Qt.AlignRight, text)
        tl, tr_ = x0 + 20, x1 - dw - 16
        if tr_ - tl < 30:
            return
        ref = it.limit or it.last
        scale = max(it.month, ref) * 1.1 or 1.0
        track = QRectF(tl, y2 + 4, tr_ - tl, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(rgba(CREAM, 18))
        p.drawRoundedRect(track, 3, 3)
        fill = self.color
        if it.limit:
            fill = DANGER if it.month > it.limit else AMBER if it.month >= 0.85 * it.limit else self.color
        w = track.width() * it.month / scale * self._grow
        if w > 0:
            p.setBrush(fill)
            p.drawRoundedRect(QRectF(track.left(), track.top(), max(6.0, w), track.height()), 3, 3)
        if ref > 0:
            x = track.left() + track.width() * ref / scale
            p.setBrush(rgba(CREAM, 235 if it.limit else 150))
            p.drawRoundedRect(QRectF(x - 1.25, track.top() - 4, 2.5, track.height() + 8), 1.2, 1.2)


class LimitPanel(SidePanel):
    """A small sheet under a category: its monthly limit. Same overlay as every other panel
    (Esc or a click outside closes it), but it opens next to what was clicked."""
    saved = Signal()
    W = px(400)
    H = px(238)
    _anchor = QRectF()

    def __init__(self, parent, notify):
        super().__init__(parent)
        self.notify = notify
        self.ledger = self.item = None
        self.label = ""
        lay = QVBoxLayout(self.sheet)
        lay.setContentsMargins(px(26), 16, px(26), 20)
        lay.setSpacing(6)
        self.title = hand_label("", 30)
        lay.addWidget(self.title)
        self.hint = muted("", T_CAPTION, SOFT)
        self.hint.setWordWrap(True)
        lay.addWidget(self.hint)
        lay.addSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(muted("R$", T_BODY, SOFT))
        self.f = line_edit("0,00")
        self.f.returnPressed.connect(self.save)
        self.f.setToolTip(tr("Enter saves · empty removes the limit"))
        row.addWidget(self.f, 1)
        lay.addLayout(row)
        lay.addStretch()
        btns = QHBoxLayout()
        self.btn_clear = GlassButton(tr("Remove limit"), height=46, px=15, hpad=20)
        self.btn_clear.clicked.connect(lambda: self._store(0.0))
        btns.addWidget(self.btn_clear)
        btns.addStretch()
        self.btn_save = GlassButton(tr("Save"), kind="primary", height=46, px=15, hpad=28)
        self.btn_save.clicked.connect(self.save)
        btns.addWidget(self.btn_save)
        lay.addLayout(btns)

    def open_for(self, ledger, item, label, prev, anchor):
        self.ledger, self.item, self.label = ledger, item, label
        self.title.setText(tr("Monthly limit · {cat}", cat=label))
        self.hint.setText(tr("{total} so far this month, {last} in {month}.", total=money(item.month),
                             last=money(item.last), month=prev) + " " +
                          tr("The bar turns amber near the limit and terracotta past it."))
        self.f.setText(core.fmt_money(item.limit) if item.limit else "")
        self.btn_clear.setVisible(item.limit > 0)
        self._anchor = QRectF(anchor)
        self.show_panel()
        self.f.setFocus(Qt.OtherFocusReason)
        self.f.selectAll()

    def _sheet_rect(self, fade):
        m, a = 18, self._anchor
        x = min(max(m, a.left()), self.width() - self.W - m)
        y = a.bottom() + 6
        if y + self.H > self.height() - m:
            y = a.top() - self.H - 6
        y = max(m, y) + (1 - fade) * 16
        return QRect(int(x), int(y), self.W, self.H)

    def close_panel(self):
        self.parentWidget().setFocus(Qt.OtherFocusReason)     # no stray keyboard ring once it's gone
        super().close_panel()

    def save(self):
        try:
            v = core.parse_money(self.f.text()) or 0.0
        except ValueError:
            return self.notify(tr("Type a value like 2.500,00"), error=True)
        self._store(v)

    def _store(self, v):
        self.ledger.set_limit(self.item.category, v)
        self.notify(tr("Limit for {cat}: {total} a month", cat=self.label, total=money(v)) if v > 0
                    else tr("Limit for {cat} removed", cat=self.label))
        self.close_panel()
        self.saved.emit()


def when_text(b, today=None):
    """Short, human due text for a bill: 'Paid 03/12', 'Today', 'In 3 days', '2 days late'."""
    today = today or date.today()
    if b.paid_on:
        return tr("Paid {date}", date=f"{b.paid_on:%d/%m}")
    if not b.due:
        return tr("No date")
    d = (b.due - today).days
    if d == 0:
        return tr("Today")
    if d == 1:
        return tr("Tomorrow")
    if d < 0:
        return trn("{n} day late", "{n} days late", -d)
    if d <= 14:
        return tr("In {n} days", n=d)
    return tr("Due {date}", date=f"{b.due:%d/%m}")


class Sparkle(QWidget):
    """The suggestion's mark: a four-point star in a soft sage disc. Pulses while the model thinks."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(px(40), px(40))
        self.busy = False
        self._t = QVariantAnimation(self)
        self._t.setStartValue(0.0)
        self._t.setEndValue(1.0)
        self._t.setDuration(1400)
        self._t.setLoopCount(-1)
        self._t.valueChanged.connect(self.update)

    def set_busy(self, on):
        self.busy = on
        if on and ms(1400):
            self._t.start()
        else:
            self._t.stop()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        pulse = math.sin(self._t.currentValue() * math.pi) if self.busy else 0
        p.setPen(Qt.NoPen)
        p.setBrush(rgba(SAGE, 40 + 40 * pulse))
        p.drawEllipse(r)
        c, k = r.center(), r.width() * (0.26 + 0.04 * pulse)
        path = QPainterPath()
        path.moveTo(c.x(), c.y() - k)
        for dx, dy in ((0.22, -0.22), (1, 0), (0.22, 0.22), (0, 1), (-0.22, 0.22), (-1, 0), (-0.22, -0.22)):
            path.lineTo(c.x() + dx * k, c.y() + dy * k)
        path.closeSubpath()
        p.setBrush(CREAM_HI)
        p.drawPath(path)


class TipCard(GlassCard):
    """Today's one suggestion (from 1.7.0). Written by the configured AI model once a day, in the app's
    language, or by Synvox's own rules when there is no model or it can't answer."""
    setup_ai = Signal()

    def __init__(self):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(px(22), 12, px(22), 12)
        row.setSpacing(px(16))
        self.mark = Sparkle()
        row.addWidget(self.mark, 0, Qt.AlignVCenter)
        col = QVBoxLayout()
        col.setSpacing(2)
        cap = caption(tr("TODAY'S SUGGESTION"))
        cap.setStyleSheet(cap.styleSheet().replace("padding-left: 6px;", ""))
        col.addWidget(cap)
        self.text = QLabel("")
        self.text.setWordWrap(True)
        self.text.setFont(font(T_BODY + 1, QFont.Medium))
        self.text.setStyleSheet(f"color: {CREAM_HI.name()};")
        self.text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        col.addWidget(self.text)
        self.source = muted("", T_CAPTION, SOFT)
        col.addWidget(self.source)
        row.addLayout(col, 1)
        self.btn_ai = GlassButton(tr("Use an AI model"), height=38, px=14, hpad=18)
        self.btn_ai.setToolTip(tr("Let your AI reader (NVIDIA, OpenRouter, Ollama…) write one suggestion a "
                                  "day. It only sees totals and categories: no names, no documents."))
        self.btn_ai.clicked.connect(self.setup_ai.emit)
        row.addWidget(self.btn_ai, 0, Qt.AlignVCenter)

    def show_tip(self, text, source, ai_ready, note=""):
        self.mark.set_busy(False)
        self.text.setText(text)
        if source == daily_tip.LOCAL:
            self.source.setText(tr("Synvox tip · updates as your numbers change"))
        else:
            self.source.setText(tr("By {model} · a new one tomorrow", model=source))
        self.source.setToolTip(note)
        self.btn_ai.setVisible(not ai_ready)

    def show_loading(self, text):
        self.text.setText(text)
        self.source.setText(tr("Asking your AI model for today's suggestion…"))
        self.btn_ai.hide()
        self.mark.set_busy(True)


class OverviewPage(QWidget):
    """Net balance: today in words (the brief and the two numbers that matter), then what the rest
    of the month does to that balance, item by item, and where the month's money goes compared
    with last month, with optional limits per category."""
    changed = Signal()
    go_bills = Signal()
    go_income = Signal()
    show_bills = Signal(str)          # open Bills filtered by this status
    setup_ai = Signal()               # the suggestion's "Use an AI model" button
    _tip_done = Signal(str, str, str)          # day, text, model
    _tip_failed = Signal(str)                  # why
    AHEAD_ROWS = 7              # rows of the month ahead before the rest folds into one line
    CATEGORY_ROWS = 5

    def __init__(self, ledger, mode, notify, ai_settings=None):
        super().__init__()
        self.ledger, self.mode, self.notify = ledger, mode, notify
        self.ai_settings = ai_settings or (lambda: None)
        self._ai_tried = False
        self._inflight = False
        self._ai_note = ""
        self._tip_done.connect(self._on_tip)
        self._tip_failed.connect(self._on_tip_failed)
        self._limit_panel = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        body.setObjectName("overviewBody")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.setSpacing(16)
        scroll = QScrollArea()
        scroll.setWidget(body)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea, QWidget#overviewBody { background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)
        outer.addWidget(scroll)

        # two columns: today in words over the rest of the month (what happens, in order) |
        # the two numbers over where the month goes
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(16)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        self.today = TodayCard()
        self.today.show_bills.connect(self.show_bills.emit)
        self.today.show_income.connect(self.go_income.emit)
        self.money_card = MoneyCard(mode)
        grid.addWidget(self.today, 0, 0)
        grid.addWidget(self.money_card, 0, 1)
        # today's one suggestion, across both columns (from 1.7.0)
        self.tip = TipCard()
        self.tip.setup_ai.connect(self.setup_ai.emit)
        grid.addWidget(self.tip, 1, 0, 1, 2)
        al = QVBoxLayout()
        al.setSpacing(4)
        ah = QHBoxLayout()
        self.ahead_title = hand_label("", 32)
        self.ahead_title.setToolTip(tr("Every bill still to pay and every income still to come this month, "
                                       "in order, with your balance after each one"))
        ah.addWidget(self.ahead_title)
        ah.addStretch()
        self.ahead_flag = QLabel("")
        self.ahead_flag.setFont(font(T_CAPTION + 1, QFont.DemiBold))
        ah.addWidget(self.ahead_flag, 0, Qt.AlignVCenter)
        al.addLayout(ah)
        al.addSpacing(4)
        self.ahead = QGridLayout()
        self.ahead.setHorizontalSpacing(14)
        self.ahead.setVerticalSpacing(5)
        self.ahead.setColumnStretch(2, 1)
        al.addLayout(self.ahead)
        al.addStretch()
        self.ahead_card = card(al, (px(26), 12, px(26), 16))
        grid.addWidget(self.ahead_card, 2, 0)

        cl = QVBoxLayout()
        cl.setSpacing(0)
        ch = QHBoxLayout()
        self.cat_title = hand_label("", 32)
        self.cat_title.setToolTip(tr("This month's bills by category: paid this month, due this "
                                     "month, or overdue"))
        ch.addWidget(self.cat_title)
        ch.addStretch()
        self.btn_tidy = GlassButton("", height=38, px=14, hpad=18)
        self.btn_tidy.setToolTip(tr("Files entries sitting in Other by their name: what you chose "
                                    "before for that name, or the built-in rules (Enel → Utilities…)"))
        self.btn_tidy.clicked.connect(self.tidy)
        ch.addWidget(self.btn_tidy, 0, Qt.AlignVCenter)
        cl.addLayout(ch)
        self.cat_sub = muted("", T_CAPTION, MUTED)
        self.cat_sub.setWordWrap(True)
        cl.addWidget(self.cat_sub)
        cl.addSpacing(6)
        self.cats = QVBoxLayout()
        self.cats.setSpacing(2)
        cl.addLayout(self.cats)
        cl.addStretch()
        self.cat_card = card(cl, (px(18), 12, px(18), 12))
        grid.addWidget(self.cat_card, 2, 1)
        grid.setRowStretch(2, 1)
        lay.addLayout(grid, 1)

        self.f_open = self.money_card.f_open
        self.f_open.returnPressed.connect(self.save_opening)
        self.f_open.editingFinished.connect(self._opening_left)
        self.btn_xlsx = self.money_card.btn_xlsx
        self.refresh()

    def entrance(self):
        return [self.today, self.money_card, self.tip, self.ahead_card, self.cat_card]

    def _opening_left(self):
        """Leaving the field saves it too, but only when the value changed."""
        try:
            v = core.parse_money(self.f_open.text()) or 0.0
        except ValueError:
            return
        if abs(v - self.ledger.opening_balance) >= 0.005:
            self.save_opening()

    def save_opening(self):
        try:
            v = core.parse_money(self.f_open.text()) or 0.0
        except ValueError:
            return self.notify(tr("Type a value like 2.500,00"), error=True)
        self.ledger.opening_balance = v
        self.notify(tr("Starting balance set to {total}", total=money(v)))
        self.refresh()
        self.changed.emit()

    def tidy(self):
        n = self.ledger.apply_tidy()
        self.notify(trn("Sorted {n} entry into categories", "Sorted {n} entries into categories", n) if n
                    else tr("Nothing to sort"))
        self.refresh()
        self.changed.emit()

    @staticmethod
    def _clear(layout):
        while layout.count():
            w = layout.takeAt(0).widget()
            if w:
                w.hide()                  # deleteLater waits for the event loop: don't paint it meanwhile
                w.deleteLater()

    def refresh(self):
        today = date.today()
        b = self.ledger.daily_brief(today)
        ahead = self.ledger.month_ahead(today)
        month_out = sum(v for _c, v in self.ledger.spending_by_category(today))
        self.today.set(b, self.ledger.summary(today), month_out, ahead, today)
        self.money_card.set(b)
        self._load_tip()
        self.btn_tidy.setText(tr("✦  Sort {n} from Other", n=b.untidy))
        self.btn_tidy.setVisible(b.untidy > 0)
        self.f_open.setText(core.fmt_money(self.ledger.opening_balance))
        self._fill_ahead(ahead, today)
        self._fill_categories(today)

    # ---------- today's suggestion ----------
    def _ai(self):
        st = self.ai_settings()
        return st if (st is not None and st.enabled and st.ready()[0]) else None

    def ai_changed(self):
        """Settings were saved: a newly configured model (or language) may write today's suggestion."""
        self._ai_tried = False
        self._ai_note = ""
        self._load_tip()

    def _load_tip(self):
        today = date.today()
        st = self._ai()
        tip = daily_tip.cached(self.mode, today)
        if tip and tip.source != daily_tip.LOCAL:        # the model already spoke today
            return self.tip.show_tip(tip.text, tip.source, True)
        local = daily_tip.local_tip(self.ledger, today)
        if self._inflight:                               # the model is still writing it
            return self.tip.show_loading(local)
        if st is None or self._ai_tried:
            return self.tip.show_tip(local, daily_tip.LOCAL, st is not None, self._ai_note)
        self._ai_tried = True
        self._inflight = True
        self.tip.show_loading(local)
        facts, model = daily_tip.facts(self.ledger, today), st.short_model()
        language = daily_tip.LANGUAGE[i18n.lang()]
        day = today.isoformat()

        def work():
            try:
                self._tip_done.emit(day, daily_tip.ask_model(facts, st, language), model)
            except Exception as err:                     # network, key, model: keep the local tip
                self._tip_failed.emit(str(err))
        threading.Thread(target=work, daemon=True).start()

    def _on_tip(self, day, text, model):
        self._inflight = False
        daily_tip.save(self.mode, daily_tip.Tip(day, text, model))
        self.tip.show_tip(text, model, True)

    def _on_tip_failed(self, why):
        self._inflight = False
        self._ai_note = tr("The AI model couldn't answer ({why}). Showing Synvox's own tip.", why=why)
        self.tip.show_tip(daily_tip.local_tip(self.ledger), daily_tip.LOCAL, True, self._ai_note)

    # ---------- the rest of the month ----------
    def _cell(self, text, px_=T_BODY, weight=QFont.Medium, color=CREAM, right=False, elide=False, tip=""):
        l = ElideLabel(text) if elide else QLabel(text)
        l.setFont(font(px_, weight))
        l.setStyleSheet(f"color: {color.name()};")
        if right:
            l.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        if tip:
            l.setToolTip(tip)
        return l

    def _ahead_row(self, r, when, dot, name, amount, after, *, when_color=SOFT, amount_color=CREAM,
                   after_color=SOFT, bold=False, tip=""):
        g = self.ahead
        g.addWidget(self._cell(when, T_CAPTION + 1, QFont.DemiBold, when_color, tip=tip), r, 0)
        if dot:
            d = QLabel(dot[0])
            d.setFont(font(T_CAPTION))
            d.setStyleSheet(f"color: {dot[1].name()};")
            d.setToolTip(tip)
            g.addWidget(d, r, 1)
        g.addWidget(self._cell(name, T_BODY, QFont.DemiBold if bold else QFont.Medium,
                               CREAM if bold or dot else SOFT, elide=True, tip=tip), r, 2)
        g.addWidget(self._cell(amount, T_BODY, QFont.DemiBold, amount_color, right=True, tip=tip), r, 3)
        g.addWidget(self._cell(after, T_BODY, QFont.Bold if bold else QFont.DemiBold, after_color,
                               right=True, tip=tip), r, 4)

    def _fill_ahead(self, a, today):
        self._clear(self.ahead)
        self.ahead_title.setText(tr("Rest of {month}", month=month_word(today.month)))
        if a.short_on:
            self.ahead_flag.setText(tr("⚠  Short on {date}", date=f"{a.short_on:%d/%m}"))
            self.ahead_flag.setStyleSheet(f"color: {DANGER.name()};")
        elif a.end < 0:
            self.ahead_flag.setText(tr("⚠  Ends short"))
            self.ahead_flag.setStyleSheet(f"color: {DANGER.name()};")
        else:
            self.ahead_flag.setText(tr("✓  Everything covered"))
            self.ahead_flag.setStyleSheet(f"color: {OK_GREEN.name()};")

        g, r = self.ahead, 0
        for c, text in ((0, tr("DATE")), (3, tr("AMOUNT")), (4, tr("BALANCE AFTER"))):
            l = caption(text)
            if c:
                l.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            g.addWidget(l, r, c)
        r += 1
        self._ahead_row(r, tr("Now"), None, tr("Net balance"), "", money(a.start),
                        after_color=DANGER if a.start < 0 else CREAM,
                        tip=tr("What you have today: starting balance + income received − bills paid"))
        r += 1

        flows = a.flows
        shown = flows if len(flows) <= self.AHEAD_ROWS else flows[:self.AHEAD_ROWS - 1]
        for f in shown:
            income = f.kind == finance.INCOME_KIND
            when = f"{f.due:%d/%m}" if f.due else "—"
            if income:
                dot = ("○" if f.expected else "●", OK_GREEN)
                tip = tr("Recurring: came on day {day} last time", day=f.due.day) if f.expected \
                    else tr("Income dated {date}", date=core.fmt_date(f.due))
                if f.expected:
                    when = "≈ " + when
            else:
                st = finance.OVERDUE if f.late else finance.DUE_SOON \
                    if f.due and (f.due - today).days <= finance.DUE_SOON_DAYS else finance.OPEN
                dot = ("●", STATUS_COLOR[st])
                tip = (trn("{n} day late", "{n} days late", (today - f.due).days) if f.late
                       else tr("No due date: counted today") if not f.due
                       else tr("due {date}", date=core.fmt_date(f.due)))
            self._ahead_row(r, when, dot, f.name,
                            ("+ " if income else "− ") + money(abs(f.amount)), money(f.after),
                            when_color=DANGER if f.late else SOFT,
                            amount_color=OK_GREEN if income else CREAM,
                            after_color=DANGER if f.after < 0 else SOFT, tip=f"{f.name} · {tip}")
            r += 1
        rest = flows[len(shown):]
        if rest:
            net = sum(f.amount for f in rest)
            self._ahead_row(r, f"{rest[0].when:%d/%m}–{rest[-1].when:%d/%m}", ("⋯", MUTED),
                            trn("{n} more", "{n} more", len(rest)),
                            ("+ " if net >= 0 else "− ") + money(abs(net)), money(rest[-1].after),
                            amount_color=SOFT, after_color=DANGER if rest[-1].after < 0 else SOFT,
                            tip=", ".join(f.name for f in rest[:8]) + ("…" if len(rest) > 8 else ""))
            r += 1
        if not flows:
            l = muted(tr("Nothing left to pay or to receive this month."), T_BODY)
            l.setWordWrap(True)
            g.addWidget(l, r, 0, 1, 5)
            r += 1
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {css(CREAM, 0.12)};")
        g.addWidget(line, r, 0, 1, 5)
        r += 1
        self._ahead_row(r, f"{a.month_end:%d/%m}", None, tr("Month ends"), "", money(a.end),
                        when_color=CREAM, after_color=DANGER if a.end < 0 else OK_GREEN, bold=True,
                        tip=tr("Your balance once every bill due this month is paid and the income "
                               "still expected has come in"))

    # ---------- where the month goes ----------
    def _fill_categories(self, today):
        self._clear(self.cats)
        prev = (today.replace(day=1) - timedelta(days=1)).month
        self.cat_title.setText(tr("Where {month} goes", month=month_word(today.month)))
        self.cat_sub.setText(tr("Against {month} · click one to set a limit", month=month_word(prev)))
        items = [i for i in self.ledger.category_months(today) if i.month > 0 or i.limit > 0 or i.last > 0]
        if not items:
            l = muted(tr("This month's bills show up here,\nsorted by category."), T_BODY)
            l.setWordWrap(True)
            self.cats.addWidget(l)
            return
        if len(items) > self.CATEGORY_ROWS:
            rest = items[self.CATEGORY_ROWS - 1:]
            items = items[:self.CATEGORY_ROWS - 1] + [finance.CategoryMonth(
                "Everything else", sum(i.month for i in rest), sum(i.last for i in rest), 0.0)]
        short = month_short(prev)
        for it in items:
            other = it.category == "Everything else"
            row = CategoryRow(it, tr(it.category), DIM_GREY if other else category_color(self.mode, it.category),
                              short, editable=not other)
            if not other:
                row.clicked.connect(lambda _=False, w=row: self._edit_limit(w))
            self.cats.addWidget(row)

    def _edit_limit(self, row):
        win = self.window()
        if self._limit_panel is None:
            self._limit_panel = LimitPanel(win, self.notify)
            self._limit_panel.saved.connect(lambda: (self.refresh(), self.changed.emit()))
            self.destroyed.connect(self._limit_panel.deleteLater)
        top_left = row.mapTo(win, row.rect().topLeft())
        self._limit_panel.open_for(self.ledger, row.item, row.label, month_word(
            (date.today().replace(day=1) - timedelta(days=1)).month),
            QRectF(top_left.x(), top_left.y(), row.width(), row.height()))
