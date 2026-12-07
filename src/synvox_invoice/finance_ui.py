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
import time
from datetime import date, timedelta

from PySide6.QtCore import (QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QUrl,
                            QVariantAnimation, Signal)
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QKeySequence,
                           QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QShortcut)
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QButtonGroup, QComboBox,
                               QFileDialog, QFrame, QGraphicsOpacityEffect, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu, QScrollArea,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import core, finance
from .app import (GlassButton, GlassCard, HoverMixin, RowDelegate, SidePanel, Switch, glass_edge,
                  glass_fill)
from .theme import (CREAM, CREAM_HI, DANGER, FIELD_H, FOREST, INK, MUTED, R_CARD, SAGE, SOFT,
                    T_BODY, T_CAPTION, T_LARGE, T_TITLE, css, font, hand_font, mix, px, rgba)

OK_GREEN = QColor("#A8D5A2")          # money in: soft sage, readable on ink
ID_ROLE = Qt.UserRole + 7
DOC_ROLE = Qt.UserRole + 8

# tab order: where you stand → what you owe → what came in → the tool that brings documents in
T_OVERVIEW, T_BILLS, T_INCOME, T_SCAN = range(4)
TAB_LABELS = ["Overview", "Bills", "Income", "Scan"]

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
    """A line of handwriting that writes itself in from left to right, then gets a sage swash."""

    def __init__(self, text, px=76):
        super().__init__()
        self.text = text
        self.f = hand_font(px)
        self.write = 0.0      # 0..1, set by the welcome clock
        self.swash = 0.0
        fm = QFontMetrics(self.f)
        self.setFixedHeight(fm.height() + 26)
        self.setMinimumWidth(fm.horizontalAdvance(text) + 40)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fm = QFontMetrics(self.f)
        tw = fm.horizontalAdvance(self.text)
        x0 = (self.width() - tw) / 2
        base = fm.ascent() + 4
        path = QPainterPath()
        path.addText(x0, base, self.f, self.text)

        # the ink edge: opaque behind the pen, a short soft fade just ahead of it (pad spread
        # keeps everything left of the pen opaque and everything right of the fade empty)
        fade = 40
        pen_x = x0 - fade + (tw + 2 * fade) * self.write
        g = QLinearGradient(pen_x, 0, pen_x + fade, 0)
        g.setColorAt(0, rgba(CREAM, 255))
        g.setColorAt(1, rgba(CREAM, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawPath(path)

        if self.swash > 0:                     # loose underline, drawn like a pen stroke
            y = base + 12
            sw = QPainterPath()
            sw.moveTo(x0 + tw * 0.05, y + 2)
            sw.cubicTo(x0 + tw * 0.30, y + 16, x0 + tw * 0.62, y - 10, x0 + tw * 0.97, y + 4)
            pts = [sw.pointAtPercent(i / 60 * self.swash) for i in range(61)]
            stroke = QPainterPath(pts[0])
            for pt in pts[1:]:
                stroke.lineTo(pt)
            p.setPen(QPen(rgba(SAGE, 200), 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(stroke)


class ModeCard(HoverMixin, QAbstractButton):
    """Big glass tile on the welcome screen."""

    def __init__(self, mode, title, lines, key):
        super().__init__()
        self.mode, self.title, self.lines, self.key = mode, title, lines, key
        self.rise = 1.0                                   # entrance: 0 hidden → 1 in place
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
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

    def _icon(self, p, c, color):
        p.setPen(QPen(color, 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        x, y = c.x(), c.y()
        if self.mode == "company":                      # building with windows
            p.drawRoundedRect(QRectF(x - 14, y - 16, 28, 32), 3, 3)
            for dx in (-6, 6):
                for dy in (-8, 0):
                    p.drawPoint(QPointF(x + dx, y + dy))
            p.drawLine(QPointF(x - 4, y + 16), QPointF(x - 4, y + 9))
            p.drawLine(QPointF(x + 4, y + 16), QPointF(x + 4, y + 9))
            p.drawLine(QPointF(x - 4, y + 9), QPointF(x + 4, y + 9))
        else:                                            # person
            p.drawEllipse(QPointF(x, y - 8), 7, 7)
            p.drawArc(QRectF(x - 14, y + 2, 28, 26), 0, 180 * 16)

    def paintEvent(self, e):
        if self.rise <= 0.001:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self.rise)
        p.translate(0, (1 - self.rise) * 26)
        h = self._hover
        rect = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        if self.isDown():
            c = rect.center()
            p.translate(c)
            p.scale(0.985, 0.985)
            p.translate(-c)
        rad = R_CARD + 6
        p.setPen(Qt.NoPen)
        for i in range(1, 5):
            p.setBrush(rgba(CREAM, 14 * h * (5 - i) / 4))
            p.drawRoundedRect(rect.adjusted(-i * 2, -i * 2, i * 2, i * 2), rad + i * 2, rad + i * 2)
        p.setBrush(glass_fill(rect, h, top=26, bottom=10, lift=30))
        p.setPen(glass_edge(rect, h, width=1.3, top=70, bottom=22))
        p.drawRoundedRect(rect, rad, rad)

        bubble = QRectF(rect.left() + 34, rect.top() + 34, 76, 76)
        p.setPen(Qt.NoPen)
        p.setBrush(CREAM if h > 0.5 else rgba(CREAM, 40))
        p.drawEllipse(bubble)
        self._icon(p, bubble.center(), INK if h > 0.5 else CREAM)

        # keyboard key hint, top right: teaches the "press 1 / 2" shortcut without a manual
        kr = QRectF(rect.right() - 34 - 34, rect.top() + 34, 34, 34)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(rgba(CREAM, 60 + 80 * h), 1.2))
        p.drawRoundedRect(kr, 10, 10)
        p.setPen(mix(MUTED, CREAM, h))
        p.setFont(font(T_CAPTION + 2, QFont.DemiBold))
        p.drawText(kr, Qt.AlignCenter, self.key)

        x = rect.left() + 36
        p.setPen(mix(CREAM, CREAM_HI, h))
        p.setFont(font(30, QFont.Bold))
        p.drawText(QRectF(x, bubble.bottom() + 22, rect.width() - 60, 44),
                   Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setFont(font(T_BODY))
        p.setPen(SOFT)
        y = bubble.bottom() + 74
        for line in self.lines:
            p.drawText(QRectF(x, y, rect.width() - 60, 26), Qt.AlignLeft | Qt.AlignVCenter,
                       "·  " + line)
            y += 28

        if self._kb_focus:
            p.setPen(QPen(rgba(SAGE, 200), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect.adjusted(-3, -3, 3, 3), rad + 3, rad + 3)


class WelcomePage(QWidget):
    """Handwritten hello on a slow sea; then the question, then the two spaces.
    The whole entrance runs on one clock (play) so it always feels like one gesture."""
    chosen = Signal(str)

    DURATION = 2600       # ms, whole entrance

    def __init__(self, last_mode=None):
        super().__init__()
        self.last_mode = last_mode
        self.setFocusPolicy(Qt.StrongFocus)          # so the 1 / 2 keys work right away
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 10, 0, 10)
        lay.setSpacing(4)
        lay.addStretch(1)

        self.hello = HandwrittenTitle("Welcome to Synvox")
        lay.addWidget(self.hello)
        title = QLabel("What are we managing today?")
        title.setFont(font(T_LARGE - 6, QFont.Bold))
        title.setStyleSheet(f"color: {CREAM.name()};")
        sub = QLabel("Each space keeps its own bills, income and balance. You can switch any time.")
        sub.setFont(font(T_BODY))
        sub.setStyleSheet(f"color: {SOFT.name()};")
        self._fades = []
        for w in (title, sub):
            w.setAlignment(Qt.AlignCenter)
            fx = QGraphicsOpacityEffect(w)
            w.setGraphicsEffect(fx)
            self._fades.append(fx)
            lay.addWidget(w)
        lay.addSpacing(30)

        row = QHBoxLayout()
        row.setSpacing(28)
        row.addStretch()
        self.cards = {
            "company": ModeCard("company", "Company finance",
                                ["Scan supplier invoices (NF, CT-e)",
                                 "Every entry backed by a document",
                                 "Accounts payable, balance, XLSX"], "1"),
            "personal": ModeCard("personal", "Personal finance",
                                 ["Add bills and income by hand",
                                  "Or scan your bills and boletos",
                                  "See your balance and what's due"], "2"),
        }
        for mode, c in self.cards.items():
            c.clicked.connect(lambda _=False, m=mode: self.chosen.emit(m))
            row.addWidget(c)
        row.addStretch()
        lay.addLayout(row)

        self.last = QLabel("")
        self.last.setAlignment(Qt.AlignCenter)
        self.last.setFont(font(T_CAPTION))
        self.last.setStyleSheet(f"color: {MUTED.name()};")
        fx = QGraphicsOpacityEffect(self.last)
        self.last.setGraphicsEffect(fx)
        self._fades.append(fx)
        lay.addSpacing(18)
        lay.addWidget(self.last)
        lay.addStretch(2)

        for key, mode in (("1", "company"), ("2", "personal")):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda m=mode: self.chosen.emit(m))

        self.clock = QVariantAnimation(self)
        self.clock.setStartValue(0.0)
        self.clock.setEndValue(float(self.DURATION))
        self.clock.setDuration(self.DURATION)
        self.clock.valueChanged.connect(self._frame)
        self.set_last(last_mode)
        self._frame(float(self.DURATION))          # fully drawn until play() is called

    def set_last(self, mode):
        self.last_mode = mode
        hint = "Press 1 or 2 to choose · arrows and Enter work too"
        if mode in finance.MODES:
            self.last.setText(f"Last time you used {finance.MODES[mode]}  ·  {hint}")
            self.cards[mode].setFocus(Qt.ShortcutFocusReason)     # ring = "Enter opens this"
        else:
            self.last.setText(hint)
            self.setFocus()

    def play(self):
        self.set_last(self.last_mode)
        self.clock.stop()
        self._frame(0.0)
        self.clock.start()

    def _frame(self, ms):
        def win(a, b):
            return ease((ms - a) / (b - a))

        self.hello.write = win(0, 1500)
        self.hello.swash = win(1250, 2000)
        self.hello.update()
        self._fades[0].setOpacity(win(700, 1300))      # question
        self._fades[1].setOpacity(win(900, 1500))      # subtitle
        self._fades[2].setOpacity(win(2000, 2600))     # key hint
        for i, c in enumerate(self.cards.values()):
            c.rise = win(1150 + 140 * i, 1850 + 140 * i)
            c.update()


# =====================
# SEGMENTED CONTROL (tabs, filters, kind toggle)
# =====================
class SegButton(HoverMixin, QAbstractButton):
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
        if self.isChecked():
            p.setPen(Qt.NoPen)
            p.setBrush(mix(CREAM, CREAM_HI, self._hover))
            p.drawRoundedRect(rect, r, r)
            p.setPen(INK)
        else:
            if self._hover > 0.01:
                p.setPen(Qt.NoPen)
                p.setBrush(rgba(CREAM, 22 * self._hover))
                p.drawRoundedRect(rect, r, r)
            p.setPen(mix(SOFT, CREAM, self._hover))
        if self._kb_focus:
            p.save()
            p.setPen(QPen(rgba(SAGE, 200), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect, r, r)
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
        self.group.idClicked.connect(self.changed.emit)

    def index(self):
        return self.group.checkedId()

    def set_index(self, i, emit=True):
        self.buttons[i].setChecked(True)
        if emit:
            self.changed.emit(i)

    def set_badge(self, i, text):
        base = self.buttons[i].text().split("  ")[0]
        self.buttons[i].setText(f"{base}  {text}" if text else base)
        self.buttons[i].updateGeometry()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(glass_fill(rect, 0, top=18, bottom=8, lift=0))
        p.setPen(glass_edge(rect, 0, top=50, bottom=16))
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)


# =====================
# SMALL SHARED PIECES
# =====================
class ConfirmButton(GlassButton):
    """Destructive action in two clicks: the first arms it (terracotta, 'Click again…'),
    the second does it. It disarms itself after a few seconds or when the selection changes."""
    confirmed = Signal()

    def __init__(self, text, armed_text="Click again to delete"):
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
        self.title.setStyleSheet(f"color: {SAGE.name()};")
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
        self.title = QLabel("New entry")
        self.title.setFont(hand_font(44))
        self.title.setStyleSheet(f"color: {CREAM.name()};")
        close = GlassButton("✕", height=40, px=14, circle=True)
        close.setToolTip("Close (Esc)")
        close.clicked.connect(self.close_panel)
        head.addWidget(self.title)
        head.addStretch()
        head.addWidget(close)
        outer.addLayout(head)
        self.intro = muted("", T_CAPTION + 1, SOFT)
        self.intro.setWordWrap(True)
        outer.addWidget(self.intro)

        self.kind_seg = Segmented(["Bill to pay", "Income"], height=52)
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
        self.c_amount = caption("AMOUNT")
        form.addWidget(self.c_amount)
        form.addWidget(self.f_amount)
        form.addSpacing(4)

        self.c_name = caption("")
        self.f_name = line_edit()
        form.addWidget(self.c_name)
        form.addWidget(self.f_name)
        form.addSpacing(4)

        self.c_date = caption("")
        self.f_date = line_edit("DD/MM/YYYY")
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
        form.addWidget(muted("Tip: type 15 for the 15th of this month, or 15/01 for January 15"))
        form.addSpacing(4)

        self.f_cat = combo([])
        self.f_cat.activated.connect(self._cat_picked)        # only fires for the user's own pick
        crow = QHBoxLayout()
        crow.addWidget(caption("CATEGORY"))
        crow.addStretch()
        self.cat_hint = muted("", T_CAPTION, SAGE)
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
        dl.addWidget(caption("DOCUMENT (REQUIRED)"))
        drow2 = QHBoxLayout()
        self.btn_doc = GlassButton("Attach document…", height=FIELD_H, px=15, hpad=20)
        self.btn_doc.clicked.connect(self._pick_doc)
        self.doc_name = muted("", 14, SOFT)
        self.doc_name.setWordWrap(True)
        self.doc_name.setMinimumWidth(10)
        drow2.addWidget(self.btn_doc)
        drow2.addWidget(self.doc_name, 1)
        dl.addLayout(drow2)
        form.addWidget(self.doc_box)

        self.f_notes = line_edit("Optional")
        form.addWidget(caption("NOTES"))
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
        cancel = GlassButton("Cancel")
        cancel.clicked.connect(self.close_panel)
        self.btn_save = GlassButton("Add", kind="primary", hpad=40)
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
        self.doc_name.setText("Receipt, NF de serviço, contract…")
        self.doc_name.setStyleSheet(f"color: {SOFT.name()};")
        if manual:
            self.title.setText("New entry")
            self.intro.setText("Type it once. It lands in Bills or Income and updates your "
                               "balance.")
        else:
            self.title.setText("Income with document")
            self.intro.setText("Company entries need a document behind them. Bills come in "
                               "through Scan; income needs its receipt or invoice.")
        for e in (self.f_amount, self.f_name, self.f_notes):
            e.clear()
        self.kind_seg.set_index(0 if kind == BILL else 1, emit=False)
        self._set_kind(kind)
        self.show_panel()
        self.f_amount.setFocus()

    def _set_kind(self, kind):
        self.kind = kind
        bill = kind == BILL
        self.c_name.setText("WHO DO YOU PAY?" if bill else "WHERE IS IT FROM?")
        self.f_name.setPlaceholderText("Landlord, Enel, Vivo…" if bill else
                                       ("Client, bank…" if self.mode == "company"
                                        else "Employer, client…"))
        self.c_date.setText("DUE DATE" if bill else "RECEIVED ON")
        self.chip_a.setText("Today")
        self.chip_b.setText("In 7 days" if bill else "Yesterday")
        self.f_date.setText("" if bill else core.fmt_date(date.today()))
        cats = (finance.BILL_CATEGORIES if bill else finance.INCOME_CATEGORIES)[self.mode]
        self.f_cat.blockSignals(True)
        self.f_cat.clear()
        self.f_cat.addItems(cats)
        self.f_cat.blockSignals(False)
        self._cat_auto = True
        self._auto_category()
        self.sw.setChecked(False)
        self.sw_label.setText("Already paid" if bill else "Repeats every month")
        self.sw_help.setText("Counts as paid today" if bill else
                             "Used for the end-of-month forecast")
        self.btn_save.setText("Add bill" if bill else "Add income")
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
        if cat and self.f_cat.findText(cat) >= 0:
            self.f_cat.setCurrentText(cat)
            self.cat_hint.setText("✦ auto · like last time" if how == "learned"
                                  else "✦ auto · from the name")
        else:
            self.f_cat.setCurrentText("Other")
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
        path, _ = QFileDialog.getOpenFileName(self, "Attach the document for this income", "",
                                              "Documents (*.pdf *.png *.jpg *.jpeg *.xml);;"
                                              "All files (*)")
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
        v = dict(amount=amt, name=name, date=d, category=self.f_cat.currentText(),
                 flag=self.sw.isChecked(), notes=self.f_notes.text().strip())
        if not amt or amt <= 0:
            return v, "Type the amount, e.g. 150,00", self.f_amount
        if not name:
            return v, ("Who is the bill from?" if self.kind == BILL
                       else "Where did the money come from?"), self.f_name
        if self.f_date.text().strip() and not d:
            return v, "That date doesn't exist. Try DD/MM/YYYY.", self.f_date
        if self.kind == INCOME and not d:
            return v, "When did it arrive? Press Today if it was today.", self.f_date
        if not finance.MANUAL_ENTRY[self.mode] and not self.doc:
            return v, "Attach the document first.", self.btn_doc
        return v, None, None

    def _update_preview(self, *_):
        v, problem, _w = self._values()
        if not (self.f_amount.text().strip() or self.f_name.text().strip()):
            self._say("Fill in the amount and the name; the rest is optional.", MUTED)
            return
        if problem:
            self._say(problem, MUTED)
            return
        if self.kind == BILL:
            if v["flag"]:
                where = "in Bills as Paid, and comes off your balance today"
            elif v["date"]:
                st = finance.Bill(0, "", "", 0, None, v["date"], None, "", "", "").status()
                where = f"in Bills as {st}, due {core.fmt_date(v['date'])}"
            else:
                where = "in Bills as Open, with no due date"
            self._say(f"{v['name']} · {money(v['amount'])} goes {where}.", SOFT)
        else:
            rep = " Repeats monthly." if v["flag"] else ""
            self._say(f"{money(v['amount'])} from {v['name']} goes in Income on "
                      f"{core.fmt_date(v['date'])}.{rep}", SOFT)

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
            self.notify(f"Bill added · {v['name']} · {money(v['amount'])}")
        else:
            self.ledger.add_income(v["name"], v["amount"], received=v["date"],
                                   category=v["category"], recurring=v["flag"], notes=v["notes"],
                                   document=self.doc)
            self.notify(f"Income added · {money(v['amount'])} from {v['name']}")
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
    head = menu.addAction(f"Move {len(ids)} to…")
    head.setEnabled(False)
    menu.addSeparator()
    for c in cats:
        menu.addAction(category_icon(page.mode, c), c)
    btn = page.btn_cat
    act = menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))
    if act is None or act is head:
        return
    page.ledger.set_category(kind, ids, act.text())
    page.notify(f"{len(ids)} moved to {act.text()} · same names will follow next time")
    page.refresh()
    page.changed.emit()


def primary_action(mode, tab):
    """The one primary button in the header, by space and tab: (label, kind, tooltip) or None.
    Personal books are typed by hand; company books only take what has a document."""
    if finance.MANUAL_ENTRY[mode]:
        return {T_OVERVIEW: ("＋  New", BILL, "Add a bill or an income by hand (Ctrl+N)"),
                T_BILLS: ("＋  New bill", BILL, "Type a bill by hand (Ctrl+N)"),
                T_INCOME: ("＋  New income", INCOME, "Type an income by hand (Ctrl+N)")}.get(tab)
    return {T_BILLS: ("Scan invoices", "scan", "Bills come from scanned documents (Ctrl+4)"),
            T_INCOME: ("＋  Income with document", INCOME,
                       "Company income needs its receipt or invoice attached (Ctrl+N)")}.get(tab)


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

    def __init__(self, ledger, mode, notify):
        super().__init__()
        self.ledger, self.mode, self.notify = ledger, mode, notify
        self.manual = finance.MANUAL_ENTRY[mode]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        self.filter = Segmented(FILTERS, height=52)
        self.filter.changed.connect(lambda *_: self.refresh())
        note = None if self.manual else muted("Company bills come from scanned documents", 14)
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
        self.table = make_table(self.cols, widths, right=(c("AMOUNT"),),
                                center=tuple(c(x) for x in ("STATUS", "NUMBER", "WHEN") if x in self.cols),
                                optional=tuple(c(x) for x in ("NOTES", "NUMBER") if x in self.cols))
        self.table.itemSelectionChanged.connect(self._sync)
        self.table.itemDoubleClicked.connect(lambda *_: self.toggle_paid())
        sc = QShortcut(QKeySequence.Delete, self.table)
        sc.setContext(Qt.WidgetShortcut)
        sc.activated.connect(self.delete)
        self.empty = EmptyHint(self.table)
        inner.addWidget(self.table)
        lay.addWidget(card(inner), 1)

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
        self.btn_doc = GlassButton("Open document")
        self.btn_doc.clicked.connect(lambda: [open_document(d, self.notify)
                                              for d in selected_docs(self.table)[:3]])
        self.btn_paid = GlassButton("Mark paid", kind="primary")
        self.btn_unpaid = GlassButton("Mark unpaid")
        self.btn_cat = GlassButton("Category  ▾")
        self.btn_cat.setToolTip("Move the selected bills to another category. "
                                "New bills with the same name will follow.")
        self.btn_del = ConfirmButton("Delete")
        self.btn_paid.clicked.connect(lambda: self.set_paid(True))
        self.btn_unpaid.clicked.connect(lambda: self.set_paid(False))
        self.btn_cat.clicked.connect(lambda: pick_category(self, BILL))
        self.btn_del.confirmed.connect(self.delete)
        for b in (self.btn_doc, self.btn_cat, self.btn_unpaid, self.btn_del, self.btn_paid):
            foot.addWidget(b)
        lay.addLayout(foot)
        self.refresh()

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
            vals = {"STATUS": st, "NAME": b.supplier, "SUPPLIER": b.supplier, "NUMBER": b.number,
                    "CATEGORY": b.category, "AMOUNT": money(b.amount),
                    "WHEN": when_text(b, today), "NOTES": b.notes}
            colors = {0: STATUS_COLOR[st]}
            if st == finance.PAID:
                colors = {c: MUTED for c in range(len(self.cols))} | {0: OK_GREEN}
            elif st == finance.OVERDUE:
                colors[ci("WHEN")] = DANGER
            tip = (f"Due {core.fmt_date(b.due) or '—'}"
                   + (f" · paid {core.fmt_date(b.paid_on)}" if b.paid_on else ""))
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
        self.total.setText(f"{n} bill{'s' if n != 1 else ''}  ·  {money(total)}" if n
                           else "Nothing here")
        self.total.setStyleSheet(f"color: {(CREAM if n else MUTED).name()};")
        if not everything:
            self.empty.set("No bills yet",
                           "Press ＋ New bill to type one, or scan a bill in the Scan tab."
                           if self.manual else "Scan supplier invoices and add them to your bills.",
                           True)
        elif not bills:
            self.empty.set("All clear", "No bills match this filter.", True)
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
            self.hint.setText(f"{len(ids)} selected · double-click switches paid / unpaid"
                              " · Del deletes")
        else:
            self.hint.setText("Select a bill to mark it paid, recategorize or delete it")

    def set_paid(self, paid):
        ids = selected_ids(self.table)
        for i in ids:
            self.ledger.set_paid(i, date.today() if paid else None)
        if ids:
            self.notify(f"{len(ids)} bill{'s' if len(ids) != 1 else ''} marked "
                        f"{'paid' if paid else 'unpaid'}")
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
            self.notify(f"Deleted {len(ids)} bill{'s' if len(ids) != 1 else ''}")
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
        self.table = make_table(heads, widths, right=(3,), center=(0, 4),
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
        lay.addWidget(card(inner), 1)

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
        self.btn_doc = GlassButton("Open document")
        self.btn_doc.clicked.connect(lambda: [open_document(d, self.notify)
                                              for d in selected_docs(self.table)[:3]])
        self.btn_cat = GlassButton("Category  ▾")
        self.btn_cat.setToolTip("Move the selected entries to another category. "
                                "New entries with the same name will follow.")
        self.btn_cat.clicked.connect(lambda: pick_category(self, INCOME))
        self.btn_del = ConfirmButton("Delete")
        self.btn_del.confirmed.connect(self.delete)
        foot.addWidget(self.btn_doc)
        foot.addWidget(self.btn_cat)
        foot.addWidget(self.btn_del)
        lay.addLayout(foot)
        self.refresh()

    def refresh(self):
        t = self.table
        t.setRowCount(0)
        items = self.ledger.incomes()
        for i in items:
            vals = [core.fmt_date(i.received), i.source, i.category, money(i.amount),
                    "↻ yes" if i.recurring else "", i.notes]
            if not self.manual:
                vals.append(os.path.basename(i.document) or "—")
            put_row(t, vals, i.id, colors={3: OK_GREEN}, doc=i.document,
                    icons={2: category_icon(self.mode, i.category)}, tips={5: i.notes})
        today = date.today()
        month = sum(i.amount for i in items if (i.received.year, i.received.month)
                    == (today.year, today.month))
        rec = sum(1 for i in items if i.recurring)
        self.context.setText((f"1 monthly source feeds the forecast" if rec == 1 else
                              f"{rec} monthly sources feed the forecast") if rec else
                             "Turn on “Repeats every month” for regular income to see a forecast")
        self.total.setText(f"This month  ·  {money(month)}" if items else "No income yet")
        self.total.setStyleSheet(f"color: {(CREAM if items else MUTED).name()};")
        self.empty.set("No income yet",
                       "Press ＋ New income to add your salary or any money that came in."
                       if self.manual else
                       "Press ＋ Income with document and attach the receipt or invoice.",
                       not items)
        self._sync()

    def _sync(self):
        n = len(selected_ids(self.table))
        self.btn_del.disarm()
        self.btn_del.setVisible(bool(n))
        self.btn_cat.setVisible(bool(n))
        self.btn_doc.setVisible(bool(selected_docs(self.table)))
        if n:
            self.hint.setText(f"{n} selected · Del deletes"
                              + ("" if self.manual else " · double-click opens the document"))
        else:
            self.hint.setText("Select an entry to recategorize or delete it" if self.manual else
                              "Select an entry to open its document or delete it")

    def delete(self):
        ids = selected_ids(self.table)
        for i in ids:
            self.ledger.delete_income(i)
        if ids:
            self.notify(f"Deleted {len(ids)} entr{'ies' if len(ids) != 1 else 'y'}")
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


def hand_label(text, size=32, color=SAGE):
    l = QLabel(text)
    l.setFont(hand_font(size))
    l.setStyleSheet(f"color: {color.name()};")
    return l


class Metric(QWidget):
    """Caption over a big number over a quiet line: the right side of the Today card."""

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

    def set(self, value, sub="", color=CREAM):
        self.v.setText(value)
        self.v.setStyleSheet(f"color: {color.name()};")
        self.s.setText(sub)
        self.s.setVisible(bool(sub))


class TodayCard(GlassCard):
    """The daily summary: today's date in handwriting, one headline, a few plain lines, and on
    the right the two numbers that answer "how am I doing?" — balance and what can be spent per day."""

    def __init__(self, mode="personal"):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(px(30), 12, px(30), 16)
        row.setSpacing(px(30))

        left = QVBoxLayout()
        left.setSpacing(4)
        self.date = hand_label("", 34)
        left.addWidget(self.date)
        self.headline = QLabel("")
        self.headline.setFont(font(T_TITLE, QFont.Bold))
        self.headline.setWordWrap(True)
        left.addWidget(self.headline)
        left.addSpacing(4)
        self.lines = QLabel("")
        self.lines.setTextFormat(Qt.RichText)
        self.lines.setFont(font(T_BODY))
        self.lines.setWordWrap(True)
        left.addWidget(self.lines)
        left.addStretch()
        row.addLayout(left, 1)

        line = QFrame()
        line.setFixedWidth(1)
        line.setStyleSheet(f"background: {css(CREAM, 0.12)};")
        row.addWidget(line)

        right = QVBoxLayout()
        right.setSpacing(14)
        self.m_bal = Metric("BALANCE")
        self.m_day = Metric("SAFE TO SPEND PER DAY" if mode == "personal" else "DAILY HEADROOM")
        right.addStretch()
        right.addWidget(self.m_bal)
        right.addWidget(self.m_day)
        right.addStretch()
        box = QWidget()
        box.setLayout(right)
        box.setFixedWidth(px(250))
        row.addWidget(box)

    def set(self, b):
        self.date.setText(b.date_label)
        self.headline.setText(b.headline)
        self.headline.setStyleSheet(f"color: {(CREAM if b.mood in ('good', 'info') else MOOD_COLOR[b.mood]).name()};")
        rows = []
        for text, tone in b.lines:
            rows.append(f"<span style='color:{MOOD_COLOR[tone].name()}'>●</span>&nbsp;&nbsp;"
                        f"<span style='color:{SOFT.name()}'>{text}</span>")
        self.lines.setText("<div style='line-height:140%'>" + "<br>".join(rows) + "</div>")
        self.m_bal.set(money(b.balance), "", DANGER if b.balance < 0 else CREAM)
        if b.projected < 0:
            self.m_day.set(money(0), f"short by {money(-b.projected)} this month", DANGER)
        else:
            self.m_day.set(money(b.safe_per_day),
                           f"for the {b.days_left} day{'s' if b.days_left != 1 else ''} left this month",
                           OK_GREEN)


class Donut(QWidget):
    """Where the month's money goes: a ring by category with its legend beside it.
    Hover a slice or a legend row to read it in the middle of the ring."""
    MAX_SLICES = 6

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumHeight(px(240))
        self.items = []          # [(label, value, color)]
        self.income = 0.0
        self.hover = -1
        self._grow = QVariantAnimation(self)        # ring sweeps in when the data changes
        self._grow.setDuration(700)
        self._grow.setEasingCurve(QEasingCurve.OutCubic)
        self._grow.setStartValue(0.0)
        self._grow.setEndValue(1.0)
        self._grow.valueChanged.connect(self.update)

    def set_data(self, spend, income, color_of):
        items = [(c, v, color_of(c)) for c, v in spend if v > 0]
        if len(items) > self.MAX_SLICES:
            rest = sum(v for _c, v, _k in items[self.MAX_SLICES - 1:])
            items = items[:self.MAX_SLICES - 1] + [("Everything else", rest, DIM_GREY)]
        changed = [(c, round(v, 2)) for c, v, _k in items] != [(c, round(v, 2)) for c, v, _k in self.items]
        self.items, self.income = items, income
        if changed:
            self._grow.start()
        self.update()

    # geometry
    def _ring(self):
        side = min(self.height() - 8, self.width() * 0.46)
        return QRectF(4, (self.height() - side) / 2, side, side)

    def _legend_rows(self):
        ring = self._ring()
        x = ring.right() + px(28)
        rh = min(px(38), self.height() / max(1, len(self.items)))
        top = (self.height() - rh * len(self.items)) / 2
        return [QRectF(x, top + i * rh, self.width() - x - 4, rh) for i in range(len(self.items))]

    def mouseMoveEvent(self, e):
        pos = e.position()
        hit = -1
        for i, r in enumerate(self._legend_rows()):
            if r.contains(pos):
                hit = i
        ring = self._ring()
        c = ring.center()
        dx, dy = pos.x() - c.x(), pos.y() - c.y()
        dist = math.hypot(dx, dy)
        if ring.width() * 0.32 < dist < ring.width() * 0.52 and self.items:
            ang = (math.degrees(math.atan2(dx, -dy)) + 360) % 360     # 0 at 12 o'clock, clockwise
            total = sum(v for _c, v, _k in self.items)
            acc = 0
            for i, (_c, v, _k) in enumerate(self.items):
                acc += 360 * v / total
                if ang <= acc:
                    hit = i
                    break
        if hit != self.hover:
            self.hover = hit
            self.update()

    def leaveEvent(self, e):
        self.hover = -1
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ring = self._ring()
        thick = ring.width() * 0.14
        r = ring.adjusted(thick / 2 + 6, thick / 2 + 6, -thick / 2 - 6, -thick / 2 - 6)
        total = sum(v for _c, v, _k in self.items)
        grow = self._grow.currentValue() if self._grow.state() else 1.0

        p.setPen(QPen(rgba(CREAM, 16), thick, Qt.SolidLine, Qt.FlatCap))
        p.drawEllipse(r)
        if total > 0:
            start = 90.0                                   # Qt: degrees ccw from 3 o'clock
            gap = 1.6 if len(self.items) > 1 else 0
            for i, (_c, v, color) in enumerate(self.items):
                span = 360.0 * v / total * grow
                rr = r
                if i == self.hover:
                    rr = r.adjusted(-5, -5, 5, 5)
                col = QColor(color)
                if self.hover not in (-1, i):
                    col = mix(INK, color, 0.45)
                p.setPen(QPen(col, thick + (6 if i == self.hover else 0), Qt.SolidLine, Qt.FlatCap))
                p.drawArc(rr, int((start - gap / 2) * 16), int(-(span - gap) * 16))
                start -= span

        # centre
        c = ring.center()
        box = QRectF(c.x() - r.width() / 2 + thick, c.y() - 46, r.width() - 2 * thick, 92)
        if 0 <= self.hover < len(self.items):
            label, value, color = self.items[self.hover]
            top, mid = label.upper(), money(value)
            low = f"{round(100 * value / total)}% of bills"
        else:
            top, mid = "BILLS THIS MONTH", money(total)
            low = f"of {money(self.income)} in" if self.income else "nothing in yet"
        p.setPen(MUTED)
        p.setFont(font(T_CAPTION - 1, QFont.DemiBold))
        if QFontMetrics(p.font()).horizontalAdvance(top) > box.width():
            top = "THIS MONTH" if self.hover == -1 else top
        p.drawText(QRectF(box.left() - 10, box.top(), box.width() + 20, 24), Qt.AlignCenter,
                   QFontMetrics(p.font()).elidedText(top, Qt.ElideRight, int(box.width() + 20)))
        p.setPen(CREAM)
        p.setFont(font(22, QFont.Bold))
        p.drawText(QRectF(box.left() - 20, box.top() + 22, box.width() + 40, 40), Qt.AlignCenter, mid)
        p.setPen(SOFT)
        p.setFont(hand_font(20))
        p.drawText(QRectF(box.left() - 20, box.top() + 60, box.width() + 40, 32), Qt.AlignCenter, low)

        # legend
        if not self.items:
            p.setPen(MUTED)
            p.setFont(font(T_BODY))
            x = ring.right() + px(34)
            p.drawText(QRectF(x, 0, self.width() - x, self.height()),
                       Qt.AlignVCenter | Qt.AlignLeft | Qt.TextWordWrap,
                       "This month's bills show up here,\nsorted by category.")
            return
        for i, (rect, (label, value, color)) in enumerate(zip(self._legend_rows(), self.items)):
            on = i == self.hover
            if on:
                p.setPen(Qt.NoPen)
                p.setBrush(rgba(CREAM, 14))
                p.drawRoundedRect(rect.adjusted(-10, 2, 0, -2), 12, 12)
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawEllipse(QPointF(rect.left() + 6, rect.center().y()), 6, 6)
            # columns from the right: % (dropped when narrow), amount, then the name, elided
            f_pct, f_amt = font(T_CAPTION, QFont.DemiBold), font(T_BODY, QFont.DemiBold)
            f_name = font(T_BODY, QFont.DemiBold if on else QFont.Medium)
            amt = money(value)
            aw = QFontMetrics(f_amt).horizontalAdvance(amt)
            pw = QFontMetrics(f_pct).horizontalAdvance("100%") + 14
            show_pct = rect.width() - 24 - aw - pw > px(110)
            right = rect.right() - 4
            if show_pct:
                p.setPen(MUTED)
                p.setFont(f_pct)
                p.drawText(QRectF(right - pw, rect.top(), pw, rect.height()),
                           Qt.AlignVCenter | Qt.AlignRight, f"{round(100 * value / total)}%")
                right -= pw
            p.setPen(CREAM)
            p.setFont(f_amt)
            p.drawText(QRectF(right - aw - 2, rect.top(), aw + 2, rect.height()),
                       Qt.AlignVCenter | Qt.AlignRight, amt)
            name_w = right - aw - 14 - (rect.left() + 24)
            p.setFont(f_name)
            p.setPen(CREAM if on or self.hover == -1 else SOFT)
            p.drawText(QRectF(rect.left() + 24, rect.top(), max(0, name_w), rect.height()),
                       Qt.AlignVCenter | Qt.AlignLeft,
                       QFontMetrics(f_name).elidedText(label, Qt.ElideRight, int(max(0, name_w))))


def when_text(b, today=None):
    """Short, human due text for a bill: 'Paid 03/12', 'Today', 'In 3 days', '2 days late'."""
    today = today or date.today()
    if b.paid_on:
        return f"Paid {b.paid_on:%d/%m}"
    if not b.due:
        return "No date"
    d = (b.due - today).days
    if d == 0:
        return "Today"
    if d == 1:
        return "Tomorrow"
    if d < 0:
        return f"{-d} day{'s' if d != -1 else ''} late"
    if d <= 14:
        return f"In {d} days"
    return f"Due {b.due:%d/%m}"


class OverviewPage(QWidget):
    changed = Signal()
    go_bills = Signal()
    go_income = Signal()

    def __init__(self, ledger, mode, notify):
        super().__init__()
        self.ledger, self.mode, self.notify = ledger, mode, notify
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

        # 1 · today, in words
        self.today = TodayCard(mode)
        lay.addWidget(self.today)

        # 2 · where it goes  |  coming up
        row = QHBoxLayout()
        row.setSpacing(18)
        dl = QVBoxLayout()
        dl.setSpacing(2)
        head = QHBoxLayout()
        self.donut_title = hand_label("Where it goes", 34)
        self.donut_title.setToolTip("This month's bills by category: paid this month, due this "
                                    "month, or overdue")
        head.addWidget(self.donut_title)
        head.addStretch()
        self.btn_tidy = GlassButton("", height=38, px=14, hpad=18)
        self.btn_tidy.setToolTip("Files entries sitting in Other by their name: what you chose "
                                 "before for that name, or the built-in rules (Enel → Utilities…)")
        self.btn_tidy.clicked.connect(self.tidy)
        head.addWidget(self.btn_tidy, 0, Qt.AlignVCenter)
        dl.addLayout(head)
        self.donut = Donut()
        self.donut.setMinimumHeight(px(200))
        dl.addWidget(self.donut, 1)
        row.addWidget(card(dl, (px(26), 14, px(26), 16)), 3)

        ul = QVBoxLayout()
        ul.setSpacing(4)
        uh = QHBoxLayout()
        uh.addWidget(hand_label("Coming up", 34))
        uh.addStretch()
        see = GlassButton("All bills", height=38, px=14, hpad=18)
        see.clicked.connect(self.go_bills.emit)
        uh.addWidget(see, 0, Qt.AlignVCenter)
        ul.addLayout(uh)
        ul.addSpacing(4)
        self.upcoming = QGridLayout()
        self.upcoming.setHorizontalSpacing(12)
        self.upcoming.setVerticalSpacing(10)
        self.upcoming.setColumnStretch(1, 1)
        ul.addLayout(self.upcoming)
        ul.addStretch()
        row.addWidget(card(ul, (px(26), 14, px(26), 18)), 2)
        lay.addLayout(row, 1)

        # 3 · settings that are set once: one quiet line
        ob = QHBoxLayout()
        ob.setSpacing(12)
        ob.addWidget(muted("Starting balance  R$", T_BODY, SOFT))
        self.f_open = line_edit("0,00", px(150))
        self.f_open.returnPressed.connect(self.save_opening)
        self.f_open.setToolTip("What you had before you began tracking · Enter saves")
        btn = GlassButton("Save")
        btn.clicked.connect(self.save_opening)
        ob.addWidget(self.f_open)
        ob.addWidget(btn)
        ob.addStretch()
        self.btn_xlsx = GlassButton("Export report XLSX")
        ob.addWidget(self.btn_xlsx)
        lay.addLayout(ob)
        self.refresh()

    def save_opening(self):
        try:
            v = core.parse_money(self.f_open.text()) or 0.0
        except ValueError:
            return self.notify("Type a value like 2.500,00", error=True)
        self.ledger.opening_balance = v
        self.notify(f"Starting balance set to {money(v)}")
        self.refresh()
        self.changed.emit()

    def tidy(self):
        n = self.ledger.apply_tidy()
        self.notify(f"Sorted {n} entr{'ies' if n != 1 else 'y'} into categories" if n
                    else "Nothing to sort")
        self.refresh()
        self.changed.emit()

    def _clear_upcoming(self):
        while self.upcoming.count():
            w = self.upcoming.takeAt(0).widget()
            if w:
                w.hide()                  # deleteLater waits for the event loop: don't paint it meanwhile
                w.deleteLater()

    def refresh(self):
        today = date.today()
        b = self.ledger.daily_brief(today)
        self.today.set(b)
        self.btn_tidy.setText(f"✦  Sort {b.untidy} from Other")
        self.btn_tidy.setVisible(b.untidy > 0)
        self.f_open.setText(core.fmt_money(self.ledger.opening_balance))
        s = self.ledger.summary(today)
        self.donut_title.setText(f"Where {finance._MONTHS[today.month - 1]} goes")
        self.donut.set_data(self.ledger.spending_by_category(today), s.month_income,
                            lambda c: category_color(self.mode, c))

        self._clear_upcoming()
        todo = self.ledger.bills((finance.OVERDUE, finance.DUE_SOON, finance.OPEN))[:6]
        if not todo:
            empty = ("No open bills. Press ＋ New to add one." if finance.MANUAL_ENTRY[self.mode]
                     else "No open bills. Scanned invoices show up here.")
            l = muted(empty, T_BODY)
            l.setWordWrap(True)
            self.upcoming.addWidget(l, 0, 0, 1, 4)
        for r, bill in enumerate(todo):
            st = bill.status(today)
            dot = QLabel("●")
            dot.setFont(font(T_CAPTION))
            dot.setStyleSheet(f"color: {STATUS_COLOR[st].name()};")
            name = ElideLabel(bill.supplier)
            name.setFont(font(T_BODY, QFont.Medium))
            name.setStyleSheet(f"color: {CREAM.name()};")
            name.setToolTip(f"{bill.supplier} · {bill.category} · due {core.fmt_date(bill.due) or '—'}")
            when = QLabel(when_text(bill, today))
            when.setFont(font(T_CAPTION + 1, QFont.DemiBold))
            when.setStyleSheet(f"color: {(DANGER if st == finance.OVERDUE else SOFT).name()};")
            amt = QLabel(money(bill.amount))
            amt.setFont(font(T_BODY, QFont.DemiBold))
            amt.setStyleSheet(f"color: {CREAM.name()};")
            amt.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            for c, w in enumerate((dot, name, when, amt)):
                self.upcoming.addWidget(w, r, c)
