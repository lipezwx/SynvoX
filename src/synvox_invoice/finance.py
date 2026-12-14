"""
synvox_invoice.finance
A small local ledger: bills to pay (fed by the invoice scanner), income received, and the
running balance. One SQLite book per mode ("company" or "personal"), so the two never mix.
No GUI code here, so it can be tested or reused from scripts.
"""
import os
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

from . import categorize, core
from .i18n import long_date, tr, trc, trn

MODES = {
    "company": "Company",
    "personal": "Personal",
}

BILL_CATEGORIES = {
    "company": ["Suppliers", "Freight", "Services", "Taxes", "Payroll", "Rent", "Utilities", "Other"],
    "personal": ["Housing", "Utilities", "Groceries", "Dining", "Transport", "Health", "Education",
                 "Subscriptions", "Leisure", "Credit card", "Other"],
}
INCOME_CATEGORIES = {
    "company": ["Sales", "Services", "Financial", "Other"],
    "personal": ["Salary", "Freelance", "Investments", "Refund", "Gift", "Other"],
}

# Company books are audited: every entry needs a document behind it. Bills come in through the
# scanner (the PDF is the document) and income needs an attached receipt or invoice. Personal
# books can take entries typed by hand.
MANUAL_ENTRY = {"company": False, "personal": True}

# bill status, computed from the dates (never stored)
PAID, OVERDUE, DUE_SOON, OPEN = "Paid", "Overdue", "Due soon", "Open"
DUE_SOON_DAYS = 7

SCHEMA = """
CREATE TABLE IF NOT EXISTS bills (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier  TEXT NOT NULL DEFAULT '',
    number    TEXT NOT NULL DEFAULT '',
    amount    REAL NOT NULL,
    issued    TEXT,                 -- ISO dates (YYYY-MM-DD)
    due       TEXT,
    paid_on   TEXT,
    category  TEXT NOT NULL DEFAULT 'Other',
    source    TEXT NOT NULL DEFAULT '',   -- PDF the bill was scanned from, if any
    notes     TEXT NOT NULL DEFAULT '',
    created   TEXT NOT NULL DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS incomes (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    source    TEXT NOT NULL DEFAULT '',
    amount    REAL NOT NULL,
    received  TEXT NOT NULL,
    category  TEXT NOT NULL DEFAULT 'Other',
    recurring INTEGER NOT NULL DEFAULT 0,  -- 1 = repeats monthly (for the forecast)
    notes     TEXT NOT NULL DEFAULT '',
    document  TEXT NOT NULL DEFAULT '',   -- receipt / NF backing the entry (required in company mode)
    created   TEXT NOT NULL DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""


def _iso(d):
    return d.isoformat() if d else None


def _d(s):
    return date.fromisoformat(s) if s else None


_WORDS = {"today": 0, "hoje": 0, "yesterday": -1, "ontem": -1, "tomorrow": 1, "amanha": 1,
          "amanhã": 1}


def parse_user_date(text, today=None):
    """Forgiving date entry for people, not parsers. Returns a date or None.
    Accepts DD/MM/YYYY, DD/MM/YY, DD/MM (this year), DD (this month), '-' or '.' as separators,
    and the words today / yesterday / tomorrow (also in Portuguese)."""
    today = today or date.today()
    s = (text or "").strip().lower()
    if not s:
        return None
    if s in _WORDS:
        return today + timedelta(days=_WORDS[s])
    parts = [p for p in s.replace("-", "/").replace(".", "/").split("/") if p]
    if not parts or not all(p.isdigit() for p in parts) or len(parts) > 3:
        return None
    d = int(parts[0])
    m = int(parts[1]) if len(parts) > 1 else today.month
    y = int(parts[2]) if len(parts) > 2 else today.year
    if len(parts) > 2 and y < 100:
        y += 2000
    try:
        return date(y, m, d)
    except ValueError:
        return None


@dataclass
class Bill:
    id: int
    supplier: str
    number: str
    amount: float
    issued: date
    due: date
    paid_on: date
    category: str
    source: str
    notes: str

    def status(self, today=None):
        today = today or date.today()
        if self.paid_on:
            return PAID
        if self.due and self.due < today:
            return OVERDUE
        if self.due and self.due <= today + timedelta(days=DUE_SOON_DAYS):
            return DUE_SOON
        return OPEN


@dataclass
class Income:
    id: int
    source: str
    amount: float
    received: date
    category: str
    recurring: bool
    notes: str
    document: str = ""


@dataclass
class Summary:
    opening: float          # opening balance the user set
    income: float           # all income received up to today
    paid: float             # all bills paid up to today
    balance: float          # opening + income - paid
    open_total: float       # bills not paid yet
    overdue_total: float
    overdue_count: int
    due_soon_total: float
    due_soon_count: int
    month_income: float     # this calendar month
    month_paid: float
    projected: float        # balance after paying every open bill due by the end of the month,
                            # plus recurring income still expected this month
    due_month: float = 0.0  # unpaid bills due by the end of this month (overdue included)


@dataclass
class Brief:
    """The daily summary on Overview: one headline, a few short lines, and the daily allowance."""
    date_label: str         # "Monday, 7 December"
    headline: str
    lines: list             # [(text, tone)], tone in "good" | "warn" | "bad" | "info"
    mood: str               # overall tone of the day, same values
    balance: float          # money available right now
    projected: float        # where the month should end
    safe_per_day: float     # what can be spent per day until the month ends (0 when short)
    days_left: int          # days left in the month, today included
    expected: float         # recurring income still expected this month
    untidy: int             # entries in "Other" that the rules or your history can sort
    short_on: date = None   # first day the balance goes below zero this month (None: never)
    rescue: str = ""        # the income that brings it back


@dataclass
class Flow:
    """One movement of money between today and the end of the month, with the balance right after."""
    when: date              # the day it counts: overdue or undated bills and late income count today
    due: date               # the date on the bill or the usual day of the income (None: no date)
    name: str
    amount: float           # + money in, − money out
    after: float            # balance right after this movement
    kind: str               # BILL_KIND | INCOME_KIND
    late: bool              # an overdue bill, or recurring income past its usual day
    expected: bool          # recurring income forecast from last month, not an entry in the book
    ref: int                # bill or income id


@dataclass
class Ahead:
    """The rest of the month, in order: what goes out, what comes in, and the balance after each."""
    start: float            # balance now (same as Summary.balance)
    flows: list             # [Flow], in the order they happen
    end: float              # balance when the month ends (same as Summary.projected)
    month_end: date
    low: float              # lowest balance on the way (start included)
    short_on: date          # first day the balance goes below zero (None: never)
    short_by: float         # how far below zero it goes at the lowest (0 when it never does)
    rescue: str             # the income that brings it back above zero ('' when none does)
    safe_per_day: float     # what can be spent each day without going below zero at any point


@dataclass
class CategoryMonth:
    """A bill category this month next to last month, and its monthly limit (0 = none)."""
    category: str
    month: float            # this month: paid this month, plus unpaid due by the month's end
    last: float             # paid last month
    limit: float


_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December"]
BILL_KIND, INCOME_KIND = categorize.BILL, categorize.INCOME


def _r(v):
    return "R$ " + core.fmt_money(v)


def month_end(d):
    first = d.replace(day=1)
    return (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)


LIMIT_KEY = "limit:"          # settings key prefix: monthly limit per bill category


class Ledger:
    def __init__(self, path, mode="personal"):
        self.path = path
        self.mode = mode
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(incomes)")}
        if "document" not in cols:                        # books made before 1.5
            self.db.execute("ALTER TABLE incomes ADD COLUMN document TEXT NOT NULL DEFAULT ''")
        self.db.commit()

    @classmethod
    def for_mode(cls, mode, folder):
        if mode not in MODES:
            raise ValueError(f"unknown mode {mode!r}")
        return cls(os.path.join(folder, f"ledger_{mode}.db"), mode)

    def close(self):
        self.db.close()

    # ---------- settings ----------
    def get(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def set(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, str(value)))
        self.db.commit()

    @property
    def opening_balance(self):
        return float(self.get("opening_balance", 0) or 0)

    @opening_balance.setter
    def opening_balance(self, v):
        self.set("opening_balance", float(v))

    # ---------- bills ----------
    def add_bill(self, supplier, amount, due=None, issued=None, number="", category="Other",
                 source="", notes="", paid_on=None):
        if amount is None or amount <= 0:
            raise ValueError("amount must be greater than zero")
        cur = self.db.execute(
            "INSERT INTO bills (supplier, number, amount, issued, due, paid_on, category, source, notes)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (supplier.strip(), str(number).strip(), round(float(amount), 2), _iso(issued), _iso(due),
             _iso(paid_on), category, source, notes))
        self.db.commit()
        return cur.lastrowid

    def has_bill(self, supplier, number, amount):
        """Same supplier + number + amount = the same bill scanned twice."""
        if not number:
            return False
        row = self.db.execute(
            "SELECT 1 FROM bills WHERE lower(supplier)=lower(?) AND number=? AND abs(amount-?)<0.005",
            (supplier.strip(), str(number).strip(), float(amount))).fetchone()
        return row is not None

    def add_bill_from_row(self, row, category="Suppliers", source="", installments=None, extra_notes=""):
        """Takes a scanner row (core.HEADERS order, text cells). Returns the new id (the first one
        when the document is split in installments), or None when the same bill is already in the
        book. Raises ValueError on an unusable row.
        installments: [(number, due date, amount)] read from the document (duplicatas / parcelas);
        used only when there are two or more and they add up to the row's amount, so each one
        becomes its own bill with its own due date."""
        amount = core.parse_money(row[core.VAL])
        if not amount:
            raise ValueError(tr("the bill has no amount"))
        supplier = row[core.FORN].strip() or tr("Unknown supplier")
        number = row[core.NF].strip()
        notes = " · ".join(x for x in (row[core.PED] and f"PO {row[core.PED]}",
                                        row[core.ADIC].strip(), extra_notes) if x)
        issued = core.parse_date(row[core.EMIS])
        inst = [p for p in (installments or []) if p[2]]
        if len(inst) > 1 and abs(sum(p[2] for p in inst) - amount) < 0.02:
            first = None
            for k, (n, due, val) in enumerate(inst, 1):
                num = f"{number}/{n or k}" if number else str(n or k)
                if self.has_bill(supplier, num, val):
                    continue
                new = self.add_bill(supplier, val, due=due, issued=issued, number=num,
                                    category=category, source=source,
                                    notes=" · ".join(x for x in (tr("installment {k} of {n}", k=k, n=len(inst)),
                                                                 notes) if x))
                first = first or new
            return first
        if self.has_bill(supplier, number, amount):
            return None
        return self.add_bill(supplier, amount, due=core.parse_date(row[core.VENC]), issued=issued,
                             number=number, category=category, source=source, notes=notes)

    def bills(self, status=None, today=None):
        rows = self.db.execute(
            "SELECT id, supplier, number, amount, issued, due, paid_on, category, source, notes"
            " FROM bills ORDER BY paid_on IS NOT NULL, coalesce(due, '9999'), id").fetchall()
        out = [Bill(r[0], r[1], r[2], r[3], _d(r[4]), _d(r[5]), _d(r[6]), r[7], r[8], r[9])
               for r in rows]
        if status:
            want = {status} if isinstance(status, str) else set(status)
            out = [b for b in out if b.status(today) in want]
        return out

    def set_paid(self, bill_id, paid_on=None):
        """paid_on=None marks it unpaid again."""
        self.db.execute("UPDATE bills SET paid_on=? WHERE id=?", (_iso(paid_on), bill_id))
        self.db.commit()

    def update_bill(self, bill_id, **fields):
        allowed = {"supplier", "number", "amount", "issued", "due", "paid_on", "category", "notes"}
        sets, vals = [], []
        for k, v in fields.items():
            if k not in allowed:
                raise ValueError(f"unknown field {k}")
            if isinstance(v, date):
                v = _iso(v)
            sets.append(f"{k}=?")
            vals.append(v)
        if sets:
            self.db.execute(f"UPDATE bills SET {', '.join(sets)} WHERE id=?", (*vals, bill_id))
            self.db.commit()

    def delete_bill(self, bill_id):
        self.db.execute("DELETE FROM bills WHERE id=?", (bill_id,))
        self.db.commit()

    # ---------- income ----------
    def add_income(self, source, amount, received=None, category="Other", recurring=False, notes="",
                   document=""):
        if amount is None or amount <= 0:
            raise ValueError("amount must be greater than zero")
        cur = self.db.execute(
            "INSERT INTO incomes (source, amount, received, category, recurring, notes, document)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (source.strip(), round(float(amount), 2), _iso(received or date.today()), category,
             int(bool(recurring)), notes, document or ""))
        self.db.commit()
        return cur.lastrowid

    def incomes(self):
        rows = self.db.execute(
            "SELECT id, source, amount, received, category, recurring, notes, document FROM incomes"
            " ORDER BY received DESC, id DESC").fetchall()
        return [Income(r[0], r[1], r[2], _d(r[3]), r[4], bool(r[5]), r[6], r[7]) for r in rows]

    def delete_income(self, income_id):
        self.db.execute("DELETE FROM incomes WHERE id=?", (income_id,))
        self.db.commit()

    # ---------- categories ----------
    def _history(self, kind):
        if kind == BILL_KIND:
            return self.db.execute("SELECT supplier, category FROM bills").fetchall()
        return self.db.execute("SELECT source, category FROM incomes").fetchall()

    def suggest_category(self, name, kind, extra=""):
        """(category, how) for a new entry called `name`; how is "learned" (you filed this name
        under that category before), "rule" (keyword rules) or None (no idea: keep the default)."""
        key = categorize.name_key(name)
        if key:
            votes = {}
            for n, cat in self._history(kind):
                if cat != "Other" and categorize.name_key(n) == key:
                    votes[cat] = votes.get(cat, 0) + 1
            if votes:
                return max(votes.items(), key=lambda kv: kv[1])[0], "learned"
        cat = categorize.rule_category(name, kind, self.mode, extra)
        valid = (BILL_CATEGORIES if kind == BILL_KIND else INCOME_CATEGORIES)[self.mode]
        if cat in valid:
            return cat, "rule"
        return None, None

    def set_category(self, kind, ids, category):
        table = "bills" if kind == BILL_KIND else "incomes"
        self.db.executemany(f"UPDATE {table} SET category=? WHERE id=?", [(category, i) for i in ids])
        self.db.commit()

    def tidy_suggestions(self):
        """[(kind, id, name, category)] for entries filed under "Other" that can be sorted."""
        out = []
        for kind, rows in ((BILL_KIND, [(b.id, b.supplier, b.notes) for b in self.bills()
                                        if b.category == "Other"]),
                           (INCOME_KIND, [(i.id, i.source, i.notes) for i in self.incomes()
                                          if i.category == "Other"])):
            for id_, name, notes in rows:
                cat, _how = self.suggest_category(name, kind, notes)
                if cat and cat != "Other":
                    out.append((kind, id_, name, cat))
        return out

    def apply_tidy(self):
        todo = self.tidy_suggestions()
        for kind, id_, _name, cat in todo:
            self.set_category(kind, [id_], cat)
        return len(todo)

    def spending_by_category(self, today=None):
        """[(category, total)] for this month's bills, biggest first: bills paid this month,
        plus bills still unpaid that are due this month or already overdue."""
        today = today or date.today()
        month_start = today.replace(day=1)
        month_end = (month_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        totals = {}
        for b in self.bills():
            if b.paid_on:
                inside = month_start <= b.paid_on <= month_end
            else:
                inside = bool(b.due) and b.due <= month_end
            if inside:
                totals[b.category] = totals.get(b.category, 0.0) + b.amount
        return sorted(totals.items(), key=lambda kv: -kv[1])

    def limits(self):
        """{category: monthly limit} the user set for bill categories."""
        rows = self.db.execute("SELECT key, value FROM settings WHERE key LIKE ?", (LIMIT_KEY + "%",))
        out = {}
        for k, v in rows:
            try:
                if float(v) > 0:
                    out[k[len(LIMIT_KEY):]] = float(v)
            except ValueError:
                pass
        return out

    def set_limit(self, category, value):
        """Monthly limit for a bill category; None or 0 removes it."""
        if value and value > 0:
            self.set(LIMIT_KEY + category, round(float(value), 2))
        else:
            self.db.execute("DELETE FROM settings WHERE key=?", (LIMIT_KEY + category,))
            self.db.commit()

    def category_months(self, today=None):
        """[CategoryMonth] for the bill categories that matter this month: anything spent this
        month or last month, or with a limit. Both months count money by when it leaves:
        this month is what was paid plus what is still due by its end (overdue included, as in
        spending_by_category); last month is what was paid in it. Biggest this month first."""
        today = today or date.today()
        this = dict(self.spending_by_category(today))
        prev_end = today.replace(day=1) - timedelta(days=1)
        prev_start = prev_end.replace(day=1)
        last = {}
        for b in self.bills():
            if b.paid_on and prev_start <= b.paid_on <= prev_end:
                last[b.category] = last.get(b.category, 0.0) + b.amount
        limits = self.limits()
        rows = [CategoryMonth(c, round(this.get(c, 0.0), 2), round(last.get(c, 0.0), 2), limits.get(c, 0.0))
                for c in set(this) | set(last) | set(limits)]
        rows.sort(key=lambda r: (-r.month, -r.limit, -r.last, r.category))
        return rows

    def month_ahead(self, today=None):
        """Every movement left this month, in order, with the balance after each (see Ahead).
        Bills that are overdue or have no date count today. Income dated later this month counts
        on its date; recurring income that hasn't landed yet counts on the day it came last time
        (today if that day has passed). On the same day, income counts before bills."""
        today = today or date.today()
        end_of_month = month_end(today)
        start = self.summary(today).balance
        raw = []                       # (when, order, due, name, amount, kind, late, expected, id)
        for b in self.bills():
            if b.paid_on or (b.due and b.due > end_of_month):
                continue
            when = b.due if b.due and b.due >= today else today
            raw.append((when, 1, b.due or today, b.supplier, -b.amount, BILL_KIND,
                        bool(b.due and b.due < today), False, b.id))
        for i in self.incomes():
            if today < i.received <= end_of_month:
                raw.append((i.received, 0, i.received, i.source, i.amount, INCOME_KIND, False, False, i.id))
        for i in self.expected_income(today):
            usual = today.replace(day=min(i.received.day, end_of_month.day))
            raw.append((max(usual, today), 0, usual, i.source, i.amount, INCOME_KIND, usual < today, True, i.id))
        raw.sort(key=lambda f: (f[0], f[1], f[2], f[3].lower()))

        flows, bal = [], start
        low, short_on, rescue = start, (today if start < 0 else None), ""
        # safe per day: spending d a day must keep the balance >= 0 just before each income lands
        # (that's when it is lowest) and at the end of the month
        days_left = (end_of_month - today).days + 1
        checks = []
        for when, _o, due, name, amount, kind, late, expected, ref in raw:
            if kind == INCOME_KIND:
                checks.append((bal, (when - today).days))
                if short_on and not rescue and bal + amount >= 0:
                    rescue = name
            bal = round(bal + amount, 2)
            flows.append(Flow(when, due, name, amount, bal, kind, late, expected, ref))
            if bal < low:
                low = bal
            if bal < 0 and short_on is None:
                short_on = when
        checks.append((bal, days_left))
        if any(b < 0 for b, _d in checks) or start < 0:
            safe = 0.0
        else:
            safe = min((b / d for b, d in checks if d > 0), default=0.0)
        return Ahead(start, flows, bal, end_of_month, low, short_on, round(max(0.0, -low), 2),
                     rescue, round(safe, 2))

    # ---------- balance ----------
    def summary(self, today=None):
        today = today or date.today()
        month_start = today.replace(day=1)
        month_end = (month_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)

        incomes = self.incomes()
        bills = self.bills()
        income = sum(i.amount for i in incomes if i.received <= today)
        paid = sum(b.amount for b in bills if b.paid_on and b.paid_on <= today)
        opening = self.opening_balance
        balance = opening + income - paid

        unpaid = [b for b in bills if not b.paid_on]
        overdue = [b for b in unpaid if b.status(today) == OVERDUE]
        soon = [b for b in unpaid if b.status(today) == DUE_SOON]

        month_income = sum(i.amount for i in incomes if month_start <= i.received <= month_end)
        month_paid = sum(b.amount for b in bills if b.paid_on and month_start <= b.paid_on <= month_end)

        # forecast: income dated later this month, recurring income that has not landed yet,
        # minus every unpaid bill due by the end of the month (overdue and undated ones too)
        later = sum(i.amount for i in incomes if today < i.received <= month_end)
        expected = sum(i.amount for i in self.expected_income(today))
        due_by_end = sum(b.amount for b in unpaid if not b.due or b.due <= month_end)
        projected = balance + later + expected - due_by_end

        return Summary(
            opening=opening, income=income, paid=paid, balance=balance,
            open_total=sum(b.amount for b in unpaid),
            overdue_total=sum(b.amount for b in overdue), overdue_count=len(overdue),
            due_soon_total=sum(b.amount for b in soon), due_soon_count=len(soon),
            month_income=month_income, month_paid=month_paid, projected=projected,
            due_month=due_by_end)

    def expected_income(self, today=None):
        """Recurring income not received yet this month (by source)."""
        today = today or date.today()
        month_start = today.replace(day=1)
        month_end = (month_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        incomes = self.incomes()
        out, seen = [], set()
        for i in incomes:
            k = i.source.lower()
            if not i.recurring or k in seen:
                continue
            seen.add(k)
            if not any(j.source.lower() == k and month_start <= j.received <= month_end
                       for j in incomes):
                out.append(i)
        return out

    def daily_brief(self, today=None):
        """Plain-language status of the books for today (see Brief)."""
        today = today or date.today()
        s = self.summary(today)
        month_start = today.replace(day=1)
        month_end = (month_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        days_left = (month_end - today).days + 1
        bills, incomes = self.bills(), self.incomes()
        untidy = len(self.tidy_suggestions())
        label = long_date(today)
        expected = self.expected_income(today)
        exp_total = sum(i.amount for i in expected)

        if not bills and not incomes:
            return Brief(label, tr("A clean slate."),
                         [(tr("Add what comes in and what you owe; the summary fills itself in."),
                           "info")], "info", s.balance, s.projected, 0.0, days_left, 0.0, 0)

        unpaid = [b for b in bills if not b.paid_on]
        overdue = [b for b in unpaid if b.status(today) == OVERDUE]
        today_due = [b for b in unpaid if b.due == today]
        week = [b for b in unpaid if b.due and today <= b.due <= today + timedelta(days=DUE_SOON_DAYS)]
        ahead = self.month_ahead(today)
        safe = ahead.safe_per_day
        dips = ahead.short_on is not None and s.projected >= 0     # short for a while, fine by the end

        lines = []
        if overdue:
            lines.append((trn("{n} overdue · {total} ({name}, {date})",
                              "{n} overdue · {total} (oldest: {name}, {date})", len(overdue),
                             total=_r(sum(b.amount for b in overdue)), name=overdue[0].supplier,
                             date=f"{overdue[0].due:%d/%m}"), "bad"))
        # what's due when, what's still coming in and where the money goes have their own cards
        # on the page; the brief keeps to what needs attention and the month in one line
        if not overdue and not week:
            lines.append((tr("Nothing due in the next 7 days"), "good"))
        spend = self.spending_by_category(today)
        if spend:
            total = sum(v for _c, v in spend)
            top, top_v = spend[0]
            if top == "Other" and len(spend) > 1:
                lines.append((tr("This month: {inc} in, {out} in bills · {where}", inc=_r(s.month_income),
                                 out=_r(total), where=tr("{pct}% still sits in Other",
                                                         pct=round(100 * top_v / total))), "info"))
            else:
                lines.append((tr("This month: {inc} in, {out} in bills", inc=_r(s.month_income),
                                 out=_r(total)), "info"))
        if s.projected < 0:
            lines.append((tr("After this month's bills you'd be {total} short", total=_r(-s.projected)), "bad"))
        else:
            if dips:
                when = f"{ahead.short_on:%d/%m}"
                lines.append((tr("Short by {total} on {date}, before {name} comes in", total=_r(ahead.short_by),
                                 date=when, name=ahead.rescue) if ahead.rescue else
                              tr("Short by {total} on {date}", total=_r(ahead.short_by), date=when), "bad"))
            lines.append((tr("Month should end around {total} once every bill is paid",
                             total=_r(s.projected)), "good"))

        if overdue:
            headline = trn("{n} bill overdue. Start there.", "{n} bills overdue. Start there.", len(overdue))
            mood = "bad"
        elif s.projected < 0:
            headline = tr("Heads up: this month ends short.")
            mood = "bad"
        elif dips:
            headline = tr("Heads up: money runs short on {date}.", date=f"{ahead.short_on:%d/%m}")
            mood = "bad"
        elif today_due:
            headline = tr("{name} is due today.", name=today_due[0].supplier)
            mood = "warn"
        elif week:
            headline = tr("A few bills this week, all covered.") if s.projected >= 0 else \
                tr("A few bills this week.")
            mood = "warn"
        else:
            headline = tr("All calm. You're on track.")
            mood = "good"
        return Brief(label, headline, lines, mood, s.balance, s.projected, safe, days_left,
                     exp_total, untidy, ahead.short_on, ahead.rescue)

    def monthly(self, months=6, today=None):
        """[(label 'MM/YYYY', income, paid)] for the last `months` months, oldest first."""
        today = today or date.today()
        y, m = today.year, today.month
        keys = []
        for _ in range(months):
            keys.append((y, m))
            y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        keys.reverse()
        inc = {k: 0.0 for k in keys}
        out = {k: 0.0 for k in keys}
        for i in self.incomes():
            k = (i.received.year, i.received.month)
            if k in inc:
                inc[k] += i.amount
        for b in self.bills():
            if b.paid_on:
                k = (b.paid_on.year, b.paid_on.month)
                if k in out:
                    out[k] += b.amount
        return [(f"{mm:02d}/{yy}", inc[(yy, mm)], out[(yy, mm)]) for yy, mm in keys]

    # ---------- export ----------
    def export_xlsx(self, path, title="Synvox"):
        """Bills, Income and Summary sheets in one workbook (overwrites)."""
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill

        head_font = Font(bold=True, color="F6EECA")
        head_fill = PatternFill("solid", fgColor="0D1311")

        def sheet(ws, headers, rows, widths, money_cols=(), date_cols=()):
            ws.append(headers)
            for c in ws[1]:
                c.font, c.fill = head_font, head_fill
                c.alignment = Alignment(horizontal="center", vertical="center")
            for r in rows:
                ws.append(r)
            for i, w in enumerate(widths):
                ws.column_dimensions[chr(65 + i)].width = w
            for row in ws.iter_rows(min_row=2):
                for c in row:
                    if c.column - 1 in money_cols:
                        c.number_format = "#,##0.00"
                    elif c.column - 1 in date_cols:
                        c.number_format = "dd/mm/yyyy"
            ws.freeze_panes = "A2"

        wb = Workbook()
        ws = wb.active
        ws.title = tr("Bills")
        today = date.today()
        sheet(ws, [tr(h) for h in ("Status", "Supplier", "Number", "Category", "Amount", "Issued", "Due",
                                   "Paid on", "Notes")],
              [[tr(b.status(today)), b.supplier, b.number, tr(b.category), b.amount, b.issued, b.due,
                b.paid_on, b.notes] for b in self.bills()],
              [11, 36, 14, 16, 14, 12, 12, 12, 40], money_cols=(4,), date_cols=(5, 6, 7))
        sheet(wb.create_sheet(tr("Income")), [tr(h) for h in ("Source", "Category", "Amount", "Received",
                                                              "Monthly", "Notes", "Document")],
              [[i.source, tr(i.category), i.amount, i.received, tr("yes") if i.recurring else "",
                i.notes, os.path.basename(i.document)] for i in self.incomes()],
              [36, 16, 14, 12, 10, 40, 30], money_cols=(2,), date_cols=(3,))
        s = self.summary(today)
        sheet(wb.create_sheet(tr("Summary")), [title, tr("Value")],
              [[tr("Opening balance"), s.opening], [tr("Income received"), s.income],
               [tr("Bills paid"), s.paid], [tr("Balance"), s.balance], [tr("Open bills"), s.open_total],
               [trc("report", "Overdue"), s.overdue_total], [tr("Projected end of month"), s.projected]],
              [28, 16], money_cols=(1,))
        wb.save(path)
        return path
