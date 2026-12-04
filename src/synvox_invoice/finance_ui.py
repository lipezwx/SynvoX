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
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontMetrics, QKeySequence,
                           QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QShortcut)
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QButtonGroup, QComboBox,
                               QFileDialog, QFrame, QGraphicsOpacityEffect, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QScrollArea,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import core, finance
from .app import (GlassButton, GlassCard, HoverMixin, RowDelegate, SidePanel, Switch, glass_edge,
                  glass_fill)
from .theme import (CREAM, CREAM_HI, DANGER, FIELD_H, FOREST, INK, MUTED, R_CARD, SAGE, SOFT,
                    T_BODY, T_CAPTION, T_LARGE, T_TITLE, css, font, hand_font, mix, rgba)

OK_GREEN = QColor("#A8D5A2")          # money in: soft sage, readable on ink
ID_ROLE = Qt.UserRole + 7
DOC_ROLE = Qt.UserRole + 8

# tab order: where you stand → what you owe → what came in → the tool that brings documents in
T_OVERVIEW, T_BILLS, T_INCOME, T_SCAN = range(4)
TAB_LABELS = ["Overview", "Bills", "Income", "Scan"]

BILL, INCOME = "bill", "income"


def money(v):
    return ("-R$ " if v < 0 else "R$ ") + core.fmt_money(abs(v))


def hand(text, px=28, color=None):
    """A handwritten label: greetings, card titles and empty states, never data."""
    l = QLabel(text)
    l.setFont(hand_font(px))
    l.setStyleSheet(f"color: {(color or CREAM).name()};")
    return l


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


def make_table(headers, widths, right=(), center=(), stretch=1):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setShowGrid(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.ExtendedSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(52)
    t.horizontalHeader().setHighlightSections(False)
    t.horizontalHeader().setFixedHeight(44)
    t.setFont(font(15))
    t.setFrameShape(QFrame.NoFrame)
    t.setWordWrap(False)
    t.setItemDelegate(RowDelegate(t))
    for i, w in enumerate(widths):
        t.setColumnWidth(i, w)
        al = Qt.AlignRight if i in right else Qt.AlignCenter if i in center else Qt.AlignLeft
        t.horizontalHeaderItem(i).setTextAlignment(al | Qt.AlignVCenter)
    t.horizontalHeader().setStretchLastSection(False)
    t.horizontalHeader().setSectionResizeMode(stretch, QHeaderView.Stretch)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t._right, t._center = right, center
    return t


def fill_table(t, rows):
    """Replace every row in one pass: rows = [(values, row_id, colors, doc)].
    Sizing the table once and painting once is much faster than insertRow() per row."""
    t.setUpdatesEnabled(False)
    t.blockSignals(True)
    try:
        t.clearContents()
        t.setRowCount(len(rows))
        right = Qt.AlignRight | Qt.AlignVCenter
        for r, (values, row_id, colors, doc) in enumerate(rows):
            for c, v in enumerate(values):
                it = QTableWidgetItem(v)
                it.setData(ID_ROLE, row_id)
                if doc:
                    it.setData(DOC_ROLE, doc)
                if c in t._right:
                    it.setTextAlignment(right)
                elif c in t._center:
                    it.setTextAlignment(Qt.AlignCenter)
                if colors and c in colors:
                    it.setForeground(colors[c])
                t.setItem(r, c, it)
    finally:
        t.blockSignals(False)
        t.setUpdatesEnabled(True)


def selected_ids(t):
    return sorted({t.item(r, 0).data(ID_ROLE) for r in selected_rows(t)})


def selected_rows(t):                                   # one entry per row, not per cell
    return sorted({i.row() for i in t.selectionModel().selectedRows()})


def selected_docs(t):
    return [d for d in dict.fromkeys(t.item(r, 0).data(DOC_ROLE) for r in selected_rows(t)) if d]


_MUTED_ALL = {c: MUTED for c in range(8)}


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
class WaveField(QWidget):
    """Slow, layered sea of sine waves behind every screen. Never takes the mouse (the window stays
    draggable through it) and only repaints the band the waves can reach.

    Two moods: on the welcome screen the sea fills the lower half (20 fps); in the workspace it
    is a calm strip along the bottom edge, under the footer (10 fps), so it keeps the look without
    competing with the numbers."""

    # (baseline: share of height, amplitude px, wavelength px, speed, colour, alpha)
    LAYERS = [
        (0.66, 26, 980, 0.16, FOREST, 120),
        (0.72, 22, 720, -0.22, SAGE, 32),
        (0.79, 18, 560, 0.30, CREAM, 12),
        (0.86, 14, 430, -0.38, SAGE, 24),
    ]
    # calm strip: (baseline: px above the bottom edge, amplitude, wavelength, speed, colour, alpha)
    CALM = [
        (70, 10, 1100, 0.10, FOREST, 150),
        (52, 9, 820, -0.14, SAGE, 40),
        (35, 8, 640, 0.18, CREAM, 14),
        (20, 7, 500, -0.22, SAGE, 32),
    ]
    FRAME_MS = 50         # 20 fps on the welcome screen
    CALM_MS = 100         # 10 fps in the workspace: barely moving, barely costing

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._t0 = time.monotonic()
        self.calm = False
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._frame)

    @property
    def frame_ms(self):
        return self.CALM_MS if self.calm else self.FRAME_MS

    def set_calm(self, calm):
        self.calm = calm
        if self.isVisible():
            self.timer.start(self.frame_ms)
        self.update()

    def _layers(self):
        h = self.height()
        if self.calm:
            return [(h - off, amp, ln, sp, c, a) for off, amp, ln, sp, c, a in self.CALM]
        return [(h * base, amp, ln, sp, c, a) for base, amp, ln, sp, c, a in self.LAYERS]

    def _top(self):
        """Highest point any wave can reach: only the band below it is ever repainted."""
        return int(min(y0 - amp * 1.4 - 2 for y0, amp, *_ in self._layers()))

    def _frame(self):
        top = max(0, self._top())
        self.update(0, top, self.width(), self.height() - top)

    def showEvent(self, e):
        self.timer.start(self.frame_ms)
        super().showEvent(e)

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)

    def _wave(self, w, h, y0, amp, length, speed, t):
        step = 10
        k = 2 * math.pi / length
        a, b = t * speed * 2 * math.pi, t * speed * 3.1
        sin = math.sin
        pts = [QPointF(x, y0 + amp * sin(k * x + a) + amp * 0.35 * sin(k * 2.3 * x - b))
               for x in range(0, w + step, step)]
        crest = QPainterPath()
        crest.addPolygon(QPolygonF(pts))
        path = QPainterPath(crest)
        path.lineTo(w + step, h)
        path.lineTo(0, h)
        path.closeSubpath()
        return path, crest, y0 - amp * 1.4

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setClipRect(e.rect())      # cheap rectangle clip; the round corners are handled below
        t = time.monotonic() - self._t0
        # 1 px cosmetic pen: Qt's fast line path (a 1.2 px pen goes through the stroker, ~50x slower)
        crest_pen = QPen(rgba(CREAM, 28 if self.calm else 32), 1)
        crest_pen.setCosmetic(True)
        for y0, amp, length, speed, color, alpha in self._layers():
            body, crest, top = self._wave(w, h, y0, amp, length, speed, t)
            g = QLinearGradient(0, top, 0, h)
            g.setColorAt(0, rgba(color, alpha))
            g.setColorAt(1, rgba(color, alpha * 0.15))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawPath(body)
            p.setBrush(Qt.NoBrush)
            p.setPen(crest_pen)
            p.drawPath(crest)
        # the window has round corners: erase the two bottom ones. A full-window anti-aliased clip
        # path would cost more than the waves themselves.
        p.setCompositionMode(QPainter.CompositionMode_DestinationOut)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 255))
        r = 30
        for cx, sx in ((0, 1), (w, -1)):
            corner = QPainterPath()
            corner.moveTo(cx, h)
            corner.lineTo(cx, h - r)
            corner.arcTo(QRectF(cx if sx > 0 else cx - 2 * r, h - 2 * r, 2 * r, 2 * r),
                         180 if sx > 0 else 0, 90 if sx > 0 else -90)
            corner.closeSubpath()
            p.drawPath(corner)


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
        # opacity effects render their widget off-screen on every repaint: switch them off once
        # the entrance is over (the waves repaint behind these labels 20 times a second)
        for fx in self._fades:
            fx.setEnabled(ms < self.DURATION)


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
        self._f = font(T_BODY if height >= 40 else 15, QFont.DemiBold)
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

    def __init__(self, labels, height=52):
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
        self.title = hand("", 38, mix(CREAM, SAGE, 0.25))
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
    """A centred card (not a side drawer): one place to type a bill or an income by hand.
    Personal books: Bill or Income. Company books: Income only, and only with a document
    attached (company bills come in through Scan, where the PDF is the document)."""
    saved = Signal(str)          # BILL | INCOME
    W = 540
    MAX_H = 720

    def __init__(self, parent, notify):
        super().__init__(parent)
        self.notify = notify
        self._fx = QGraphicsOpacityEffect(self.sheet)
        self._fx.setEnabled(False)
        self.sheet.setGraphicsEffect(self._fx)
        self.ledger, self.mode, self.kind, self.doc = None, "personal", BILL, ""

        outer = QVBoxLayout(self.sheet)
        outer.setContentsMargins(30, 26, 30, 24)
        outer.setSpacing(12)

        head = QHBoxLayout()
        self.title = hand("New entry", 42)
        close = GlassButton("✕", height=36, px=14, circle=True)
        close.setToolTip("Close (Esc)")
        close.clicked.connect(self.close_panel)
        head.addWidget(self.title)
        head.addStretch()
        head.addWidget(close)
        outer.addLayout(head)
        self.intro = muted("", T_CAPTION + 1, SOFT)
        self.intro.setWordWrap(True)
        outer.addWidget(self.intro)

        self.kind_seg = Segmented(["Bill to pay", "Income"], height=46)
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
        self.f_amount.setFixedHeight(66)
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

        # date and category side by side; the quick dates sit right under the date
        self.c_date = caption("")
        self.f_date = line_edit("15, 15/01 or 15/01/2027")
        self.f_date.setToolTip("15 means the 15th of this month")
        chips = QHBoxLayout()
        chips.setSpacing(6)
        self.chip_a = GlassButton("", height=32, px=13, hpad=12)
        self.chip_b = GlassButton("", height=32, px=13, hpad=12)
        for c in (self.chip_a, self.chip_b):
            c.setFocusPolicy(Qt.NoFocus)
            chips.addWidget(c)
        chips.addStretch()
        self.chip_a.clicked.connect(lambda: self._chip(0))
        self.chip_b.clicked.connect(lambda: self._chip(1))
        dcol = QVBoxLayout()
        dcol.setSpacing(7)
        dcol.addWidget(self.c_date)
        dcol.addWidget(self.f_date)
        dcol.addLayout(chips)
        self.f_cat = combo([])
        ccol = QVBoxLayout()
        ccol.setSpacing(7)
        ccol.addWidget(caption("CATEGORY"))
        ccol.addWidget(self.f_cat)
        ccol.addStretch()
        two = QHBoxLayout()
        two.setSpacing(14)
        two.addLayout(dcol, 1)
        two.addLayout(ccol, 1)
        form.addLayout(two)
        form.addSpacing(6)

        self.sw = Switch()
        self.sw_label = QLabel()
        self.sw_label.setFont(font(15, QFont.Medium))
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
        self.preview.setFont(font(14, QFont.Medium))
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
        self.sw.toggled.connect(self._update_preview)
        self.f_cat.currentIndexChanged.connect(self._update_preview)

    # ----- motion: rise into the middle and fade, instead of sliding from the side -----
    def _place(self):
        par = self.rect()
        h = min(self.MAX_H, par.height() - 48)
        w = min(self.W, par.width() - 48)
        x = (par.width() - w) // 2
        y = (par.height() - h) // 2 + int((1 - self._fade) * 36)
        self.sheet.setGeometry(x, y, w, h)

    def _step(self, v):
        moving = 0.001 < v < 0.999
        self._fx.setEnabled(moving)              # off-screen rendering only while it animates
        if moving:
            self._fx.setOpacity(v)
        super()._step(v)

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
            self.intro.setText("Something to pay, or money that came in?")
        else:
            self.title.setText("Income with document")
            self.intro.setText("Company income needs its receipt or invoice attached.")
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
        self.sw.setChecked(False)
        self.sw_label.setText("Already paid" if bill else "Repeats every month")
        self.sw_help.setText("Counts as paid today" if bill else
                             "Used for the end-of-month forecast")
        self.btn_save.setText("Add bill" if bill else "Add income")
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
                where = f"in Bills, due {core.fmt_date(v['date'])} ({STATUS_LABEL[st].lower()})"
            else:
                where = "in Bills, with no due date"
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
# what people read: short everyday words instead of accounting terms
STATUS_LABEL = {finance.OVERDUE: "Late", finance.DUE_SOON: "Soon", finance.OPEN: "Later",
                finance.PAID: "Paid"}
TO_PAY = (finance.OVERDUE, finance.DUE_SOON, finance.OPEN)
FILTERS = [("To pay", TO_PAY), ("Late", finance.OVERDUE), ("Soon", finance.DUE_SOON),
           ("Paid", finance.PAID), ("All", None)]
FILTER_TIPS = ["Everything not paid yet", "Past the due date", "Due in the next 7 days",
               "Already paid", "Everything"]


class BillsPage(QWidget):
    changed = Signal()
    new_entry = Signal(str)       # ask the window to open the entry sheet
    go_scan = Signal()

    def __init__(self, ledger, mode, notify):
        super().__init__()
        self.ledger, self.mode, self.notify = ledger, mode, notify
        self.manual = finance.MANUAL_ENTRY[mode]
        self._paid = set()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        self.filter = Segmented([f[0] for f in FILTERS], height=46)
        for b, tip in zip(self.filter.buttons, FILTER_TIPS):
            b.setToolTip(tip)
        self.filter.changed.connect(lambda *_: self.refresh())
        note = None if self.manual else muted("Company bills come from scanned documents", 14)
        lay.addLayout(page_header(self.filter, note))

        inner = QVBoxLayout()
        # Personal: only what you need to decide (status, who, what for, when, how much).
        # Company keeps the document number and payment date for the books. Amount is always last.
        if self.manual:
            self.cols = ["STATUS", "NAME", "CATEGORY", "DUE", "AMOUNT"]
            self.table = make_table(self.cols, [120, 300, 170, 140, 170], right=(4,),
                                    center=(0, 3))
        else:
            self.cols = ["STATUS", "SUPPLIER", "NUMBER", "CATEGORY", "DUE", "PAID ON", "AMOUNT"]
            self.table = make_table(self.cols, [120, 280, 120, 150, 130, 130, 160], right=(6,),
                                    center=(0, 2, 4, 5))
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
        self.btn_del = ConfirmButton("Delete")
        self.btn_paid.clicked.connect(lambda: self.set_paid(True))
        self.btn_unpaid.clicked.connect(lambda: self.set_paid(False))
        self.btn_del.confirmed.connect(self.delete)
        for b in (self.btn_doc, self.btn_unpaid, self.btn_del, self.btn_paid):
            foot.addWidget(b)
        lay.addLayout(foot)
        self.refresh()

    def _status_filter(self):
        return FILTERS[max(0, self.filter.index())][1]

    def refresh(self):
        everything = self.ledger.bills()
        bills = self.ledger.bills(self._status_filter())
        self._paid = {b.id for b in everything if b.paid_on}
        paid_colors = _MUTED_ALL | {0: OK_GREEN}
        rows = []
        for b in bills:
            st = b.status()
            label = "●  " + STATUS_LABEL[st]
            due = core.fmt_date(b.due) or "—"
            if self.manual:
                vals = [label, b.supplier, b.category, due, money(b.amount)]
            else:
                vals = [label, b.supplier, b.number, b.category, due, core.fmt_date(b.paid_on),
                        money(b.amount)]
            rows.append((vals, b.id, {0: STATUS_COLOR[st]} if st != finance.PAID else paid_colors,
                         b.source))
        fill_table(self.table, rows)
        for r, b in enumerate(bills):                   # notes: on hover, not as a column
            if b.notes:
                self.table.item(r, 1).setToolTip(b.notes)
        # counts on the filter pills: the page explains itself
        counts = {s: 0 for s in (finance.OVERDUE, finance.DUE_SOON, finance.OPEN, finance.PAID)}
        for b in everything:
            counts[b.status()] += 1
        to_pay = sum(counts[s] for s in TO_PAY)
        for i, n in enumerate((to_pay, counts[finance.OVERDUE], counts[finance.DUE_SOON])):
            self.filter.set_badge(i, str(n) if n else "")

        n = len(bills)
        total = sum(b.amount for b in bills)
        self.total.setText(f"{money(total)}  ·  {n} bill{'s' if n != 1 else ''}" if n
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
        paid = self._paid
        self.btn_paid.setVisible(bool(ids - paid))
        self.btn_unpaid.setVisible(bool(ids & paid))
        self.btn_del.setVisible(bool(ids))
        self.btn_doc.setVisible(bool(selected_docs(self.table)))
        if ids:
            self.hint.setText(f"{len(ids)} selected")
        else:
            self.hint.setText("Click a bill to pay or delete it · double-click marks it paid")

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
        self.context.setFixedHeight(46)               # same height as the Bills filter row
        lay.addLayout(page_header(self.context, None))

        inner = QVBoxLayout()
        heads = ["DATE", "FROM", "CATEGORY", "MONTHLY"]
        widths = [140, 300, 170, 120]
        if not self.manual:
            heads.append("DOCUMENT")
            widths.append(220)
        heads.append("AMOUNT")
        widths.append(170)
        self.amount_col = len(heads) - 1
        self.table = make_table(heads, widths, right=(self.amount_col,), center=(0, 3))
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
        self.btn_del = ConfirmButton("Delete")
        self.btn_del.confirmed.connect(self.delete)
        foot.addWidget(self.btn_doc)
        foot.addWidget(self.btn_del)
        lay.addLayout(foot)
        self.refresh()

    def refresh(self):
        items = self.ledger.incomes()
        green = {self.amount_col: OK_GREEN}
        rows = []
        for i in items:
            vals = [core.fmt_date(i.received), i.source, i.category, "↻ yes" if i.recurring else ""]
            if not self.manual:
                vals.append(os.path.basename(i.document) or "—")
            vals.append(money(i.amount))
            rows.append((vals, i.id, green, i.document))
        fill_table(self.table, rows)
        for r, i in enumerate(items):
            if i.notes:
                self.table.item(r, 1).setToolTip(i.notes)
        today = date.today()
        month = sum(i.amount for i in items if (i.received.year, i.received.month)
                    == (today.year, today.month))
        names = list(dict.fromkeys(i.source for i in items if i.recurring))
        rec = len(names)
        self.context.setText((f"{names[0]} repeats every month" if rec == 1 else
                              f"{rec} incomes repeat every month") if rec else
                             "Tip: mark your salary as monthly to see what's left at month end")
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
        self.btn_doc.setVisible(bool(selected_docs(self.table)))
        if n:
            self.hint.setText(f"{n} selected")
        else:
            self.hint.setText("Click an entry to delete it" if self.manual else
                              "Click an entry to open its document or delete it")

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
class StatCard(HoverMixin, GlassCard):
    """Number tile. A tile with a target is a shortcut: click it to open that tab."""
    clicked = Signal()

    def __init__(self, label, link=None):
        super().__init__()
        self._init_hover()
        self.link = link
        if link:
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip(f"Open {link}")
        self.setMinimumHeight(132)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 20, 26, 20)
        lay.setSpacing(4)
        self.l = caption(label.upper())
        self.l.setStyleSheet(f"color: {MUTED.name()};")
        lay.addWidget(self.l)
        self.v = QLabel("")
        self.v.setFont(font(30, QFont.Bold))
        self.s = QLabel("")
        self.s.setFont(font(T_CAPTION, QFont.Medium))
        self.s.setStyleSheet(f"color: {SOFT.name()};")
        lay.addWidget(self.v)
        lay.addWidget(self.s)
        lay.addStretch()

    def set(self, value, sub="", color=CREAM):
        self.v.setText(value)
        self.v.setStyleSheet(f"color: {color.name()};")
        self.s.setText(sub)

    def mouseReleaseEvent(self, e):
        if self.link and e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def enterEvent(self, e):
        if self.link:
            super().enterEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.link:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        x, y = self.width() - 30, 31                      # chevron: "this opens something"
        p.setPen(QPen(rgba(CREAM, 90 + 120 * self._hover), 1.8, Qt.SolidLine, Qt.RoundCap,
                      Qt.RoundJoin))
        p.drawLine(QPointF(x - 4, y - 5), QPointF(x + 1, y))
        p.drawLine(QPointF(x - 4, y + 5), QPointF(x + 1, y))
        if self._hover > 0.01:
            p.setPen(QPen(rgba(CREAM, 70 * self._hover), 1.3))
            p.setBrush(rgba(CREAM, 10 * self._hover))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), self.radius, self.radius)


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def nice_ceiling(v):
    """Round an axis top up to a tidy number (4 gridlines then land on round values)."""
    if v <= 0:
        return 1.0
    mag = 10 ** math.floor(math.log10(v))
    for step in (1, 1.2, 1.6, 2, 2.4, 3, 4, 5, 6, 8, 10):
        if v <= step * mag:
            return step * mag
    return 10 * mag


def short_money(v):
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f}M".replace(".0M", "M").replace(".", ",")
    if v >= 1000:
        return f"{v / 1000:.1f}k".replace(".0k", "k").replace(".", ",")
    return f"{v:.0f}"


def smooth_path(pts, top, bottom):
    """Catmull-Rom through the points as cubic Béziers. Control points are clamped to the plot,
    so a curve between two close values never dips below zero."""
    path = QPainterPath(pts[0])
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = QPointF(p1.x() + (p2.x() - p0.x()) / 6, p1.y() + (p2.y() - p0.y()) / 6)
        c2 = QPointF(p2.x() - (p3.x() - p1.x()) / 6, p2.y() - (p3.y() - p1.y()) / 6)
        for c in (c1, c2):
            c.setY(min(bottom, max(top, c.y())))
        path.cubicTo(c1, c2, p2)
    return path


class MoneyChart(QWidget):
    """Money in vs bills paid, month by month: two smooth areas instead of bars.
    Hover a month to read its numbers; the current month is marked; the curves grow in."""

    IN, OUT = OK_GREEN, CREAM

    def __init__(self):
        super().__init__()
        self.data = []
        self.hover = -1
        self.grow = 1.0
        self.setMinimumHeight(220)
        self.setMouseTracking(True)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(700)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(lambda v: (setattr(self, "grow", v), self.update()))

    def set_data(self, data):
        changed = data != self.data
        self.data = data
        if changed:
            self._anim.stop()
            self._anim.start()
        self.update()

    # geometry
    def _plot(self):
        return QRectF(self.rect()).adjusted(58, 44, -18, -34)

    def _xs(self, plot):
        n = len(self.data)
        if n == 1:
            return [plot.center().x()]
        left, width = plot.left() + 22, plot.width() - 44      # room for the edge labels
        return [left + width * k / (n - 1) for k in range(n)]

    def mouseMoveEvent(self, e):
        if not self.data:
            return
        plot = self._plot()
        xs = self._xs(plot)
        x = e.position().x()
        k = min(range(len(xs)), key=lambda i: abs(xs[i] - x))
        if k != self.hover:
            self.hover = k
            self.update()

    def leaveEvent(self, e):
        self.hover = -1
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        plot = self._plot()

        # legend, top right, in plain words
        p.setFont(font(T_CAPTION, QFont.DemiBold))
        lx = self.width() - 18
        for color, label in ((self.OUT, "Bills paid"), (self.IN, "Money in")):
            tw = QFontMetrics(p.font()).horizontalAdvance(label)
            lx -= tw
            p.setPen(SOFT)
            p.drawText(QRectF(lx, 6, tw + 2, 22), Qt.AlignLeft | Qt.AlignVCenter, label)
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawEllipse(QPointF(lx - 10, 17), 4.5, 4.5)
            lx -= 34

        if not self.data or not any(i or o for _, i, o in self.data):
            p.setPen(MUTED)
            p.setFont(font(T_BODY))
            p.drawText(plot, Qt.AlignCenter | Qt.TextWordWrap,
                       "Your months show up here as money comes in and bills get paid")
            return

        top_v = nice_ceiling(max(max(i, o) for _, i, o in self.data) * 1.08)
        # gridlines + axis values
        p.setFont(font(12, QFont.Medium))
        for k in range(5):
            v = top_v * k / 4
            y = plot.bottom() - plot.height() * k / 4
            p.setPen(QPen(rgba(CREAM, 26 if k else 40), 1, Qt.SolidLine if not k else Qt.DotLine))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(MUTED)
            p.drawText(QRectF(0, y - 10, plot.left() - 12, 20), Qt.AlignRight | Qt.AlignVCenter,
                       short_money(v))

        xs = self._xs(plot)

        def y_of(v):
            return plot.bottom() - plot.height() * (v / top_v) * self.grow

        series = ((self.OUT, [o for _, _, o in self.data], 34, 1.8),
                  (self.IN, [i for _, i, _ in self.data], 70, 2.6))
        for color, vals, fill_a, width in series:          # paid underneath, income on top
            pts = [QPointF(x, y_of(v)) for x, v in zip(xs, vals)]
            if len(pts) == 1:
                pts = [QPointF(plot.left(), pts[0].y()), QPointF(plot.right(), pts[0].y())]
            line = smooth_path(pts, plot.top(), plot.bottom())
            area = QPainterPath(line)
            area.lineTo(pts[-1].x(), plot.bottom())
            area.lineTo(pts[0].x(), plot.bottom())
            area.closeSubpath()
            g = QLinearGradient(0, plot.top(), 0, plot.bottom())
            g.setColorAt(0, rgba(color, fill_a))
            g.setColorAt(1, rgba(color, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawPath(area)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(line)

        # month labels; the current month in full colour
        p.setFont(font(T_CAPTION, QFont.DemiBold))
        last = len(self.data) - 1
        for k, (label, _, _) in enumerate(self.data):
            mm = int(label.split("/")[0])
            p.setPen(CREAM if k in (last, self.hover) else MUTED)
            p.setFont(font(T_CAPTION, QFont.Bold if k == last else QFont.DemiBold))
            p.drawText(QRectF(xs[k] - 40, plot.bottom() + 8, 80, 20), Qt.AlignCenter,
                       "This month" if k == last else MONTHS[mm - 1])

        # dots: every month small, the hovered (or current) one with a halo
        focus = self.hover if self.hover >= 0 else last
        for color, vals, *_ in series:
            for k, v in enumerate(vals):
                c = QPointF(xs[k], y_of(v))
                p.setPen(Qt.NoPen)
                if k == focus:
                    p.setBrush(rgba(color, 55))
                    p.drawEllipse(c, 10, 10)
                    p.setBrush(color)
                    p.drawEllipse(c, 5, 5)
                else:
                    p.setBrush(INK)
                    p.drawEllipse(c, 3.6, 3.6)
                    p.setPen(QPen(color, 1.6))
                    p.drawEllipse(c, 3.6, 3.6)

        # the focused month, spelled out
        label, inc, out = self.data[focus]
        mm, yy = label.split("/")
        net = inc - out
        lines = [(f"{MONTHS[int(mm) - 1]} {yy}", CREAM, QFont.Bold),
                 (f"In  {money(inc)}", self.IN, QFont.DemiBold),
                 (f"Paid  {money(out)}", SOFT, QFont.DemiBold),
                 (("Left  " if net >= 0 else "Short  ") + money(abs(net)),
                  CREAM if net >= 0 else DANGER, QFont.DemiBold)]
        fm = QFontMetrics(font(13, QFont.DemiBold))
        bw = max(fm.horizontalAdvance(t) for t, *_ in lines) + 28
        bh = 18 * len(lines) + 16
        bx = xs[focus] + 16 if xs[focus] + 16 + bw < plot.right() else xs[focus] - 16 - bw
        by = plot.top() + 4
        if self.hover >= 0:
            p.setPen(QPen(rgba(CREAM, 50), 1, Qt.DashLine))
            p.drawLine(QPointF(xs[focus], plot.top()), QPointF(xs[focus], plot.bottom()))
        box = QRectF(bx, by, bw, bh)
        p.setPen(QPen(rgba(CREAM, 40), 1))
        p.setBrush(rgba(INK, 225))
        p.drawRoundedRect(box, 14, 14)
        y = by + 8
        for text, color, weight in lines:
            p.setFont(font(13, weight))
            p.setPen(color)
            p.drawText(QRectF(bx + 14, y, bw - 20, 18), Qt.AlignLeft | Qt.AlignVCenter, text)
            y += 18


class OverviewPage(QWidget):
    changed = Signal()
    go_bills = Signal()
    go_income = Signal()

    def __init__(self, ledger, mode, notify):
        super().__init__()
        self.ledger, self.mode, self.notify = ledger, mode, notify
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(18)

        grid = QGridLayout()
        grid.setSpacing(18)
        self.c_bal = StatCard("You have now")
        self.c_month = StatCard("This month", link="Income")
        self.c_open = StatCard("Still to pay", link="Bills")
        self.c_proj = StatCard("Left at month end")
        self.c_month.clicked.connect(self.go_income.emit)
        self.c_open.clicked.connect(self.go_bills.emit)
        for i, c in enumerate((self.c_bal, self.c_month, self.c_open, self.c_proj)):
            grid.addWidget(c, 0, i)
        lay.addLayout(grid)

        row = QHBoxLayout()
        row.setSpacing(18)
        chart_l = QVBoxLayout()
        chart_l.setSpacing(0)
        self.chart = MoneyChart()
        self.chart_title = hand("Your last 6 months", 30, self.chart.IN)
        self.chart_title.setParent(self.chart)            # sits over the chart, top left
        self.chart_title.move(0, -4)
        chart_l.addWidget(self.chart, 1)
        row.addWidget(card(chart_l, (24, 18, 24, 14)), 3)

        up_l = QVBoxLayout()
        up_l.setSpacing(8)
        up_l.addWidget(hand("Coming up", 30, mix(CREAM, SAGE, 0.25)))
        self.upcoming = QVBoxLayout()
        self.upcoming.setSpacing(6)
        up_l.addLayout(self.upcoming)
        up_l.addStretch()
        see = GlassButton("See all bills", height=40, px=14)
        see.clicked.connect(self.go_bills.emit)
        up_l.addWidget(see, 0, Qt.AlignLeft)
        row.addWidget(card(up_l, (24, 18, 24, 18)), 2)
        lay.addLayout(row, 1)

        ob = QHBoxLayout()                               # one line, no captions above fields
        ob.setSpacing(12)
        ob_l = QLabel("Money you started with")
        ob_l.setFont(font(15, QFont.Medium))
        ob_l.setStyleSheet(f"color: {SOFT.name()};")
        self.f_open = line_edit("0,00", 170)
        self.f_open.setToolTip("What you had before you began tracking in Synvox")
        self.f_open.returnPressed.connect(self.save_opening)
        btn = GlassButton("Save")
        btn.clicked.connect(self.save_opening)
        ob.addWidget(ob_l)
        ob.addWidget(self.f_open)
        ob.addWidget(btn)
        ob.addStretch()
        self.btn_xlsx = GlassButton("Export to Excel")
        self.btn_xlsx.setToolTip("Bills, income and a summary in one .xlsx file")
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

    def _clear_upcoming(self):
        while self.upcoming.count():
            w = self.upcoming.takeAt(0).widget()
            if w:
                w.hide()                  # deleteLater waits for the event loop: don't paint it meanwhile
                w.deleteLater()

    def refresh(self):
        s = self.ledger.summary()
        self.f_open.setText(core.fmt_money(s.opening))
        self.c_bal.set(money(s.balance), "everything in, minus what you paid",
                       DANGER if s.balance < 0 else CREAM)
        net = s.month_income - s.month_paid
        self.c_month.set(("+" if net >= 0 else "") + money(net),
                         f"{money(s.month_income)} in  ·  {money(s.month_paid)} paid",
                         OK_GREEN if net >= 0 else DANGER)
        if s.overdue_count:
            sub = f"{s.overdue_count} late · {money(s.overdue_total)}"
            color = DANGER
        elif s.due_soon_count:
            sub = f"{s.due_soon_count} due this week"
            color = CREAM_HI
        else:
            sub, color = "Nothing urgent", CREAM
        self.c_open.set(money(s.open_total), sub, color)
        self.c_proj.set(money(s.projected), "if you pay this month's bills",
                        DANGER if s.projected < 0 else CREAM)
        self.chart.set_data(self.ledger.monthly(6))

        self._clear_upcoming()
        todo = self.ledger.bills((finance.OVERDUE, finance.DUE_SOON, finance.OPEN))[:6]
        if not todo:
            empty = ("No open bills. Press ＋ New to add one." if finance.MANUAL_ENTRY[self.mode]
                     else "No open bills. Scanned invoices show up here.")
            l = muted(empty, T_BODY)
            l.setWordWrap(True)
            self.upcoming.addWidget(l)
        for b in todo:
            st = b.status()
            l = QLabel()
            l.setTextFormat(Qt.RichText)
            l.setFont(font(15))
            due = core.fmt_date(b.due) or "no date"
            l.setText(f"<span style='color:{STATUS_COLOR[st].name()}'>●</span>&nbsp; "
                      f"<span style='color:{CREAM.name()}'>{b.supplier[:28]}</span>"
                      f"<span style='color:{MUTED.name()}'> · {due}</span>"
                      f"<span style='color:{SOFT.name()}'> · {money(b.amount)}</span>")
            self.upcoming.addWidget(l)
