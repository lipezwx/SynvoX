"""Renders the README screenshots offscreen, with demo data in a throwaway data folder.

    QT_QPA_PLATFORM=offscreen python scripts/screenshots.py [pt|en] [outdir]
"""
import os
import sys
import tempfile
from datetime import date, timedelta

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
tmp = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tmp
os.environ["LOCALAPPDATA"] = tmp

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from synvox_invoice import core, docintel, i18n  # noqa: E402
from synvox_invoice.theme import font  # noqa: E402

LANG = sys.argv[1] if len(sys.argv) > 1 else "pt"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "docs")
os.makedirs(OUT, exist_ok=True)


def shot(w, name, wait=0):
    if wait:
        QTest.qWait(wait)
    QApplication.processEvents()
    w.grab().save(os.path.join(OUT, name + ".png"))
    print("saved", name)


def demo_ledger(led, today):
    led.opening_balance = 700
    last = today.replace(day=1) - timedelta(days=1)          # a month back, to compare with
    for name, value, day, cat in (("Pão de Açúcar", 640.00, 9, "Groceries"), ("Fatura Nubank", 1890.00, 10, "Credit card"),
                                  ("Faculdade USF", 227.50, 12, "Education"), ("Enel", 104.70, 14, "Utilities"),
                                  ("Uber", 48.20, 20, "Transport"), ("Spotify", 21.90, 6, "Subscriptions"),
                                  ("Aluguel", 1450.00, 20, "Housing")):
        b = led.add_bill(name, value, due=last.replace(day=day), category=cat)
        led.set_paid(b, last.replace(day=day))
    led.add_income("Salário", 3200, received=last.replace(day=5), category="Salary", recurring=True)
    led.add_income("Freela design", 850, received=last.replace(day=22), category="Freelance", recurring=True)
    led.add_income("Salário", 3200, received=today.replace(day=5), category="Salary", recurring=True)
    led.add_income("Rendimento CDB", 212.40, received=today.replace(day=1), category="Investments")
    led.add_bill("Enel", 92.30, due=today - timedelta(days=2), category="Utilities")
    led.add_bill("Faculdade USF", 227.50, due=today + timedelta(days=3), category="Education")
    led.add_bill("Fatura Nubank", 1780.00, due=today + timedelta(days=8), category="Credit card")
    led.add_bill("Aluguel", 1450.00, due=today + timedelta(days=6), category="Housing")
    b = led.add_bill("Atacadão", 168.90, due=today - timedelta(days=1), category="Groceries")
    led.set_paid(b, today - timedelta(days=1))
    led.set_limit("Groceries", 400)
    b = led.add_bill("Pão de Açúcar", 212.40, due=today - timedelta(days=4), category="Groceries")
    led.set_paid(b, today - timedelta(days=4))
    b = led.add_bill("Spotify", 21.90, due=today - timedelta(days=6), category="Subscriptions")
    led.set_paid(b, today - timedelta(days=6))
    b = led.add_bill("Uber", 83.60, due=today - timedelta(days=3), category="Transport")
    led.set_paid(b, today - timedelta(days=3))


def demo_scan(app):
    today = date.today()
    key = "35261112345678000195550010002610731123456785"
    rows = [
        ("danfe_261073.pdf", "ai", ["11/2026", "05/11/2026", "261073", "1.234,56", "ACME TRANSPORTES LTDA",
                                    core.fmt_date(today), "20/12/2026", "Financeiro", "4500123456", "", "NF", "", ""],
         {core.VAL: 1.0, core.NF: 1.0, core.VENC: 0.95}, True),
        ("boleto_enel.pdf", "ai", ["12/2026", "01/12/2026", "88213", "92,30", "ENEL DISTRIBUIÇÃO CEARÁ",
                                   core.fmt_date(today), "15/12/2026", "Financeiro", "", "", "Boleto", "", ""],
         {core.VAL: 1.0, core.VENC: 1.0}, True),
        ("scan_servico.pdf", "ocr", ["11/2026", "14/11/2026", "5521", "3.300,00", "SERVIÇOS TÉCNICOS LTDA",
                                     core.fmt_date(today), "", "Financeiro", "", "", "Serviço", "", ""],
         {core.VAL: 0.45, core.NF: 0.6}, False),
    ]
    for name, src, row, conf, ver in rows:
        checks = [docintel.Check(True, "Access key verified ({kind} {number}, {uf})",
                                 {"kind": "NF-e", "number": "261073", "uf": "SP"}),
                  docintel.Check(True, "Read from the barcode on the page"),
                  docintel.Check(True, "{n} installments add up to the total", {"n": 2})] if ver else \
            [docintel.Check(False, "The reader wasn't sure of the amount", {})]
        details = {"cnpj_fornecedor": "12345678000195", "destinatario": {"nome": "BARRY CALLEBAUT BRASIL",
                                                                         "cnpj_cpf": "33014556000196"},
                   "natureza_operacao": "Prestação de serviço de transporte",
                   "totais": {"produtos": 1180.0, "frete": 54.56, "total_nota": 1234.56},
                   "impostos": {"icms": 141.6, "pis": 7.67, "cofins": 35.4, "ibs": 1.23, "cbs": 11.11,
                                "tributos_aproximados": 204.3},
                   "parcelas": [{"numero": "001", "vencimento": "20/12/2026", "valor": 617.28},
                                {"numero": "002", "vencimento": "20/01/2027", "valor": 617.28}],
                   "pagamento": {"forma": "boleto", "banco": "Itaú",
                                 "linha_digitavel": "34191.79001 01043.510047 91020.150008 1 13040000123456"},
                   "chave_acesso": key,
                   "itens": [{"descricao": "Frete rodoviário SP → MG", "quantidade": 1, "valor_total": 1180.0}]}
        x = core.Extraction(row, [], src, "", conf, checks, details, None, ver)
        path = os.path.join(tmp, name)
        app._extra[path] = x
        app._paths.add(path)
        app._insert_row(path, x, flash=False)
    app.refresh_summary()


def main():
    qapp = QApplication(sys.argv)
    qapp.setFont(font(15))
    from synvox_invoice import finance
    from synvox_invoice.app import App
    from synvox_invoice import finance_ui as fui

    i18n.set_lang(LANG, persist=False)
    if LANG != "first":
        i18n.set_lang(LANG)
    w = App()
    w.resize(1320, 880)
    w.show()
    w.welcome.show_stage("lang")
    shot(w, "welcome-language", 3200)
    w.welcome.show_stage("mode")
    shot(w, "welcome", 3400)

    led = finance.Ledger.for_mode("personal", i18n.paths.data_dir())
    demo_ledger(led, date.today())
    led.close()
    w.open_mode("personal")
    shot(w, "overview", 1800)
    w.tabs.set_index(fui.T_BILLS)
    shot(w, "bills", 900)
    w.bills_page.table.selectRow(0)
    w.bills_page.set_paid(True)
    shot(w, "paid-stamp", 380)
    QTest.qWait(1400)
    w.tabs.set_index(fui.T_SCAN)
    demo_scan(w)
    shot(w, "scan", 900)
    w.table.selectRow(0)
    w.show_details()
    shot(w, "details", 900)
    w.details.close_panel()
    QTest.qWait(400)
    w.tabs.set_index(fui.T_OVERVIEW)
    w.new_entry(fui.BILL)
    w.entry.f_amount.setText("120,00")
    w.entry.f_name.setText("Enel")
    shot(w, "new-entry", 900)
    w.entry.close_panel()
    QTest.qWait(400)
    w.open_settings()
    shot(w, "settings", 900)


if __name__ == "__main__":
    main()
