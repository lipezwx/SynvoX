from datetime import date, timedelta

import pytest

from synvox_invoice import categorize, finance

BILL, INCOME = categorize.BILL, categorize.INCOME


@pytest.mark.parametrize("name,kind,mode,want", [
    ("ENEL Distribuição SP", BILL, "personal", "Utilities"),
    ("Fatura Vivo Fibra", BILL, "personal", "Utilities"),        # a phone bill, not a card
    ("Nubank - fatura", BILL, "personal", "Credit card"),
    ("Mensalidade USF", BILL, "personal", "Education"),
    ("iFood", BILL, "personal", "Dining"),
    ("Pão de Açúcar", BILL, "personal", "Groceries"),
    ("Plano de saúde Unimed", BILL, "personal", "Health"),
    ("Netflix", BILL, "personal", "Subscriptions"),
    ("Aluguel", BILL, "personal", "Housing"),
    ("Salário Callebaut", INCOME, "personal", "Salary"),
    ("Rendimento CDB", INCOME, "personal", "Investments"),
    ("Jadlog Logística Ltda", BILL, "company", "Freight"),
    ("DARF IRPJ", BILL, "company", "Taxes"),
    ("Random Name", BILL, "personal", None),
    ("Dia de festa", BILL, "personal", None),                    # no loose single words
    ("Esclarecimento", BILL, "personal", None),                  # "claro" only as a whole word
])
def test_rules(name, kind, mode, want):
    assert categorize.rule_category(name, kind, mode) == want


def test_extra_is_a_weaker_hint():
    assert categorize.rule_category("Fulano", BILL, "company", "CT-e 123") == "Freight"
    assert categorize.rule_category("Enel", BILL, "company", "frete") == "Utilities"


def test_learned_beats_rules(tmp_path):
    lg = finance.Ledger(str(tmp_path / "p.db"), "personal")
    assert lg.suggest_category("Vivo", BILL) == ("Utilities", "rule")
    lg.add_bill("VIVO", 100, category="Subscriptions")
    assert lg.suggest_category("vivo", BILL) == ("Subscriptions", "learned")
    assert lg.suggest_category("Somebody", BILL) == (None, None)


def test_tidy_sorts_other(tmp_path):
    lg = finance.Ledger(str(tmp_path / "p.db"), "personal")
    a = lg.add_bill("Sabesp", 80, category="Other")
    lg.add_bill("Somebody", 10, category="Other")
    lg.add_income("Salário", 1400, category="Other")
    assert len(lg.tidy_suggestions()) == 2
    assert lg.apply_tidy() == 2
    assert {b.id: b.category for b in lg.bills()}[a] == "Utilities"
    assert lg.incomes()[0].category == "Salary"
    assert lg.tidy_suggestions() == []


def test_spending_and_brief(tmp_path):
    today = date(2026, 12, 7)
    lg = finance.Ledger(str(tmp_path / "p.db"), "personal")
    lg.opening_balance = 500
    lg.add_income("Salário", 1400, received=date(2026, 12, 5), category="Salary", recurring=True)
    lg.add_bill("USF", 227.5, due=date(2026, 12, 10), category="Education")
    lg.add_bill("TV", 105.5, due=date(2026, 12, 3), category="Subscriptions",
                paid_on=date(2026, 12, 3))
    lg.add_bill("Old", 50, due=date(2026, 11, 20), category="Other")           # overdue
    lg.add_bill("Next month", 99, due=date(2027, 1, 10), category="Housing")   # not this month
    spend = dict(lg.spending_by_category(today))
    assert spend == {"Education": 227.5, "Subscriptions": 105.5, "Other": 50}

    b = lg.daily_brief(today)
    assert b.date_label == "Monday, 7 December"
    assert b.mood == "bad" and "overdue" in b.headline
    assert b.days_left == 25
    s = lg.summary(today)
    assert b.safe_per_day == pytest.approx(s.projected / 25)
    assert "This month: R$ 1.400,00 in, R$ 383,00 in bills" in [t for t, _ in b.lines]


def test_brief_empty_and_calm(tmp_path):
    today = date(2026, 12, 7)
    lg = finance.Ledger(str(tmp_path / "p.db"), "personal")
    assert lg.daily_brief(today).headline == "A clean slate."
    lg.add_income("Salário", 1400, received=today - timedelta(days=1))
    b = lg.daily_brief(today)
    assert b.mood == "good" and b.safe_per_day > 0
