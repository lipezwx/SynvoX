import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from synvox_invoice import core, finance  # noqa: E402

TODAY = date(2026, 12, 10)


@pytest.fixture
def book(tmp_path):
    led = finance.Ledger.for_mode("personal", str(tmp_path))
    yield led
    led.close()


def scanned_row(supplier="ACME LTDA", nf="123", value="1.250,00", due="20/12/2026"):
    row = [""] * len(core.HEADERS)
    row[core.FORN], row[core.NF], row[core.VAL], row[core.VENC] = supplier, nf, value, due
    row[core.EMIS] = "01/12/2026"
    row[core.PED] = "4500012345"
    return row


def test_modes_have_separate_books(tmp_path):
    a = finance.Ledger.for_mode("company", str(tmp_path))
    b = finance.Ledger.for_mode("personal", str(tmp_path))
    a.add_bill("X", 10, due=TODAY)
    assert len(a.bills()) == 1 and b.bills() == []
    with pytest.raises(ValueError):
        finance.Ledger.for_mode("nope", str(tmp_path))


def test_scanned_row_becomes_bill_once(book):
    assert book.add_bill_from_row(scanned_row(), source="a.pdf")
    assert book.add_bill_from_row(scanned_row(), source="a.pdf") is None    # duplicate
    (b,) = book.bills()
    assert (b.supplier, b.number, b.amount, b.due) == ("ACME LTDA", "123", 1250.0, date(2026, 12, 20))
    assert "PO 4500012345" in b.notes
    with pytest.raises(ValueError):
        book.add_bill_from_row(scanned_row(value=""))


def test_status(book):
    book.add_bill("late", 1, due=date(2026, 12, 1))
    book.add_bill("soon", 1, due=date(2026, 12, 15))
    book.add_bill("later", 1, due=date(2027, 2, 1))
    pid = book.add_bill("paid", 1, due=date(2026, 12, 1))
    book.set_paid(pid, TODAY)
    st = {b.supplier: b.status(TODAY) for b in book.bills()}
    assert st == {"late": finance.OVERDUE, "soon": finance.DUE_SOON, "later": finance.OPEN,
                  "paid": finance.PAID}
    assert [b.supplier for b in book.bills(finance.OVERDUE, TODAY)] == ["late"]


def test_balance_and_projection(book):
    book.opening_balance = 1000
    book.add_income("Salary", 5000, received=date(2026, 11, 5), recurring=True)
    book.add_income("Gift", 200, received=date(2026, 12, 2))
    rent = book.add_bill("Rent", 1500, due=date(2026, 12, 5))
    book.set_paid(rent, date(2026, 12, 5))
    book.add_bill("Power", 300, due=date(2026, 12, 8))     # overdue
    book.add_bill("School", 800, due=date(2026, 12, 15))   # due soon
    book.add_bill("Insurance", 400, due=date(2027, 1, 20)) # next month

    s = book.summary(TODAY)
    assert s.balance == 1000 + 5000 + 200 - 1500
    assert (s.overdue_count, s.overdue_total) == (1, 300)
    assert (s.due_soon_count, s.due_soon_total) == (1, 800)
    assert s.open_total == 1500
    assert (s.month_income, s.month_paid) == (200, 1500)
    # salary hasn't landed in December yet: expected; insurance is next month: excluded
    assert s.projected == s.balance + 5000 - 300 - 800

    months = book.monthly(2, TODAY)
    assert months == [("11/2026", 5000, 0), ("12/2026", 200, 1500)]


def test_export(book, tmp_path):
    from openpyxl import load_workbook
    book.add_bill("A", 10, due=TODAY)
    book.add_income("B", 20, received=TODAY)
    p = book.export_xlsx(str(tmp_path / "out.xlsx"))
    wb = load_workbook(p)
    assert wb.sheetnames == ["Bills", "Income", "Summary"]
    assert wb["Bills"]["B2"].value == "A" and wb["Income"]["C2"].value == 20


def test_month_ahead_runs_the_balance(book):
    book.opening_balance = 500
    book.add_income("Salary", 3000, received=date(2026, 11, 20), recurring=True)
    book.add_bill("Rent Nov", 1200, due=date(2026, 11, 15), paid_on=date(2026, 11, 15))
    book.add_bill("Groceries Nov", 1500, due=date(2026, 11, 25), paid_on=date(2026, 11, 25))
    book.add_bill("Power", 300, due=date(2026, 12, 8))           # overdue: counts today
    book.add_bill("Fine", 50)                                     # no date: counts today
    book.add_bill("Rent", 1200, due=date(2026, 12, 15))
    book.add_bill("School", 800, due=date(2026, 12, 22))
    book.add_bill("Insurance", 400, due=date(2027, 1, 20))       # next month: left out
    book.add_income("Gift", 200, received=date(2026, 12, 18))    # dated later this month

    a = book.month_ahead(TODAY)
    assert a.start == 800
    assert [(f.when.day, f.name, f.amount, f.after) for f in a.flows] == [
        (10, "Power", -300, 500), (10, "Fine", -50, 450), (15, "Rent", -1200, -750),
        (18, "Gift", 200, -550), (20, "Salary", 3000, 2450), (22, "School", -800, 1650)]
    assert a.flows[0].late and a.flows[4].expected and not a.flows[3].expected
    assert a.end == 1650 == book.summary(TODAY).projected
    assert (a.short_on, a.short_by, a.rescue, a.safe_per_day) == (date(2026, 12, 15), 750, "Salary", 0)

    b = book.daily_brief(TODAY)
    assert b.headline == "1 bill overdue. Start there."
    assert "Short by R$ 750,00 on 15/12, before Salary comes in" in [t for t, _ in b.lines]


def test_safe_per_day_waits_for_the_next_income(book):
    book.opening_balance = 400
    book.add_income("Client", 2000, received=date(2026, 12, 20))
    book.add_bill("Supplier", 600, due=date(2026, 12, 28))
    a = book.month_ahead(TODAY)
    assert a.short_on is None and a.end == 1800
    # 400 has to last the 10 days until the client pays; after that there is plenty
    assert a.safe_per_day == 40
    assert book.daily_brief(TODAY).safe_per_day == 40


def test_brief_warns_about_a_dip_before_payday(book):
    book.opening_balance = 100
    book.add_bill("Rent", 300, due=date(2026, 12, 15))
    book.add_income("Client", 1000, received=date(2026, 12, 20))
    b = book.daily_brief(TODAY)
    assert b.headline == "Heads up: money runs short on 15/12." and b.mood == "bad"
    assert b.projected == 800 and b.safe_per_day == 0


def test_categories_against_last_month_and_limits(book):
    book.add_bill("Mercado", 400, due=date(2026, 11, 10), paid_on=date(2026, 11, 10), category="Groceries")
    book.add_bill("Enel Nov", 100, due=date(2026, 11, 12), paid_on=date(2026, 11, 12), category="Utilities")
    book.add_bill("Mercado", 500, due=date(2026, 12, 3), paid_on=date(2026, 12, 3), category="Groceries")
    book.add_bill("USF", 227.5, due=date(2026, 12, 15), category="Education")
    book.add_bill("Enel", 90, due=date(2026, 11, 28), category="Utilities")      # overdue: this month
    book.set_limit("Groceries", 450)
    rows = {r.category: (r.month, r.last, r.limit) for r in book.category_months(TODAY)}
    assert rows == {"Groceries": (500, 400, 450), "Education": (227.5, 0, 0), "Utilities": (90, 100, 0)}
    assert [r.category for r in book.category_months(TODAY)][0] == "Groceries"
    book.set_limit("Groceries", 0)
    assert book.limits() == {}
