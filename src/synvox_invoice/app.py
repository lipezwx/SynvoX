import dataclasses
import math
import os
import threading
import time
from datetime import datetime

from PySide6.QtCore import (QEasingCurve, QEvent, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, QSize,
                            Qt, QTimer, QVariantAnimation, Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QImage, QKeySequence, QLinearGradient,
                           QPainter, QPainterPath, QPen, QRadialGradient, QShortcut)
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QApplication, QComboBox, QLayout,
                               QSizePolicy,
                               QFileDialog, QFrame, QGraphicsDropShadowEffect,
                               QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSizeGrip, QStackedWidget, QStyledItemDelegate, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from . import APP_NAME, __version__, ai_vision, core, ocr, paths, winfx
from .theme import (BTN_H, CREAM, CREAM_DIM, CREAM_HI, DANGER, FIELD_H, FOREST, FOREST_DEEP, INK,
                    MUTED, R_BTN, R_CARD, R_WIN, SAGE, SOFT, STYLE, SURFACE, T_BODY, T_CAPTION, T_LARGE, T_TITLE, css,
                    font, hand_font, mix, px, rgba)

TIPOS = ["NF", "CTE", "Serviço", "Fatura"]


# =====================
# SYNVOX MARK (vector, drawn at any size)
# =====================
def mark_path(cx, cy, r):
    """The Synvox 'S': two stacked arcs, one continuous stroke. r = radius of each arc."""
    upper = QRectF(cx - r, cy - 2 * r, 2 * r, 2 * r)
    lower = QRectF(cx - r, cy, 2 * r, 2 * r)
    p = QPainterPath()
    p.arcMoveTo(upper, 30)
    p.arcTo(upper, 30, 240)      # up and over to the left, ends at the middle
    p.arcTo(lower, 90, -240)     # down and round to the right, ends bottom-left
    return p


class LogoMark(QWidget):
    """Rounded square frame + S mark + SYNVOX wordmark."""

    def __init__(self, height=56):
        super().__init__()
        self._h = height
        self._word_font = font(int(height * 0.50), QFont.Black)
        text_w = QFontMetrics(self._word_font).horizontalAdvance("SYNVOX")
        self.setFixedSize(int(height * 1.22 + text_w + 6), height)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self._h
        frame = QRectF(1.5, 1.5, h - 3, h - 3)
        p.setPen(QPen(CREAM, max(2.0, h * 0.045)))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(frame, h * 0.24, h * 0.24)

        r = h * 0.14
        pen = QPen(CREAM, h * 0.075, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.drawPath(mark_path(h / 2, h / 2, r))

        p.setPen(CREAM)
        p.setFont(self._word_font)
        p.drawText(QRectF(h + h * 0.22, 0, self.width() - h, h), Qt.AlignLeft | Qt.AlignVCenter,
                   "SYNVOX")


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

    def _go(self, end, ms=160):
        if self._hover_anim:
            self._hover_anim.stop()
        a = QVariantAnimation(self)
        a.setStartValue(float(self._hover))
        a.setEndValue(float(end))
        a.setDuration(ms)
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
    """Pill button. kind='glass' is translucent, kind='primary' is solid cream with a soft glow,
    kind='danger' is a terracotta wash (used only while a delete waits for its confirmation)."""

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

        self._fx = QGraphicsDropShadowEffect(self)
        if kind == "primary":
            self._fx.setColor(rgba(SAGE, 70))
            self._fx.setOffset(0, 3)
            self._blur = 18
        else:
            self._fx.setColor(QColor(0, 0, 0, 70))
            self._fx.setOffset(0, 2)
            self._blur = 10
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

    def _on_hover(self, v):
        self._fx.setBlurRadius(self._blur + 8 * v)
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
            p.scale(0.97, 0.97)
            p.translate(-c)
        if not self.isEnabled():
            p.setOpacity(0.38)
        r = rect.height() / 2 if self._circle else R_BTN

        if self.kind == "primary":
            fill = CREAM_DIM if self.isDown() else mix(CREAM, CREAM_HI, h)
            p.setPen(Qt.NoPen)
            p.setBrush(fill)
            p.drawRoundedRect(rect, r, r)
            sheen = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            sheen.setColorAt(0, QColor(255, 255, 255, 60))
            sheen.setColorAt(0.55, QColor(255, 255, 255, 0))
            p.setBrush(sheen)
            p.drawRoundedRect(rect, r, r)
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
            ring = QPen(rgba(SAGE, 200), 2)
            p.setPen(ring)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect.adjusted(-1.5, -1.5, 1.5, 1.5), r + 1.5, r + 1.5)

        p.setPen(text_color)
        p.setFont(self._font)
        p.drawText(rect, Qt.AlignCenter, self.text())


class Switch(HoverMixin, QAbstractButton):
    """iOS-style toggle. On = cream track with an ink knob, off = glass track."""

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
        a.setDuration(200)
        a.setEasingCurve(QEasingCurve.OutCubic)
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
        h, k = self._hover, self._pos
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        r = rect.height() / 2

        track = QRectF(rect)
        off_fill = glass_fill(track, h, top=40, bottom=24, lift=20)
        p.setPen(glass_edge(track, h))
        p.setBrush(off_fill)
        p.drawRoundedRect(track, r, r)
        if k > 0:
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(mix(SAGE, CREAM, 0.15 * h), 255 * k))
            p.drawRoundedRect(track, r, r)

        pad = 4
        d = rect.height() - 2 * pad
        x = rect.left() + pad + (rect.width() - 2 * pad - d) * k
        knob = QRectF(x, rect.top() + pad, d, d)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(knob.translated(0, 1.5))
        p.setBrush(CREAM)
        p.drawEllipse(knob)

        if self._kb_focus:
            p.setPen(QPen(rgba(SAGE, 200), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect.adjusted(-1.5, -1.5, 1.5, 1.5), r + 1.5, r + 1.5)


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


def paint_acrylic(widget, p, path, tint_alpha=205, veil=10):
    """Fill `path` (widget coordinates) with acrylic: the window backdrop, heavily blurred,
    under an ink tint, a faint mist veil and grain."""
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


class FlowLayout(QLayout):
    """Lays widgets out left to right and wraps to a new line when the row is full,
    so a toolbar never runs off the side of a narrow window."""

    def __init__(self, hspacing=18, vspacing=12):
        super().__init__()
        self._items, self._h, self._v = [], hspacing, vspacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._place(QRect(0, 0, w, 0), dry=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, dry=False)
        host = self.parentWidget()                  # never let a short window squash a wrapped row
        need = self.heightForWidth(rect.width())
        if host is not None and host.minimumHeight() != need:
            host.setMinimumHeight(need)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        return size

    def _place(self, rect, dry):
        x, y, line_h = rect.x(), rect.y(), 0
        for it in self._items:
            if it.widget() is not None and it.widget().isHidden():   # hidden on purpose
                continue
            hint = it.sizeHint()
            if x + hint.width() > rect.right() + 1 and line_h > 0:
                x, y = rect.x(), y + line_h + self._v
                line_h = 0
            if not dry:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._h
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y()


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
        p.setPen(glass_edge(rect, 0, top=78, bottom=22))
        p.drawRoundedRect(rect, self.radius, self.radius)


# =====================
# DROP ZONE
# =====================
class DropZone(HoverMixin, QWidget):
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedHeight(124)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._init_hover()
        self._busy = False
        self._busy_left = 0
        self.busy_title = "Reading PDFs…"
        self._spin = 0
        self._spinner = QTimer(self)
        self._spinner.timeout.connect(self._tick)

    def _tick(self):
        self._spin = (self._spin + 9) % 360
        self.update()

    def set_drag(self, on):
        self._go(1 if on else 0, 180)

    def set_busy(self, on, left=0):
        self._busy = on
        self._busy_left = left
        if on and not self._spinner.isActive():
            self._spinner.start(30)
        elif not on:
            self._spinner.stop()
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self._hover
        rect = QRectF(self.rect()).adjusted(6, 6, -6, -6)
        radius = R_CARD + 4

        # soft halo, grows when hovered or when a file is dragged over
        p.setPen(Qt.NoPen)
        for i in range(1, 5):
            p.setBrush(rgba(CREAM, 16 * h * (5 - i) / 4))
            p.drawRoundedRect(rect.adjusted(-i * 2, -i * 2, i * 2, i * 2), radius + i * 2, radius + i * 2)

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        paint_acrylic(self, p, path, tint_alpha=130, veil=16 + int(22 * h))
        p.setBrush(Qt.NoBrush)
        p.setPen(glass_edge(rect, h, width=1.4, top=70, bottom=18))
        p.drawRoundedRect(rect, radius, radius)

        # icon bubble (smaller when the zone is short)
        size = min(64, rect.height() - 24)
        bx, by = rect.left() + 28, rect.center().y() - size / 2
        bubble = QRectF(bx, by, size, size)
        p.setPen(Qt.NoPen)
        p.setBrush(SAGE if (h > 0.5 or self._busy) else rgba(CREAM, 34))
        p.drawEllipse(bubble)
        ink_on = h > 0.5 or self._busy
        pen = QPen(INK if ink_on else CREAM, 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        mx, my = bubble.center().x(), bubble.center().y()
        if self._busy:
            ring = bubble.adjusted(17, 17, -17, -17)
            p.setPen(QPen(rgba(INK, 55), 3.2))
            p.drawEllipse(ring)
            p.setPen(pen)
            p.drawArc(ring, int(-self._spin * 16), 100 * 16)
        else:
            p.drawLine(QPointF(mx, my + 12), QPointF(mx, my - 12))
            p.drawLine(QPointF(mx - 10, my - 2), QPointF(mx, my - 12))
            p.drawLine(QPointF(mx + 10, my - 2), QPointF(mx, my - 12))

        tx = bx + size + 24
        if self._busy:
            title = self.busy_title
            sub = (f"{self._busy_left} left · this only takes a moment" if self._busy_left
                   else "Almost there")
        else:
            title = "Drop invoice PDFs here"
            sub = "or click to browse · several files at once are fine"
        p.setPen(CREAM)
        p.setFont(font(T_TITLE, QFont.DemiBold))
        p.drawText(QRectF(tx, rect.center().y() - 34, rect.right() - tx - 16, 34),
                   Qt.AlignLeft | Qt.AlignVCenter, title)
        p.setPen(SOFT)
        p.setFont(font(T_BODY))
        p.drawText(QRectF(tx, rect.center().y() + 2, rect.right() - tx - 16, 26),
                   Qt.AlignLeft | Qt.AlignVCenter, sub)

        if self._kb_focus:
            p.setPen(QPen(rgba(SAGE, 200), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect.adjusted(-3, -3, 3, 3), radius + 3, radius + 3)


# =====================
# LIST ROWS
# =====================
FLAG_ROLE = Qt.UserRole + 1       # True on a required cell that is still empty


class RowDelegate(QStyledItemDelegate):
    """Hairline between rows, and a soft rounded red wash on required cells that are empty."""

    def paint(self, painter, option, index):
        if index.data(FLAG_ROLE):
            painter.save()
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(rgba(DANGER, 105))
            painter.drawRoundedRect(QRectF(option.rect).adjusted(6, 9, -6, -9), 12, 12)
            painter.restore()
        super().paint(painter, option, index)
        painter.save()
        painter.setPen(rgba(CREAM, 30))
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
        title = self.title = QLabel("No invoices yet")
        title.setAlignment(Qt.AlignCenter)
        title.setFont(hand_font(40))
        title.setStyleSheet(f"color: {SAGE.name()};")
        sub = QLabel("Drop PDFs above and they will show up here to review.")
        sub.setAlignment(Qt.AlignCenter)
        sub.setFont(font(T_BODY))
        sub.setStyleSheet(f"color: {MUTED.name()};")
        lay.addWidget(title)
        lay.addWidget(sub)

    def resizeEvent(self, e):
        self.title.setVisible(self.height() >= 130)       # short list: just the sentence
        super().resizeEvent(e)


# =====================
# TOAST
# =====================
class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFont(font(T_BODY, QFont.Medium))
        self.fx = QGraphicsOpacityEffect(self)
        self.fx.setOpacity(0)
        self.setGraphicsEffect(self.fx)
        self.anim = QPropertyAnimation(self.fx, b"opacity", self)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(lambda: self._fade(0.0, 300))
        self.hide()

    def _fade(self, end, ms):
        self.anim.stop()
        self.anim.setStartValue(self.fx.opacity())
        self.anim.setEndValue(end)
        self.anim.setDuration(ms)
        self.anim.start()

    def show_message(self, text, error=False, ms=3200):
        border = DANGER.name() if error else css(CREAM, 0.30)
        self.setStyleSheet(f"""
            QLabel {{
                background: rgba(18,26,22,236); color: {CREAM.name()};
                border: 1px solid {border}; border-radius: 12px; padding: 12px 22px;
            }}
        """)
        self.setText(text)
        self.setMaximumWidth(max(320, self.parentWidget().width() - 160))
        self.setWordWrap(False)
        self.adjustSize()
        par = self.parentWidget()
        self.move((par.width() - self.width()) // 2, par.height() - 150)
        self.show()
        self.raise_()
        self._fade(1.0, 180)
        self.timer.start(ms)


# =====================
# AI READER PANEL (floating sheet)
# =====================
class ReaderChip(HoverMixin, QAbstractButton):
    """Shows which reader scans the PDFs (AI model or local OCR); click to change it."""

    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedHeight(FIELD_H)
        self._init_hover()
        self.ai, self.title, self.sub = False, "", ""

    def set_state(self, ai, title, sub):
        self.ai, self.title, self.sub = ai, title, sub
        w = max(QFontMetrics(font(15, QFont.DemiBold)).horizontalAdvance(title),
                QFontMetrics(font(12)).horizontalAdvance(sub))
        self.setFixedWidth(w + 92)
        self.update()

    def sizeHint(self):
        return QSize(self.width(), FIELD_H)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self._hover
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        r = R_BTN
        p.setBrush(glass_fill(rect, h, top=26, bottom=12, lift=26))
        p.setPen(glass_edge(rect, h))
        p.drawRoundedRect(rect, r, r)
        # status dot: sage + halo when the AI is live
        c = QPointF(rect.left() + 24, rect.center().y())
        if self.ai:
            p.setPen(Qt.NoPen)
            p.setBrush(rgba(SAGE, 60))
            p.drawEllipse(c, 9, 9)
        p.setPen(Qt.NoPen)
        p.setBrush(SAGE if self.ai else rgba(CREAM, 120))
        p.drawEllipse(c, 4.5, 4.5)
        tx = rect.left() + 44
        p.setPen(CREAM)
        p.setFont(font(15, QFont.DemiBold))
        p.drawText(QRectF(tx, rect.top() + 4, rect.width() - 70, 21), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setPen(MUTED)
        p.setFont(font(12))
        p.drawText(QRectF(tx, rect.top() + 23, rect.width() - 70, 17), Qt.AlignLeft | Qt.AlignVCenter, self.sub)
        p.setPen(QPen(rgba(CREAM, 150 + 90 * h), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        x, y = rect.right() - 24, rect.center().y()
        p.drawLine(QPointF(x - 4, y - 4), QPointF(x, y))
        p.drawLine(QPointF(x - 4, y + 4), QPointF(x, y))
        if self._kb_focus:
            p.setPen(QPen(rgba(SAGE, 200), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect.adjusted(-1.5, -1.5, 1.5, 1.5), r + 1.5, r + 1.5)


class Sheet(GlassCard):
    radius = R_CARD + 4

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
    """Overlay: dimmed scrim + a floating acrylic sheet, centred, rising gently into place.
    Every panel in the app (reader settings, new entry) moves and closes the same way:
    Esc or a click on the dimmed area closes it."""
    W = px(470)
    closed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.hide()
        self._fade = 0.0
        self.sheet = Sheet(self)
        self._fx = QGraphicsOpacityEffect(self.sheet)
        self.sheet.setGraphicsEffect(self._fx)
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def show_panel(self):
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self._animate(1.0, 260)

    def close_panel(self):
        self._animate(0.0, 200)

    def _animate(self, end, ms):
        self._anim.stop()
        self._anim.setStartValue(self._fade)
        self._anim.setEndValue(end)
        self._anim.setDuration(ms)
        self._anim.start()

    def _step(self, v):
        self._fade = v
        self._place()
        self.update()
        if v <= 0.001 and self._anim.endValue() == 0.0:
            self.hide()
            self.closed.emit()

    MAX_H = px(760)

    def _place(self):
        m = 24
        h = min(self.height() - 2 * m, self.MAX_H)
        x = (self.width() - self.W) // 2
        y = (self.height() - h) // 2 + int((1 - self._fade) * 36)     # rises 36 px as it fades in
        self.sheet.setGeometry(x, y, self.W, h)
        if self._fx is not None:
            self._fx.setOpacity(self._fade)
            self._fx.setEnabled(self._fade < 0.999)                    # no effect cost once shown

    def resizeEvent(self, e):
        self._place()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), R_WIN, R_WIN)
        p.fillPath(clip, rgba(INK, 120 * self._fade))
        # shadow under the sheet
        r = QRectF(self.sheet.geometry())
        p.setPen(Qt.NoPen)
        for i in range(10, 0, -1):
            p.setBrush(QColor(0, 0, 0, int(9 * self._fade)))
            p.drawRoundedRect(r.adjusted(-i * 2, -i * 2 + 10, i * 2, i * 2 + 10), R_CARD + i * 2, R_CARD + i * 2)

    def mousePressEvent(self, e):
        if not self.sheet.geometry().contains(e.position().toPoint()):
            self.close_panel()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_panel()
        else:
            super().keyPressEvent(e)


class AiPanel(SidePanel):
    saved = Signal()
    _tested = Signal(bool, str)
    _models = Signal(list, str)

    def __init__(self, parent):
        super().__init__(parent)
        lay = QVBoxLayout(self.sheet)
        lay.setContentsMargins(30, 26, 30, 26)
        lay.setSpacing(12)

        head = QHBoxLayout()
        title = QLabel("Invoice reader")
        title.setFont(font(T_TITLE, QFont.Bold))
        title.setStyleSheet(f"color: {CREAM.name()};")
        close = GlassButton("✕", height=36, px=14, circle=True)
        close.clicked.connect(self.close_panel)
        head.addWidget(title)
        head.addStretch()
        head.addWidget(close)
        lay.addLayout(head)
        sub = QLabel("A vision AI model reads the page like a person does: layout, stamps, handwriting "
                     "and low-quality scans. Much more accurate than OCR + rules.")
        sub.setWordWrap(True)
        sub.setFont(font(T_CAPTION))
        sub.setStyleSheet(f"color: {SOFT.name()};")
        lay.addWidget(sub)
        lay.addSpacing(4)

        def caption(text):
            l = QLabel(text)
            l.setFont(font(T_CAPTION - 1, QFont.DemiBold))
            l.setStyleSheet(f"color: {MUTED.name()}; padding-left: 6px; letter-spacing: 1px;")
            return l

        def switch_row(text, sw):
            row = QHBoxLayout()
            lbl = QLabel(text)
            lbl.setFont(font(15, QFont.Medium))
            lbl.setStyleSheet(f"color: {CREAM.name()};")
            row.addWidget(lbl)
            row.addStretch()
            row.addWidget(sw)
            return row

        self.sw_ai = Switch()
        lay.addLayout(switch_row("Read invoices with AI", self.sw_ai))

        lay.addWidget(caption("PROVIDER"))
        self.cb_provider = QComboBox()
        for key, prov in ai_vision.PROVIDERS.items():
            self.cb_provider.addItem(prov["label"], key)
        lay.addWidget(self.cb_provider)

        lay.addWidget(caption("MODEL"))
        mrow = QHBoxLayout()
        mrow.setSpacing(8)
        self.cb_model = QComboBox()
        self.cb_model.setEditable(True)
        self.cb_model.setInsertPolicy(QComboBox.NoInsert)
        self.btn_fetch = GlassButton("↻", height=FIELD_H, px=17, circle=True)
        self.btn_fetch.setToolTip("Load the vision models this provider offers")
        mrow.addWidget(self.cb_model, 1)
        mrow.addWidget(self.btn_fetch)
        lay.addLayout(mrow)

        self.lbl_key = caption("API KEY")
        lay.addWidget(self.lbl_key)
        self.in_key = QLineEdit()
        self.in_key.setEchoMode(QLineEdit.Password)
        lay.addWidget(self.in_key)

        self.lbl_url = caption("SERVER ADDRESS")
        lay.addWidget(self.lbl_url)
        self.in_url = QLineEdit()
        self.in_url.setPlaceholderText("http://localhost:1234/v1")
        lay.addWidget(self.in_url)

        lay.addSpacing(6)
        self.sw_fallback = Switch()
        lay.addLayout(switch_row("Use local OCR if the AI fails", self.sw_fallback))
        self.sw_acrylic = Switch()
        lay.addLayout(switch_row("Acrylic window (Windows)", self.sw_acrylic))
        self.sw_acrylic.setEnabled(winfx.supported())

        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setFont(font(T_CAPTION))
        self.status.setMinimumHeight(36)
        lay.addWidget(self.status)
        lay.addStretch()

        btns = QHBoxLayout()
        self.btn_test = GlassButton("Test connection")
        self.btn_save = GlassButton("Save", kind="primary", hpad=40)
        btns.addWidget(self.btn_test)
        btns.addStretch()
        btns.addWidget(self.btn_save)
        lay.addLayout(btns)

        self.cb_provider.currentIndexChanged.connect(self._provider_changed)
        self.btn_fetch.clicked.connect(self._fetch)
        self.btn_test.clicked.connect(self._test)
        self.btn_save.clicked.connect(self._save)
        self._tested.connect(self._on_tested)
        self._models.connect(self._on_models)
        self._keys = {}
        self._prev_provider = None

    # ----- data -----
    def load(self, st):
        self.settings = st
        self._keys = dict(st.api_keys)
        self.sw_ai.setChecked(st.enabled)
        self.sw_fallback.setChecked(st.ocr_fallback)
        self.sw_acrylic.setChecked(st.window_acrylic and winfx.supported())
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
        self.in_key.setPlaceholderText(prov["key_hint"])
        self.in_url.setText("" if key != "custom" else self.in_url.text())
        self.in_url.setPlaceholderText(prov["base_url"] or "http://localhost:1234/v1")
        custom = key == "custom"
        self.lbl_url.setVisible(custom)
        self.in_url.setVisible(custom)
        tip = {"nvidia": "Free key: build.nvidia.com → sign in → Get API Key. Qwen3.5 VL is the default.",
               "openrouter": "Free key: openrouter.ai → Keys. Models ending in :free cost nothing.",
               "ollama": "Install Ollama, then run:  ollama pull qwen2.5vl:7b   (works offline).",
               "custom": "Any OpenAI-compatible server: LM Studio, vLLM, DashScope, SiliconFlow…"}[key]
        self._status(tip, None)

    def _status(self, text, ok):
        color = CREAM.name() if ok is None else (SAGE.name() if ok else DANGER.name())
        self.status.setStyleSheet(f"color: {color if ok is not None else SOFT.name()};")
        self.status.setText(text)

    def _fetch(self):
        st = self._current()
        self._status("Loading models…", None)
        threading.Thread(target=lambda: self._run_fetch(st), daemon=True).start()

    def _run_fetch(self, st):
        try:
            self._models.emit(ai_vision.list_models(st), "")
        except Exception as err:
            self._models.emit([], str(err))

    def _on_models(self, ids, err):
        if err:
            return self._status(f"Couldn't load the list: {err}", False)
        cur = self.cb_model.currentText()
        self.cb_model.clear()
        self.cb_model.addItems(ids)
        self.cb_model.setCurrentText(cur)
        self._status(f"{len(ids)} vision model{'s' if len(ids) != 1 else ''} available. "
                     "You can also type any model id.", True)

    def _test(self):
        st = self._current()
        self.btn_test.setEnabled(False)
        self._status(f"Talking to {st.short_model()}…", None)
        threading.Thread(target=lambda: self._run_test(st), daemon=True).start()

    def _run_test(self, st):
        try:
            reply = ai_vision.test_connection(st)
            self._tested.emit(True, f"Connected · {st.short_model()} answered “{reply}”")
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
                return self._status(why, False)
        try:
            st.save()
        except OSError as err:
            return self._status(f"Couldn't save: {err}", False)
        self.settings = st
        self.saved.emit()
        self.close_panel()

    def open_panel(self, st):
        self.load(st)
        self.show_panel()


# =====================
# MAIN WINDOW
# =====================
FILE_COL = 0                      # extra first column (source PDF), not exported
COL_PX = [px(v) for v in (170, 120, 112, 120, 125, 280, 130, 120, 135, 120, 108, 112, 135, 220)]
GLOW_BAND = 320                   # height of the animated ambient glow at the top of the window


class App(QWidget):
    parsed = Signal(str, list, list, str)    # path, row, missing, source ("text" | "ocr" | "ai")
    ai_started = Signal(str)                 # path
    fallback = Signal(str, str)              # path, why the AI was skipped
    failed = Signal(str, str)                # path, error
    ocr_started = Signal(str)                # path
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
        self._t0 = time.monotonic()
        self.ai = ai_vision.AiSettings.load()
        self._acrylic = False
        self._backdrop_blur = None

        from . import finance_ui                   # imports widgets from this module
        self._fui = finance_ui
        self.mode = None
        self.ledger = None
        self._act = None
        self._mode_file = os.path.join(paths.data_dir(), "last_mode.txt")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 16, 28, 24)
        layout.setSpacing(12)
        layout.addWidget(self.top_bar())

        # page 0: welcome (Company / Personal) · page 1: the workspace for the chosen mode
        self.pages = QStackedWidget()
        self.welcome = finance_ui.WelcomePage(self._read_last_mode())
        self.welcome.chosen.connect(self.open_mode)
        self.pages.addWidget(self.welcome)

        # the workspace: who/where at the top, the page, and a floating dock at the bottom
        # (navigation + the one primary action). The bottom margin keeps room for the dock.
        work = QWidget()
        wl = QVBoxLayout(work)
        wl.setContentsMargins(0, 0, 0, px(self.DOCK_H) + 18)
        wl.setSpacing(14)
        wl.addWidget(self.title_block())

        scan = self.scan_page = QWidget()
        sl = QVBoxLayout(scan)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(16)
        self.drop = DropZone()
        self.drop.clicked.connect(self.browse)
        sl.addWidget(self.drop)
        sl.addWidget(self.controls())
        sl.addWidget(self.build_list(), 1)
        sl.addLayout(self.footer())

        self.tab_stack = QStackedWidget()
        self.tab_stack.addWidget(scan)
        wl.addWidget(self.tab_stack, 1)
        self.pages.addWidget(work)
        layout.addWidget(self.pages, 1)

        self.dock = self.build_dock()

        self.ai_panel = AiPanel(self)
        self.ai_panel.saved.connect(self._ai_saved)
        self.toast = Toast(self)
        self.entry = finance_ui.EntrySheet(self, self.toast.show_message)
        self.entry.saved.connect(self._entry_saved)

        # the sea: under every other child, full window. Lively on welcome, calm in a space.
        self.waves = finance_ui.WaveField(self)
        self.waves.lower()

        for i in range(4):
            sc = QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self)
            sc.activated.connect(lambda i=i: self.pages.currentIndex() == 1 and self.tabs.set_index(i))
        sc = QShortcut(QKeySequence.New, self)
        sc.activated.connect(self._shortcut_new)
        self.grip = QSizeGrip(self)
        self.grip.setFixedSize(18, 18)
        self.grip.setStyleSheet("background: transparent;")
        self.parsed.connect(self.on_parsed)
        self.failed.connect(self.on_failed)
        self.ocr_started.connect(self.on_ocr_started)
        self.ai_started.connect(self.on_ai_started)
        self.fallback.connect(lambda p, why: self.toast.show_message(
            f"{os.path.basename(p)}: {why} · used local reader", error=True, ms=5500))
        self.batch_done.connect(self.on_batch_done)

        glow = QTimer(self)
        glow.timeout.connect(self._tick_backdrop)
        glow.start(33)                          # ~30 fps: smooth, still cheap (top band only)
        self._refresh_chip()
        self._sync_actions()

    # ---------- top bar ----------
    def top_bar(self):
        bar = QFrame()
        bar.setFixedHeight(40)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        logo = LogoMark(30)
        logo.setToolTip(f"{APP_NAME} {__version__}")
        lay.addWidget(logo, 0, Qt.AlignVCenter)
        lay.addStretch()

        btn_min = GlassButton("—", height=36, px=14, circle=True)
        btn_close = GlassButton("✕", height=36, px=14, circle=True)
        for b in (btn_min, btn_close):
            b.setFocusPolicy(Qt.NoFocus)             # window chrome, not part of the tab order
        btn_min.setToolTip("Minimize")
        btn_close.setToolTip("Close")
        btn_min.clicked.connect(self.showMinimized)
        btn_close.clicked.connect(self.fade_close)
        lay.addWidget(btn_min)
        lay.addWidget(btn_close)
        return bar

    # ---------- floating dock ----------
    DOCK_H = 64

    def build_dock(self):
        """Navigation and the one primary action, floating above the bottom of the window."""
        dock = GlassCard(self)
        dock.radius = R_CARD
        dock.setFixedHeight(px(self.DOCK_H))
        lay = QHBoxLayout(dock)
        lay.setSizeConstraint(QLayout.SetFixedSize)      # always exactly as wide as its items
        lay.setContentsMargins(px(8), px(8), px(8), px(8))
        lay.setSpacing(px(6))
        self.tabs = self._fui.NavRail(self._fui.TAB_LABELS, horizontal=True)
        for i, b in enumerate(self.tabs.buttons):
            b.setToolTip(f"{self._fui.TAB_LABELS[i]} · Ctrl+{i + 1}")
        self.tabs.changed.connect(self.show_tab)
        lay.addWidget(self.tabs)
        self.dock_sep = QFrame()
        self.dock_sep.setFixedSize(1, px(28))
        self.dock_sep.setStyleSheet(f"background: {css(CREAM, 0.16)};")
        lay.addSpacing(px(4))
        lay.addWidget(self.dock_sep)
        lay.addSpacing(px(4))
        self.btn_new = GlassButton("＋  New", kind="primary", height=px(self.DOCK_H) - 2 * px(8) - 2,
                                   px=15, hpad=18)
        self.btn_new.clicked.connect(self._primary)
        lay.addWidget(self.btn_new)
        dock.installEventFilter(self)                    # re-centre whenever its width changes
        dock.hide()
        return dock

    def _place_dock(self):
        if not hasattr(self, "dock"):
            return
        d = self.dock
        d.move((self.width() - d.width()) // 2, self.height() - d.height() - 22)

    # ---------- header: which space you're in ----------
    def title_block(self):
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(4, 0, 0, 0)
        row.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(0)
        hour = datetime.now().hour
        greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        from .finance import _DAYS, _MONTHS
        d = datetime.now()
        hello = QLabel(f"{greet}  ·  {_DAYS[d.weekday()]}, {d.day} {_MONTHS[d.month - 1]}")
        hello.setFont(hand_font(26))
        hello.setStyleSheet(f"color: {SAGE.name()};")
        self.title_lbl = QLabel("")
        self.title_lbl.setFont(font(T_LARGE - 10, QFont.Bold))
        self.title_lbl.setStyleSheet(f"color: {CREAM_HI.name()};")
        col.addWidget(hello)
        col.addWidget(self.title_lbl)
        row.addLayout(col)
        row.addStretch()
        self.btn_switch = GlassButton("Switch space", height=36, px=14, hpad=14)
        self.btn_switch.setToolTip("Go back and choose Company or Personal")
        self.btn_switch.clicked.connect(self.back_to_welcome)
        row.addWidget(self.btn_switch, 0, Qt.AlignBottom)
        return box

    # ---------- modes (company / personal) ----------
    def _read_last_mode(self):
        try:
            with open(self._mode_file, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            return None

    def open_mode(self, mode):
        from . import finance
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
        self.overview_page = fui.OverviewPage(self.ledger, mode, note, ai_settings=lambda: self.ai)
        self.overview_page.setup_ai.connect(lambda: self.ai_panel.open_panel(self.ai))
        self.bills_page = fui.BillsPage(self.ledger, mode, note)
        self.income_page = fui.IncomePage(self.ledger, mode, note)
        self.overview_page.go_bills.connect(lambda: self.tabs.set_index(fui.T_BILLS))
        self.overview_page.go_income.connect(lambda: self.tabs.set_index(fui.T_INCOME))
        self.overview_page.export_requested = self.export_report
        self.bills_page.go_scan.connect(lambda: self.tabs.set_index(fui.T_SCAN))
        for k, pg in enumerate((self.overview_page, self.bills_page, self.income_page)):
            pg.changed.connect(self._update_badges)
            if hasattr(pg, "new_entry"):
                pg.new_entry.connect(self.new_entry)
            self.tab_stack.insertWidget(k, pg)

        manual = finance.MANUAL_ENTRY[mode]
        self.title_lbl.setText(f"{finance.MODES[mode]} finance")
        self.in_tipo.clear()
        self.in_tipo.addItems(TIPOS if mode == "company" else ["Conta", "Boleto", "Fatura", "NF"])
        self.bill_cat.clear()
        self.bill_cat.addItem("Auto category")
        self.bill_cat.insertSeparator(1)
        self.bill_cat.addItems(finance.BILL_CATEGORIES[mode])
        # the AP spreadsheet and its two fields are a company thing: personal users never see them
        self.btn_export.setVisible(mode == "company")
        self.box_user.setVisible(mode == "company")
        self.box_tipo.setVisible(mode == "company")
        self.waves.set_calm(True)
        self.pages.setCurrentIndex(1)
        self.dock.show()
        self.dock.raise_()
        self._update_badges()
        s = self.ledger.summary()
        has_data = bool(self.ledger.bills() or self.ledger.incomes())
        self.tabs.set_index(fui.T_OVERVIEW if has_data or manual else fui.T_SCAN)
        self.setFocus(Qt.OtherFocusReason)       # no stray keyboard ring after the page swap
        if s.overdue_count:
            self.toast.show_message(f"{s.overdue_count} overdue bill"
                                    f"{'s' if s.overdue_count != 1 else ''} · "
                                    f"R$ {core.fmt_money(s.overdue_total)}", error=True, ms=5000)

    def new_entry(self, kind):
        if self.ledger:
            self.entry.open_for(self.ledger, self.mode, kind)

    def _update_primary(self):
        """One primary action, always in the same spot; its label follows the tab."""
        act = self._fui.primary_action(self.mode, self.tabs.index()) if self.mode else None
        self.btn_new.setVisible(act is not None)
        self.dock_sep.setVisible(act is not None)
        if act:
            self.btn_new.setText(act[0])
            self.btn_new.setToolTip(act[2])
            self._act = act[1]
        self._place_dock()
        if hasattr(self, "drop"):                 # short window: a slimmer drop zone, a taller list
            self.drop.setFixedHeight(124 if self.height() >= 820 else 92)

    def _primary(self):
        if self._act == "scan":
            self.tabs.set_index(self._fui.T_SCAN)
        else:
            self.new_entry(self._act)

    def _shortcut_new(self):
        if self.pages.currentIndex() != 1:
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
        self.dock.hide()
        self.welcome.last_mode = self.mode
        self.pages.setCurrentIndex(0)
        self.waves.set_calm(False)
        self.welcome.play()

    def show_tab(self, i):
        self.tab_stack.setCurrentIndex(i)
        self._update_primary()
        page = self.tab_stack.currentWidget()
        if page is not self.scan_page and hasattr(page, "refresh"):
            page.refresh()

    def _update_badges(self):
        if not self.ledger:
            return
        s = self.ledger.summary()
        n = s.overdue_count + s.due_soon_count
        self.tabs.set_badge(self._fui.T_BILLS, str(n) if n else "", alert=bool(s.overdue_count))
        self._place_dock()

    def export_report(self):
        default = os.path.join(os.path.dirname(paths.default_export_path()),
                               f"Synvox_{self.mode}_{datetime.now():%Y-%m}.xlsx")
        path, _ = QFileDialog.getSaveFileName(self, "Export finance report", default, "Excel (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            self.ledger.export_xlsx(path, title=f"{self.mode.title()} finance")
        except PermissionError:
            return self.toast.show_message("Can't write the file. Is it open in Excel?", error=True)
        self.toast.show_message(f"Report saved in {os.path.basename(path)}")

    # ---------- controls ----------
    def controls(self):
        row = FlowLayout(16, 12)                  # wraps on narrow windows instead of overflowing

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
        self.in_user.setFixedSize(px(170), FIELD_H)
        self.in_user.setText(core.DEFAULT_LANCADO_POR)

        self.in_tipo = QComboBox()
        self.in_tipo.setEditable(True)
        self.in_tipo.addItems(TIPOS)
        self.in_tipo.setFixedSize(px(150), FIELD_H)

        self.sw_ocr = Switch()
        self.sw_ocr.setChecked(ocr.enabled())
        self.sw_ocr.toggled.connect(self._ocr_toggled)
        self.lbl_ocr = QLabel("Scanned PDFs")
        self.lbl_ocr.setFont(font(T_BODY, QFont.Medium))
        ocr_row = QWidget()
        ocr_row.setFixedHeight(FIELD_H)
        ocr_lay = QHBoxLayout(ocr_row)
        ocr_lay.setContentsMargins(6, 0, 0, 0)
        ocr_lay.setSpacing(12)
        ocr_lay.addWidget(self.sw_ocr)
        ocr_lay.addWidget(self.lbl_ocr)
        ocr_lay.addStretch()
        self._ocr_toggled(self.sw_ocr.isChecked())

        self.btn_rm = GlassButton("Remove", height=44, px=15, hpad=16)     # live in the footer
        self.btn_clear = GlassButton("Clear all", height=44, px=15, hpad=16)
        self.btn_rm.setToolTip("Remove the selected rows (Del)")
        self.btn_rm.clicked.connect(self.remove_selected)
        self.btn_clear.clicked.connect(self.clear_all)

        self.chip = ReaderChip()
        self.chip.setToolTip("Choose how PDFs are read: an AI vision model or local OCR")
        self.chip.clicked.connect(lambda: self.ai_panel.open_panel(self.ai))

        self.box_user = field("LANÇADO POR", self.in_user, "Who registers these invoices (goes in the XLSX)")
        self.box_tipo = field("TIPO OPERAÇÃO (PADRÃO)", self.in_tipo,
                              "Used when the PDF doesn't say if it is an NF, CT-e or fatura")
        row.addWidget(self.box_user)
        row.addWidget(self.box_tipo)
        row.addWidget(field("READER", self.chip))
        row.addWidget(field("LOCAL OCR", ocr_row))
        holder = QWidget()
        holder.setLayout(row)
        sp = holder.sizePolicy()
        sp.setHeightForWidth(True)                # grow when the toolbar wraps to a 2nd line
        holder.setSizePolicy(sp)
        return holder

    def _ocr_toggled(self, on):
        tip = ("Read scanned or image-only PDFs with OCR (slower)." if on
               else "OCR is off: scanned PDFs will be rejected.")
        self.sw_ocr.setToolTip(tip)
        self.lbl_ocr.setToolTip(tip)
        self.lbl_ocr.setStyleSheet(f"color: {CREAM.name() if on else SOFT.name()};")

    # ---------- list ----------
    def build_list(self):
        card = GlassCard()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.addWidget(self.build_table())
        return card

    def build_table(self):
        t = QTableWidget(0, len(core.HEADERS) + 1)
        labels = ["SOURCE PDF"] + [" ".join(h.split()) for h in core.HEADERS]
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

        # COL_PX are minimum widths; a column also grows to fit its own header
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

        sc = QShortcut(QKeySequence.Delete, t)
        sc.setContext(Qt.WidgetShortcut)
        sc.activated.connect(self.remove_selected)

        self.empty = EmptyState(t.viewport())
        t.viewport().installEventFilter(self)
        self.table = t
        return t

    def eventFilter(self, obj, ev):
        if obj is getattr(self, "dock", None):
            if ev.type() == QEvent.Resize:
                self._place_dock()
            return False
        if hasattr(self, "table") and obj is self.table.viewport() and ev.type() == QEvent.Resize:
            self.empty.setGeometry(self.table.viewport().rect())
        return super().eventFilter(obj, ev)

    # ---------- footer ----------
    def footer(self):
        row = QHBoxLayout()
        row.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(2)
        self.summary = QLabel("")
        self.summary.setFont(font(T_TITLE - 4, QFont.DemiBold))
        self.summary.setMinimumWidth(10)
        self.hint = QLabel("")
        self.hint.setFont(font(T_CAPTION))
        self.hint.setStyleSheet(f"color: {MUTED.name()};")
        left.addWidget(self.summary)
        left.addWidget(self.hint)

        self.btn_export = GlassButton("Export XLSX", height=44, px=15,
                                      weight=QFont.DemiBold, hpad=20)
        self.btn_export.clicked.connect(self.export)

        self.bill_cat = QComboBox()
        self.bill_cat.setFixedSize(px(180), 44)
        self.bill_cat.setToolTip("Category for the bills you add from this list.\n"
                                 "Auto category files each bill by its supplier: what you chose "
                                 "before for that supplier, or rules (Enel → Utilities, CT-e → Freight…)")
        self.btn_to_bills = GlassButton("Add to bills", kind="primary", height=44, px=15,
                                        weight=QFont.DemiBold, hpad=20)
        self.btn_to_bills.setToolTip("Save these invoices as bills to pay, with their due dates")
        self.btn_to_bills.clicked.connect(self.add_to_bills)
        row.addLayout(left, 1)
        row.addWidget(self.btn_rm)
        row.addWidget(self.btn_clear)
        row.addWidget(self.bill_cat)
        row.addWidget(self.btn_to_bills)
        row.addWidget(self.btn_export)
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
        self.table.blockSignals(False)
        self.refresh_summary()

    def _sync_actions(self):
        """Only offer what makes sense right now."""
        n = self.table.rowCount() if hasattr(self, "table") else 0
        sel = bool(self.table.selectedIndexes()) if n else False
        self.btn_rm.setVisible(sel)                  # only when there is something to remove
        self.btn_clear.setVisible(n > 0)
        self.btn_export.setEnabled(n > 0)
        if hasattr(self, "btn_to_bills"):
            self.btn_to_bills.setEnabled(n > 0)
        if hasattr(self, "empty"):
            self.empty.setVisible(n == 0)

    def refresh_summary(self):
        n = self.table.rowCount() if hasattr(self, "table") else 0
        total = 0.0
        for r in range(n):
            it = self.table.item(r, core.VAL + 1)
            try:
                total += core.parse_money(it.text()) or 0.0 if it else 0.0
            except ValueError:
                pass
        if n:
            self.summary.setText(f"{n} invoice{'s' if n != 1 else ''}  ·  R$ {core.fmt_money(total)}")
            self.summary.setStyleSheet(f"color: {CREAM.name()};")
            self.hint.setText("Double-click a cell to edit · cells in red need attention · "
                              "then add them to your bills")
        else:
            self.summary.setText("Nothing scanned yet")
            self.summary.setStyleSheet(f"color: {MUTED.name()};")
            self.hint.setText("Add a PDF to get started")
        self._sync_actions()

    # ---------- adding files ----------
    def browse(self):
        paths_, _ = QFileDialog.getOpenFileNames(self, "Select invoice PDFs", "", "PDF (*.pdf)")
        if paths_:
            self.add_files(paths_)

    def add_files(self, files):
        new = [p for p in files if p.lower().endswith(".pdf") and p not in self._paths]
        if not new:
            self.toast.show_message("Those PDFs are already in the list", error=True)
            return
        self._paths.update(new)
        self._pending += len(new)
        self.drop.set_busy(True, self._pending)
        self.toast.show_message(f"Reading {len(new)} PDF{'s' if len(new) != 1 else ''}…")
        user, tipo = self.in_user.text().strip(), self.in_tipo.currentText().strip()
        use_ocr = self.sw_ocr.isChecked()
        ai = dataclasses.replace(self.ai) if self.ai.enabled else None
        self.drop.busy_title = "AI is reading…" if ai else "Reading PDFs…"
        threading.Thread(target=self._worker, args=(new, user, tipo, use_ocr, ai), daemon=True).start()

    def _worker(self, files, user, tipo, use_ocr, ai=None):
        for p in files:
            try:
                row, missing, source, note = core.extract_invoice_ex(
                    p, user, tipo, dump_dir=paths.logs_dir(), use_ocr=use_ocr,
                    on_ocr=lambda p=p: self.ocr_started.emit(p),
                    ai_settings=ai, on_ai=lambda p=p: self.ai_started.emit(p))
                if note:
                    self.fallback.emit(p, note)
                self.parsed.emit(p, row, missing, source)
            except Exception as err:
                self.failed.emit(p, str(err))
        self.batch_done.emit()

    def on_ai_started(self, path):
        self.toast.show_message(f"{os.path.basename(path)}: {self.ai.short_model()} is reading the pages…",
                                ms=8000)

    # ---------- reader settings ----------
    def _refresh_chip(self):
        if self.ai.enabled:
            prov = ai_vision.PROVIDERS.get(self.ai.provider, {}).get("label", "").split(" · ")[0]
            self.chip.set_state(True, f"AI · {self.ai.short_model()}", prov)
        else:
            self.chip.set_state(False, "Text + local OCR", "Tap to use an AI model")

    def _ai_saved(self):
        self.ai = self.ai_panel.settings
        if self.ledger:
            self.overview_page.ai_changed()
        self._refresh_chip()
        self._apply_acrylic()
        self.toast.show_message("AI reader on · " + self.ai.short_model() if self.ai.enabled
                                else "Using the local reader")

    def _apply_acrylic(self):
        want = self.ai.window_acrylic and winfx.supported()
        if want and not self._acrylic:
            self._acrylic = winfx.enable_acrylic(self.winId())
        elif not want and self._acrylic:
            winfx.disable_acrylic(self.winId())
            self._acrylic = False
        self._tick_backdrop()
        self.update()

    def on_ocr_started(self, path):
        self.toast.show_message(f"{os.path.basename(path)}: running OCR, this can take a few seconds…",
                                ms=6000)

    def _one_done(self):
        self._pending = max(0, self._pending - 1)
        if self._pending:
            self.drop.set_busy(True, self._pending)

    def on_parsed(self, path, row, missing, source="text"):
        self._one_done()
        used_ocr = source == "ocr"
        used_ai = source == "ai"
        t = self.table
        t.blockSignals(True)
        r = t.rowCount()
        t.insertRow(r)
        tag = "  · AI" if used_ai else ("  · OCR" if used_ocr else "")
        f = QTableWidgetItem(os.path.basename(path) + tag)
        f.setFlags(f.flags() & ~Qt.ItemIsEditable)
        f.setToolTip(path + ("\nRead with OCR: please double-check the values." if used_ocr else
                             f"\nRead by {self.ai.model}." if used_ai else ""))
        f.setForeground(rgba(SAGE, 230) if used_ai else rgba(CREAM, 150))
        f.setData(Qt.UserRole, path)
        t.setItem(r, FILE_COL, f)
        for c, text in enumerate(row):
            it = QTableWidgetItem(text)
            if c == core.VAL:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            elif c in core.DATE_COLS or c in (core.NF, core.PED, core.CTE, core.TIPO):
                it.setTextAlignment(Qt.AlignCenter)
            if missing and c in core.REQUIRED and not text:
                it.setToolTip("Not found in the PDF. Please fill in.")
            t.setItem(r, c + 1, it)
            self._flag(it)
        t.blockSignals(False)
        t.scrollToBottom()
        self.refresh_summary()
        if missing:
            self.toast.show_message(f"{os.path.basename(path)}: check {', '.join(missing)}", error=True)
        elif used_ocr:
            self.toast.show_message(f"{os.path.basename(path)}: read with OCR, please double-check", ms=4500)

    def on_failed(self, path, err):
        self._one_done()
        self._paths.discard(path)
        self.toast.show_message(f"{os.path.basename(path)}: {err}", error=True, ms=5000)

    def on_batch_done(self):
        self._pending = 0
        self.drop.set_busy(False)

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

    # ---------- scanned invoices -> bills ----------
    def add_to_bills(self):
        if not self.ledger:
            return
        rows = self.collect_rows()
        added, dup, done = 0, 0, []
        for r, row in enumerate(rows):
            src = self.table.item(r, FILE_COL)
            try:
                cat = self.bill_cat.currentText()
                if self.bill_cat.currentIndex() == 0:            # Auto category
                    hint = " ".join((row[core.TIPO], "CT-e" if row[core.CTE].strip() else "",
                                     row[core.ADIC]))
                    cat = self.ledger.suggest_category(row[core.FORN], "bill", hint)[0] or \
                        ("Suppliers" if self.mode == "company" else "Other")
                new = self.ledger.add_bill_from_row(row, category=cat,
                                                    source=src.data(Qt.UserRole) if src else "")
            except ValueError as err:
                self.table.selectRow(r)
                self.toast.show_message(f"Row {r + 1} · {err}", error=True, ms=5000)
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
            msg = f"{added} bill{'s' if added != 1 else ''} added"
            if dup:
                msg += f" · {dup} already in your bills"
            self.toast.show_message(msg)
            if not self.table.rowCount():
                self.tabs.set_index(self._fui.T_BILLS)

    # ---------- export ----------
    def export(self):
        rows = self.collect_rows()
        if not rows:
            self.toast.show_message("Nothing to export yet", error=True)
            return

        # validate first so we can point at the bad cell
        for r, row in enumerate(rows):
            try:
                core.convert_row(row)
            except ValueError as err:
                self.table.selectRow(r)
                self.table.scrollToItem(self.table.item(r, 1))
                self.toast.show_message(f"Row {r + 1} · {err}", error=True, ms=5000)
                return

        path, _ = QFileDialog.getSaveFileName(
            self, "Export XLSX (an existing file will be appended to)", paths.default_export_path(),
            "Excel (*.xlsx)", options=QFileDialog.Option.DontConfirmOverwrite)
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            n, appended = core.export_xlsx(rows, path)
        except PermissionError:
            self.toast.show_message("Can't write the file. Is it open in Excel?", error=True, ms=5000)
            return
        except Exception as err:
            self.toast.show_message(f"Export failed: {err}", error=True, ms=5000)
            return

        self.toast.show_message(f"{n} row(s) {'appended to' if appended else 'saved in'} "
                                f"{os.path.basename(path)}")
        self.clear_all()

    # ---------- window ----------
    def fade_close(self):
        self._close_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._close_anim.setDuration(160)
        self._close_anim.setEndValue(0.0)
        self._close_anim.finished.connect(QApplication.quit)
        self._close_anim.start()

    def showEvent(self, e):
        super().showEvent(e)
        if self._shown_once:
            return
        self._shown_once = True
        self.welcome.play()
        self._apply_acrylic()
        self.setWindowOpacity(0.0)
        self._open_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._open_anim.setDuration(350)
        self._open_anim.setEndValue(1.0)
        self._open_anim.start()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_dock()
        self.grip.move(self.width() - self.grip.width() - 8, self.height() - self.grip.height() - 8)
        if hasattr(self, "waves"):
            self.waves.setGeometry(self.rect())
        for sp in self.findChildren(SidePanel):
            if sp.isVisible():
                sp.setGeometry(self.rect())
        self._tick_backdrop()

    # ---------- backdrop: ambient glow, also the source the acrylic panels blur ----------
    BACKDROP_SCALE = 4          # 1/4 size: soft, but fine enough that slow drift never steps

    def _render_backdrop(self, w, h):
        """Glow layer at low resolution. Transparent base when the Windows acrylic is on,
        so the blurred desktop shows through."""
        k = self.BACKDROP_SCALE
        img = QImage(max(1, w // k), max(1, h // k), QImage.Format_ARGB32_Premultiplied)
        img.fill(rgba(INK, 200) if self._acrylic else INK)
        p = QPainter(img)
        p.scale(1 / k, 1 / k)
        t = time.monotonic() - self._t0

        def glow(cx, cy, radius, color, alpha):
            g = QRadialGradient(cx, cy, radius)
            g.setColorAt(0, rgba(color, alpha))
            g.setColorAt(1, rgba(color, 0))
            p.fillRect(0, 0, w, h, g)

        # slow, continuous drift (periods of 20-40 s): felt more than seen
        glow(w * (0.26 + 0.12 * math.sin(t * 0.21)), 110 + 40 * math.cos(t * 0.17), w * 0.48, FOREST, 200)
        glow(w * (0.80 + 0.08 * math.cos(t * 0.15)), 80 + 30 * math.sin(t * 0.19), w * 0.24, CREAM, 18)
        glow(w * (0.55 + 0.25 * math.sin(t * 0.09)), 40 + 25 * math.sin(t * 0.13), w * 0.30, SAGE, 22)
        glow(w * 0.95, h * 0.98, w * 0.34, FOREST_DEEP, 190)
        glow(w * 0.05, h * 0.9, w * 0.22, FOREST, 70)
        # the sea again, so the acrylic cards show it blurred through them
        if hasattr(self, "waves"):
            self._fui.paint_sea(p, w, h, self._fui.sea_time(), self.waves.calm, strength=0.8, crests=False)
        p.end()
        return img

    def _tick_backdrop(self):
        w, h = self.width(), self.height()
        if w < 10 or h < 10:
            return
        self._backdrop = self._render_backdrop(w, h)
        # acrylic source: shrink again (≈ a 32px blur radius) and let the panels upscale it smoothly
        self._backdrop_blur = self._backdrop.scaled(max(1, self._backdrop.width() // 8),
                                                    max(1, self._backdrop.height() // 8),
                                                    Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self.update(0, 0, w, GLOW_BAND)

    def _floating_cards(self):
        cards = []
        for c in self.findChildren(GlassCard):
            if c.isVisible() and getattr(c, "floating", False) and c.window() is self \
                    and not any(sp.isAncestorOf(c) for sp in self.findChildren(SidePanel)):
                cards.append(QRectF(c.mapTo(self, QPoint(0, 0)), QSize(c.width(), c.height())))
        return cards

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        clip.addRoundedRect(rect, R_WIN, R_WIN)
        p.setClipPath(clip)
        if getattr(self, "_backdrop", None) is not None:
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.drawImage(QRectF(self.rect()), self._backdrop)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        else:
            p.fillPath(clip, INK)

        # soft, layered drop shadows: the cards float above the backdrop
        p.setPen(Qt.NoPen)
        for r in self._floating_cards():
            if not r.intersects(QRectF(e.rect())):
                continue
            for i in range(6, 0, -1):
                p.setBrush(QColor(0, 0, 0, 6))
                p.drawRoundedRect(r.adjusted(-i * 1.4, -i * 1.0 + 6, i * 1.4, i * 1.8 + 6),
                                  R_CARD + i * 1.5, R_CARD + i * 1.5)

        p.setClipping(False)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(rgba(CREAM, 22), 1))
        p.drawRoundedRect(rect, R_WIN, R_WIN)

    # ---------- drag & drop of PDFs ----------
    @staticmethod
    def _pdfs(mime):
        return [u.toLocalFile() for u in mime.urls()
                if u.isLocalFile() and u.toLocalFile().lower().endswith(".pdf")]

    def dragEnterEvent(self, e):
        if self.pages.currentIndex() == 1 and self._pdfs(e.mimeData()):
            e.acceptProposedAction()
            self.drop.set_drag(True)

    def dragLeaveEvent(self, e):
        self.drop.set_drag(False)

    def dropEvent(self, e):
        self.drop.set_drag(False)
        files = self._pdfs(e.mimeData())
        if files and self.pages.currentIndex() == 1:
            e.acceptProposedAction()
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
