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
    a.close()
    b.close()
    with pytest.raises(ValueError):
        finance.Ledger.for_mode("nope", str(tmp_path))


def test_reads_are_cached_until_the_next_write(book):
    book.add_bill("A", 10, due=TODAY)
    first = book.summary(TODAY)
    assert book.summary(TODAY) is first                     # no new query
    assert book.bills() is not book.bills()                 # callers get their own list
    book.add_bill("B", 5, due=TODAY)                        # any write invalidates
    assert book.summary(TODAY).open_total == 15
    book.opening_balance = 100
    assert book.summary(TODAY).balance == 100


def test_ledger_is_a_context_manager(tmp_path):
    with finance.Ledger.for_mode("personal", str(tmp_path)) as led:
        led.add_income("X", 1, received=TODAY)
    with pytest.raises(Exception):
        led.incomes()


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
