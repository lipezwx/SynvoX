"""
Finance screens: the welcome (Company / Personal) picker, the tab bar, and the Bills, Income and
Overview pages. They share the glass widgets and palette of the scanner screen.
"""
from datetime import date

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QButtonGroup, QComboBox, QFrame,
                               QGridLayout, QHeaderView, QHBoxLayout, QLabel, QLineEdit, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from . import core, finance
from .app import GlassButton, GlassCard, HoverMixin, RowDelegate, Switch, glass_edge, glass_fill
from .theme import (CREAM, CREAM_HI, DANGER, FIELD_H, INK, MUTED, R_CARD, SOFT, T_BODY,
                    T_CAPTION, T_LARGE, T_TITLE, css, font, mix, rgba)

OK_GREEN = QColor("#A8D5A2")          # money in: soft sage, readable on ink
ID_ROLE = Qt.UserRole + 7


def money(v):
    return ("-R$ " if v < 0 else "R$ ") + core.fmt_money(abs(v))


def caption(text):
    l = QLabel(text)
    l.setFont(font(T_CAPTION, QFont.DemiBold))
    l.setStyleSheet(f"color: {MUTED.name()}; padding-left: 6px;")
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


def combo(items, width):
    c = QComboBox()
    c.addItems(items)
    c.setFixedSize(width, FIELD_H)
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
    t.horizontalHeader().setStretchLastSection(True)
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


def put_row(t, values, row_id, colors=None):
    r = t.rowCount()
    t.insertRow(r)
    for c, v in enumerate(values):
        it = QTableWidgetItem(v)
        it.setData(ID_ROLE, row_id)
        if c in t._right:
            it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        elif c in t._center:
            it.setTextAlignment(Qt.AlignCenter)
        if colors and c in colors:
            it.setForeground(colors[c])
        t.setItem(r, c, it)


def selected_ids(t):
    return sorted({t.item(i.row(), 0).data(ID_ROLE) for i in t.selectedIndexes()})


def card(inner_layout, margins=(14, 12, 14, 12)):
    c = GlassCard()
    inner_layout.setContentsMargins(*margins)
    c.setLayout(inner_layout)
    return c


# =====================
# WELCOME
# =====================
class ModeCard(HoverMixin, QAbstractButton):
    """Big glass tile on the welcome screen."""

    def __init__(self, mode, title, lines):
        super().__init__()
        self.mode, self.title, self.lines = mode, title, lines
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(360, 300)
        self._init_hover()

    def sizeHint(self):
        return QSize(420, 320)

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
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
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
        p.setBrush(glass_fill(rect, h, top=22, bottom=8, lift=30))
        p.setPen(glass_edge(rect, h, width=1.3, top=70, bottom=22))
        p.drawRoundedRect(rect, rad, rad)

        bubble = QRectF(rect.left() + 34, rect.top() + 34, 76, 76)
        p.setPen(Qt.NoPen)
        p.setBrush(CREAM if h > 0.5 else rgba(CREAM, 40))
        p.drawEllipse(bubble)
        self._icon(p, bubble.center(), INK if h > 0.5 else CREAM)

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
            p.setPen(QPen(rgba(CREAM, 150), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect.adjusted(-3, -3, 3, 3), rad + 3, rad + 3)


class WelcomePage(QWidget):
    chosen = Signal(str)

    def __init__(self, last_mode=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 30, 0, 10)
        lay.setSpacing(6)
        lay.addStretch(1)
        hello = QLabel("Welcome to Synvox")
        hello.setFont(font(T_BODY, QFont.Medium))
        hello.setStyleSheet(f"color: {SOFT.name()};")
        title = QLabel("What are we managing today?")
        title.setFont(font(T_LARGE, QFont.Bold))
        title.setStyleSheet(f"color: {CREAM.name()};")
        sub = QLabel("Each space keeps its own bills, income and balance. You can switch any time.")
        sub.setFont(font(T_BODY))
        sub.setStyleSheet(f"color: {MUTED.name()};")
        for w in (hello, title, sub):
            w.setAlignment(Qt.AlignCenter)
            lay.addWidget(w)
        lay.addSpacing(34)

        row = QHBoxLayout()
        row.setSpacing(28)
        row.addStretch()
        self.cards = {
            "company": ModeCard("company", "Company finance",
                                ["Scan supplier invoices (NF, CT-e)", "Accounts payable & due dates",
                                 "Revenue, balance and XLSX export"]),
            "personal": ModeCard("personal", "Personal finance",
                                 ["Scan your bills and boletos", "Never miss a due date",
                                  "Track income and your balance"]),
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
        lay.addSpacing(18)
        lay.addWidget(self.last)
        lay.addStretch(2)
        self.set_last(last_mode)

    def set_last(self, mode):
        if mode in finance.MODES:
            self.last.setText(f"Last time you used {finance.MODES[mode]}")
            self.cards[mode].setFocus()
        else:
            self.last.setText("")


# =====================
# TAB BAR
# =====================
class SegButton(HoverMixin, QAbstractButton):
    def __init__(self, text):
        super().__init__()
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._f = font(T_BODY, QFont.DemiBold)
        self.setFixedHeight(42)
        self._init_hover()

    def sizeHint(self):
        return QSize(QFontMetrics(self._f).horizontalAdvance(self.text()) + 44, 42)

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
            p.setPen(QPen(rgba(CREAM, 150), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect, r, r)
            p.restore()
        p.setFont(self._f)
        p.drawText(rect, Qt.AlignCenter, self.text())


class Segmented(QFrame):
    changed = Signal(int)

    def __init__(self, labels):
        super().__init__()
        self.setFixedHeight(52)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(5, 5, 5, 5)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for i, label in enumerate(labels):
            b = SegButton(label)
            self.group.addButton(b, i)
            lay.addWidget(b)
            self.buttons.append(b)
        self.buttons[0].setChecked(True)
        self.group.idClicked.connect(self.changed.emit)

    def set_index(self, i):
        self.buttons[i].setChecked(True)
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
# BILLS
# =====================
STATUS_COLOR = {finance.OVERDUE: DANGER, finance.DUE_SOON: CREAM_HI, finance.OPEN: SOFT,
                finance.PAID: OK_GREEN}
FILTERS = ["All", "To pay", finance.OVERDUE, finance.DUE_SOON, finance.PAID]


class BillsPage(QWidget):
    changed = Signal()

    def __init__(self, ledger, mode, notify):
        super().__init__()
        self.ledger, self.mode, self.notify = ledger, mode, notify
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        # add form
        form = QHBoxLayout()
        form.setSpacing(14)
        self.f_sup = line_edit("Who do you pay?", 260)
        self.f_amt = line_edit("0,00", 150)
        self.f_due = line_edit("DD/MM/YYYY", 160)
        self.f_cat = combo(finance.BILL_CATEGORIES[mode], 190)
        self.f_sup.returnPressed.connect(self.add)
        self.f_amt.returnPressed.connect(self.add)
        self.f_due.returnPressed.connect(self.add)
        btn_add = GlassButton("Add bill", kind="primary")
        btn_add.clicked.connect(self.add)
        form.addLayout(field("SUPPLIER / PAYEE", self.f_sup))
        form.addLayout(field("AMOUNT (R$)", self.f_amt))
        form.addLayout(field("DUE DATE", self.f_due))
        form.addLayout(field("CATEGORY", self.f_cat))
        form.addLayout(field(" ", btn_add))
        form.addStretch()
        self.filter = combo(FILTERS, 170)
        self.filter.setCurrentIndex(1)
        self.filter.currentIndexChanged.connect(self.refresh)
        form.addLayout(field("SHOW", self.filter))
        lay.addLayout(form)

        inner = QVBoxLayout()
        self.table = make_table(["STATUS", "SUPPLIER", "NUMBER", "CATEGORY", "AMOUNT", "DUE",
                                 "PAID ON", "NOTES"],
                                [130, 260, 110, 140, 140, 120, 120, 170], right=(4,),
                                center=(0, 2, 5, 6))
        self.table.itemSelectionChanged.connect(self._sync)
        self.table.itemDoubleClicked.connect(lambda *_: self.toggle_paid())
        sc = QShortcut(QKeySequence.Delete, self.table)
        sc.setContext(Qt.WidgetShortcut)
        sc.activated.connect(self.delete)
        inner.addWidget(self.table)
        lay.addWidget(card(inner), 1)

        foot = QHBoxLayout()
        foot.setSpacing(10)
        self.total = QLabel("")
        self.total.setFont(font(T_TITLE, QFont.DemiBold))
        hint = QLabel("Double-click a bill to mark it paid · scanned invoices land here from Scan")
        hint.setFont(font(T_CAPTION))
        hint.setStyleSheet(f"color: {MUTED.name()};")
        left = QVBoxLayout()
        left.setSpacing(2)
        left.addWidget(self.total)
        left.addWidget(hint)
        foot.addLayout(left)
        foot.addStretch()
        self.btn_paid = GlassButton("Mark paid")
        self.btn_unpaid = GlassButton("Mark unpaid")
        self.btn_del = GlassButton("Delete")
        self.btn_paid.clicked.connect(lambda: self.set_paid(True))
        self.btn_unpaid.clicked.connect(lambda: self.set_paid(False))
        self.btn_del.clicked.connect(self.delete)
        for b in (self.btn_paid, self.btn_unpaid, self.btn_del):
            foot.addWidget(b)
        lay.addLayout(foot)
        self.refresh()

    def _status_filter(self):
        f = self.filter.currentText()
        if f == "All":
            return None
        if f == "To pay":
            return (finance.OVERDUE, finance.DUE_SOON, finance.OPEN)
        return f

    def refresh(self):
        t = self.table
        t.setRowCount(0)
        bills = self.ledger.bills(self._status_filter())
        for b in bills:
            st = b.status()
            put_row(t, [st, b.supplier, b.number, b.category, money(b.amount),
                        core.fmt_date(b.due), core.fmt_date(b.paid_on), b.notes], b.id,
                    colors={0: STATUS_COLOR[st]} if st != finance.PAID else
                    {c: MUTED for c in range(8)} | {0: OK_GREEN})
        n = len(bills)
        total = sum(b.amount for b in bills)
        self.total.setText(f"{n} bill{'s' if n != 1 else ''}  ·  {money(total)}" if n
                           else "No bills here")
        self.total.setStyleSheet(f"color: {(CREAM if n else MUTED).name()};")
        self._sync()

    def _sync(self):
        sel = bool(self.table.selectedIndexes())
        for b in (self.btn_paid, self.btn_unpaid, self.btn_del):
            b.setEnabled(sel)

    def add(self):
        sup = self.f_sup.text().strip()
        try:
            amt = core.parse_money(self.f_amt.text())
        except ValueError:
            amt = None
        due = core.parse_date(self.f_due.text())
        if not sup:
            return self.notify("Who is the bill from?", error=True)
        if not amt or amt <= 0:
            return self.notify("Type the amount, e.g. 150,00", error=True)
        if self.f_due.text().strip() and not due:
            return self.notify("Due date must be DD/MM/YYYY", error=True)
        self.ledger.add_bill(sup, amt, due=due, category=self.f_cat.currentText())
        for e in (self.f_sup, self.f_amt, self.f_due):
            e.clear()
        self.f_sup.setFocus()
        self.notify(f"Added {sup} · {money(amt)}")
        self.refresh()
        self.changed.emit()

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

    def __init__(self, ledger, mode, notify):
        super().__init__()
        self.ledger, self.mode, self.notify = ledger, mode, notify
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        form = QHBoxLayout()
        form.setSpacing(14)
        self.f_src = line_edit("Client, employer…" if mode == "company" else "Employer, client…", 260)
        self.f_amt = line_edit("0,00", 150)
        self.f_date = line_edit("DD/MM/YYYY", 160, core.fmt_date(date.today()))
        self.f_cat = combo(finance.INCOME_CATEGORIES[mode], 180)
        self.f_rec = Switch()
        self.f_rec.setToolTip("Repeats every month: counts toward the end-of-month forecast")
        rec = QWidget()
        rec.setFixedHeight(FIELD_H)
        rl = QHBoxLayout(rec)
        rl.setContentsMargins(6, 0, 0, 0)
        rl.addWidget(self.f_rec)
        for e in (self.f_src, self.f_amt, self.f_date):
            e.returnPressed.connect(self.add)
        btn = GlassButton("Add income", kind="primary")
        btn.clicked.connect(self.add)
        form.addLayout(field("SOURCE", self.f_src))
        form.addLayout(field("AMOUNT (R$)", self.f_amt))
        form.addLayout(field("RECEIVED ON", self.f_date))
        form.addLayout(field("CATEGORY", self.f_cat))
        form.addLayout(field("MONTHLY", rec))
        form.addLayout(field(" ", btn))
        form.addStretch()
        lay.addLayout(form)

        inner = QVBoxLayout()
        self.table = make_table(["RECEIVED", "SOURCE", "CATEGORY", "AMOUNT", "MONTHLY", "NOTES"],
                                [140, 300, 170, 160, 110, 200], right=(3,), center=(0, 4))
        self.table.itemSelectionChanged.connect(self._sync)
        sc = QShortcut(QKeySequence.Delete, self.table)
        sc.setContext(Qt.WidgetShortcut)
        sc.activated.connect(self.delete)
        inner.addWidget(self.table)
        lay.addWidget(card(inner), 1)

        foot = QHBoxLayout()
        self.total = QLabel("")
        self.total.setFont(font(T_TITLE, QFont.DemiBold))
        foot.addWidget(self.total)
        foot.addStretch()
        self.btn_del = GlassButton("Delete")
        self.btn_del.clicked.connect(self.delete)
        foot.addWidget(self.btn_del)
        lay.addLayout(foot)
        self.refresh()

    def refresh(self):
        t = self.table
        t.setRowCount(0)
        items = self.ledger.incomes()
        for i in items:
            put_row(t, [core.fmt_date(i.received), i.source, i.category, money(i.amount),
                        "↻" if i.recurring else "", i.notes], i.id, colors={3: OK_GREEN})
        today = date.today()
        month = sum(i.amount for i in items if (i.received.year, i.received.month)
                    == (today.year, today.month))
        self.total.setText(f"This month  ·  {money(month)}" if items else "No income yet")
        self.total.setStyleSheet(f"color: {(CREAM if items else MUTED).name()};")
        self._sync()

    def _sync(self):
        self.btn_del.setEnabled(bool(self.table.selectedIndexes()))

    def add(self):
        src = self.f_src.text().strip()
        try:
            amt = core.parse_money(self.f_amt.text())
        except ValueError:
            amt = None
        when = core.parse_date(self.f_date.text())
        if not src:
            return self.notify("Where did the money come from?", error=True)
        if not amt or amt <= 0:
            return self.notify("Type the amount, e.g. 3.500,00", error=True)
        if not when:
            return self.notify("Date must be DD/MM/YYYY", error=True)
        self.ledger.add_income(src, amt, received=when, category=self.f_cat.currentText(),
                               recurring=self.f_rec.isChecked())
        self.f_src.clear()
        self.f_amt.clear()
        self.f_src.setFocus()
        self.notify(f"Added {money(amt)} from {src}")
        self.refresh()
        self.changed.emit()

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
class StatCard(GlassCard):
    def __init__(self, label):
        super().__init__()
        self.setMinimumHeight(132)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 20, 26, 20)
        lay.setSpacing(4)
        self.l = caption(label.upper())
        self.l.setStyleSheet(f"color: {MUTED.name()};")
        self.v = QLabel("")
        self.v.setFont(font(30, QFont.Bold))
        self.s = QLabel("")
        self.s.setFont(font(T_CAPTION, QFont.Medium))
        self.s.setStyleSheet(f"color: {SOFT.name()};")
        lay.addWidget(self.l)
        lay.addWidget(self.v)
        lay.addWidget(self.s)
        lay.addStretch()

    def set(self, value, sub="", color=CREAM):
        self.v.setText(value)
        self.v.setStyleSheet(f"color: {color.name()};")
        self.s.setText(sub)


class MonthBars(QWidget):
    """Income vs bills paid, side by side, for the last months."""

    def __init__(self):
        super().__init__()
        self.data = []
        self.setMinimumHeight(220)

    def set_data(self, data):
        self.data = data
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(8, 34, -8, -30)
        p.setFont(font(T_CAPTION, QFont.DemiBold))
        # legend
        lx = self.width() - 230
        for color, label in ((OK_GREEN, "Income"), (CREAM, "Bills paid")):
            p.setPen(Qt.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(lx, 8, 12, 12), 3, 3)
            p.setPen(SOFT)
            p.drawText(QRectF(lx + 18, 2, 100, 24), Qt.AlignLeft | Qt.AlignVCenter, label)
            lx += 110
        if not self.data:
            return
        top = max([max(i, o) for _, i, o in self.data] + [1])
        n = len(self.data)
        slot = rect.width() / n
        bw = min(26, slot * 0.28)
        p.setPen(QPen(rgba(CREAM, 22), 1))
        p.drawLine(QPointF(rect.left(), rect.bottom()), QPointF(rect.right(), rect.bottom()))
        for k, (label, inc, out) in enumerate(self.data):
            cx = rect.left() + slot * (k + 0.5)
            for x, v, color in ((cx - bw - 3, inc, OK_GREEN), (cx + 3, out, CREAM)):
                hgt = rect.height() * v / top
                p.setPen(Qt.NoPen)
                p.setBrush(color if v else rgba(CREAM, 20))
                p.drawRoundedRect(QRectF(x, rect.bottom() - max(hgt, 3), bw, max(hgt, 3)), 6, 6)
            p.setPen(MUTED)
            p.drawText(QRectF(cx - slot / 2, rect.bottom() + 6, slot, 22), Qt.AlignCenter, label)


class OverviewPage(QWidget):
    changed = Signal()
    go_bills = Signal()

    def __init__(self, ledger, mode, notify):
        super().__init__()
        self.ledger, self.mode, self.notify = ledger, mode, notify
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(18)

        grid = QGridLayout()
        grid.setSpacing(18)
        self.c_bal = StatCard("Balance")
        self.c_month = StatCard("This month")
        self.c_open = StatCard("Bills to pay")
        self.c_proj = StatCard("End of month (forecast)")
        for i, c in enumerate((self.c_bal, self.c_month, self.c_open, self.c_proj)):
            grid.addWidget(c, 0, i)
        lay.addLayout(grid)

        row = QHBoxLayout()
        row.setSpacing(18)
        chart_l = QVBoxLayout()
        t = QLabel("Last 6 months")
        t.setFont(font(T_BODY, QFont.DemiBold))
        t.setStyleSheet(f"color: {CREAM.name()};")
        chart_l.addWidget(t)
        self.chart = MonthBars()
        chart_l.addWidget(self.chart, 1)
        row.addWidget(card(chart_l, (24, 18, 24, 14)), 3)

        up_l = QVBoxLayout()
        up_l.setSpacing(8)
        t2 = QLabel("Coming up")
        t2.setFont(font(T_BODY, QFont.DemiBold))
        t2.setStyleSheet(f"color: {CREAM.name()};")
        up_l.addWidget(t2)
        self.upcoming = QVBoxLayout()
        self.upcoming.setSpacing(6)
        up_l.addLayout(self.upcoming)
        up_l.addStretch()
        see = GlassButton("See all bills", height=40, px=14)
        see.clicked.connect(self.go_bills.emit)
        up_l.addWidget(see, 0, Qt.AlignLeft)
        row.addWidget(card(up_l, (24, 18, 24, 18)), 2)
        lay.addLayout(row, 1)

        ob = QHBoxLayout()
        ob.setSpacing(12)
        self.f_open = line_edit("0,00", 180)
        self.f_open.returnPressed.connect(self.save_opening)
        btn = GlassButton("Save")
        btn.clicked.connect(self.save_opening)
        self.f_open.setToolTip("What you had before you began tracking")
        ob.addLayout(field("STARTING BALANCE (R$)", self.f_open))
        ob.addLayout(field(" ", btn))
        ob.addStretch()
        self.btn_xlsx = GlassButton("Export report XLSX")
        ob.addLayout(field(" ", self.btn_xlsx))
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
                w.deleteLater()

    def refresh(self):
        s = self.ledger.summary()
        self.f_open.setText(core.fmt_money(s.opening))
        self.c_bal.set(money(s.balance), f"{money(s.income)} in  ·  {money(s.paid)} out",
                       DANGER if s.balance < 0 else CREAM)
        net = s.month_income - s.month_paid
        self.c_month.set(("+" if net >= 0 else "") + money(net),
                         f"{money(s.month_income)} in  ·  {money(s.month_paid)} paid",
                         OK_GREEN if net >= 0 else DANGER)
        if s.overdue_count:
            sub = f"{s.overdue_count} overdue · {money(s.overdue_total)}"
            color = DANGER
        elif s.due_soon_count:
            sub = f"{s.due_soon_count} due in the next 7 days"
            color = CREAM_HI
        else:
            sub, color = "Nothing urgent", CREAM
        self.c_open.set(money(s.open_total), sub, color)
        self.c_proj.set(money(s.projected), "after bills due this month + expected income",
                        DANGER if s.projected < 0 else CREAM)
        self.chart.set_data(self.ledger.monthly(6))

        self._clear_upcoming()
        todo = self.ledger.bills((finance.OVERDUE, finance.DUE_SOON, finance.OPEN))[:6]
        if not todo:
            l = QLabel("No open bills. Nice.")
            l.setStyleSheet(f"color: {MUTED.name()};")
            l.setFont(font(T_BODY))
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
