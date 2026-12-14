"""Manual entry: forgiving dates, the company document rule, and the New entry sheet end to end
(headless Qt; skipped when PySide6 isn't installed)."""
import os
import sqlite3
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from synvox_invoice import finance  # noqa: E402

TODAY = date(2026, 12, 10)


@pytest.mark.parametrize("text, want", [
    ("15/12/2026", date(2026, 12, 15)),
    ("15/12/26", date(2026, 12, 15)),
    ("15/01", date(2026, 1, 15)),
    ("15", date(2026, 12, 15)),
    ("15-12-2026", date(2026, 12, 15)),
    ("15.12.2026", date(2026, 12, 15)),
    ("today", TODAY), ("Hoje", TODAY), ("ontem", date(2026, 12, 9)), ("tomorrow", date(2026, 12, 11)),
])
def test_parse_user_date(text, want):
    assert finance.parse_user_date(text, TODAY) == want


@pytest.mark.parametrize("text", ["", "31/02", "abc", "1/2/3/4", "40"])
def test_parse_user_date_rejects(text):
    assert finance.parse_user_date(text, TODAY) is None


def test_only_personal_takes_manual_entries():
    assert finance.MANUAL_ENTRY == {"company": False, "personal": True}


def test_income_keeps_its_document(tmp_path):
    led = finance.Ledger.for_mode("company", str(tmp_path))
    led.add_income("Client A", 900, received=TODAY, document="/docs/nf-77.pdf")
    assert led.incomes()[0].document == "/docs/nf-77.pdf"
    led.close()


def test_old_books_get_the_document_column(tmp_path):
    path = os.path.join(tmp_path, "ledger_personal.db")
    db = sqlite3.connect(path)                      # a 1.4 book: incomes without `document`
    db.executescript("""
        CREATE TABLE incomes (id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL DEFAULT '',
            amount REAL NOT NULL, received TEXT NOT NULL, category TEXT NOT NULL DEFAULT 'Other',
            recurring INTEGER NOT NULL DEFAULT 0, notes TEXT NOT NULL DEFAULT '',
            created TEXT NOT NULL DEFAULT (date('now')));
        INSERT INTO incomes (source, amount, received) VALUES ('Salary', 3000, '2026-12-01');
    """)
    db.commit()
    db.close()
    led = finance.Ledger(path)
    assert led.incomes()[0].document == ""
    led.add_income("Gift", 50, received=TODAY)
    assert len(led.incomes()) == 2
    led.close()


# ---------- the sheet, headless ----------
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    from synvox_invoice.app import App
    w = App()
    yield w
    if w.ledger:
        w.ledger.close()
    w.deleteLater()


def test_personal_bill_and_income_by_hand(window):
    from synvox_invoice import finance_ui as fui
    window.open_mode("personal")
    assert window.btn_new.isVisible() or window.tabs.index() == fui.T_OVERVIEW
    window.new_entry(fui.BILL)
    e = window.entry
    e.f_amount.setText("212,40")
    e.f_name.setText("Enel")
    e.f_date.setText("15/12/2026")
    e.save()
    b = window.ledger.bills()[0]
    assert (b.supplier, b.amount, b.due) == ("Enel", 212.40, date(2026, 12, 15))

    window.new_entry(fui.INCOME)
    e.f_amount.setText("3.500,00")
    e.f_name.setText("Employer")
    e.sw.setChecked(True)
    e.save()
    i = window.ledger.incomes()[0]
    assert (i.source, i.amount, i.recurring) == ("Employer", 3500.0, True)


def test_personal_already_paid_bill(window):
    from synvox_invoice import finance_ui as fui
    window.open_mode("personal")
    window.new_entry(fui.BILL)
    e = window.entry
    e.f_amount.setText("55,90")
    e.f_name.setText("Netflix")
    e.sw.setChecked(True)
    e.save()
    assert window.ledger.bills()[0].paid_on == date.today()


def test_sheet_refuses_incomplete_entries(window):
    from synvox_invoice import finance_ui as fui
    window.open_mode("personal")
    window.new_entry(fui.BILL)
    window.entry.f_name.setText("No amount")
    window.entry.save()
    assert window.ledger.bills() == []


def test_company_income_needs_a_document(window):
    from synvox_invoice import finance_ui as fui
    window.open_mode("company")
    window.new_entry(fui.BILL)                  # company: the sheet forces Income
    e = window.entry
    assert e.kind == fui.INCOME and not e.kind_seg.isVisibleTo(e)
    e.f_amount.setText("900,00")
    e.f_name.setText("Client A")
    e.save()
    assert window.ledger.incomes() == []        # no document, no entry
    e.doc = "/docs/nf-77.pdf"
    e.save()
    assert window.ledger.incomes()[0].document == "/docs/nf-77.pdf"
    assert window.ledger.bills() == []


def test_header_action_follows_space_and_tab(window):
    from synvox_invoice import finance_ui as fui
    window.open_mode("company")
    window.tabs.set_index(fui.T_OVERVIEW)
    assert window.btn_new.isHidden()
    window.tabs.set_index(fui.T_BILLS)
    assert "Scan" in window.btn_new.text()
    window.open_mode("personal")
    window.tabs.set_index(fui.T_INCOME)
    assert "income" in window.btn_new.text()
