"""Headless smoke test of the 2.0 window: welcome steps, language switch (the workspace is rebuilt
and keeps scanned rows), tabs, settings and the details sheet."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    from synvox_invoice import i18n
    from synvox_invoice.app import App
    w = App()
    yield w
    i18n.set_lang("en", persist=False)
    if w.ledger:
        w.ledger.close()
    w.deleteLater()


def test_first_run_asks_for_the_language(window):
    assert window.welcome.stage == "lang"          # no lang.txt yet
    window.welcome.language.emit("pt")
    from synvox_invoice import i18n
    assert i18n.lang() == "pt" and i18n.saved() == "pt"
    assert window.welcome.stage == "mode"
    assert window.welcome.cards["company"].title == "Finanças da empresa"


def test_language_switch_rebuilds_and_keeps_rows(window):
    from synvox_invoice import core, finance_ui as fui, i18n
    window.set_language("en")
    window.open_mode("personal")
    row = ["11/2026", "05/11/2026", "77", "10,00", "ACME", "", "20/11/2026", "x", "", "", "NF", "", ""]
    window._insert_row("/tmp/a.pdf", core.Extraction(row, [], "text"))
    assert window.tabs.buttons[fui.T_BILLS].text().startswith("Bills")
    window.set_language("pt")
    window.open_mode("personal")
    assert window.tabs.buttons[fui.T_BILLS].text().startswith("Contas")
    assert window.table.rowCount() == 1 and window.collect_rows()[0][core.NF] == "77"
    assert window.title_sw.title == "Finanças pessoais"
    i18n.set_lang("en", persist=False)


def test_details_and_settings_open(window):
    from synvox_invoice import core, docintel
    window.set_language("en")
    window.open_mode("company")
    row = ["11/2026", "05/11/2026", "77", "10,00", "ACME", "", "20/11/2026", "x", "", "", "NF", "", ""]
    x = core.Extraction(row, [], "ai", "", {core.VAL: 0.3}, [docintel.Check(True, "Invoice totals add up")],
                        {"impostos": {"cbs": 1.0, "ibs": 0.1}, "parcelas": [{"numero": "1", "valor": 10}]})
    window._extra["/tmp/b.pdf"] = x
    r = window._insert_row("/tmp/b.pdf", x)
    from synvox_invoice.app import CONF_ROLE
    assert window.table.item(r, core.VAL + 1).data(CONF_ROLE) == 0.3      # amber: unsure
    window.table.selectRow(r)
    window.show_details()
    assert not window.details.isHidden()
    window.open_settings()
    assert not window.settings_panel.isHidden()


def test_dock_and_net_balance(window):
    from datetime import date, timedelta
    from synvox_invoice import finance, finance_ui as fui, i18n, paths
    window.set_language("en")
    today = date.today()
    led = finance.Ledger.for_mode("personal", paths.data_dir())
    led.opening_balance = 100
    led.add_bill("Late", 50, due=today - timedelta(days=3), category="Groceries")
    led.add_income("Job", 900, received=today.replace(day=1) - timedelta(days=20), recurring=True)
    led.close()
    window.open_mode("personal")
    dock = window.tabs
    assert isinstance(dock, fui.Dock) and dock.index() == fui.T_OVERVIEW
    assert [dock.buttons[t].text() for t in fui.DOCK_ORDER] == ["Income", "Bills", "Net balance", "Scan"]
    assert dock.buttons[fui.T_BILLS].badge == 1                    # one overdue
    dock.set_index(fui.T_INCOME)
    assert window.tab_stack.currentWidget() is window.income_page
    dock.set_index(fui.T_OVERVIEW)

    page = window.overview_page
    tiles = page.today
    assert tiles.t_over.count == 1 and tiles.t_week.count == 0
    tiles.t_over.click()                                           # the tile opens Bills, filtered
    assert dock.index() == fui.T_BILLS
    assert fui.FILTERS[window.bills_page.filter.index()] == finance.OVERDUE
    dock.set_index(fui.T_OVERVIEW)
    rows = [page.cats.itemAt(i).widget() for i in range(page.cats.count())]
    groceries = next(r for r in rows if isinstance(r, fui.CategoryRow) and r.item.category == "Groceries")
    page._edit_limit(groceries)
    page._limit_panel.f.setText("300,00")
    page._limit_panel.save()
    assert window.ledger.limits() == {"Groceries": 300.0}
    i18n.set_lang("en", persist=False)


def test_window_maximizes_restores_and_remembers(window, qapp):
    from PySide6.QtCore import QRect
    from synvox_invoice.app import App
    window.setGeometry(QRect(30, 40, 1100, 760))
    before = window.geometry()
    window.toggle_maximize()
    area = window.screen().availableGeometry()
    assert window._maxed and window.geometry().topLeft() == area.topLeft()
    assert window.corner_radius() == 0 and not any(e.isVisible() for e in window._edges)
    assert window.btn_max.restore and window.btn_max.toolTip() == "Restore"
    window.toggle_maximize()
    assert not window._maxed and window.geometry() == before and window.btn_max.toolTip() == "Maximize"
    window.close()                                  # the size and place come back next time
    import json
    with open(window._win_file, encoding="utf-8") as f:
        saved = json.load(f)
    assert (saved["w"], saved["h"], saved["maximized"]) == (1100, 760, False)
    again = App()                                   # the test screen is small: clamped to it
    assert again.width() == min(1100, again.screen().availableGeometry().width())
    again.deleteLater()


def test_panels_open_in_the_middle_and_the_dock_is_wide(window):
    from synvox_invoice import finance_ui as fui
    window.resize(1320, 880)
    window.show()
    window.open_mode("personal")
    window.open_settings()
    sp = window.settings_panel
    sp._anim.setCurrentTime(sp._anim.duration())    # jump to the end of the entrance
    sheet = sp.sheet.geometry()
    assert abs(sheet.center().x() - sp.width() / 2) <= 2
    assert abs(sheet.center().y() - sp.height() / 2) <= 2
    assert sp._pix is None and sp.sheet.graphicsEffect() is None
    assert window.tabs.width() > window.width() * 0.8                    # spans the page
    b = window.tabs.buttons
    assert abs(b[fui.T_INCOME].width() - b[fui.T_BILLS].width()) <= 2  # places share the width


def test_window_shrinks_without_clipping(window, qapp):
    from synvox_invoice.theme import font
    qapp.setFont(font(15))                          # as the app runs (see __main__)
    window.resize(1320, 880)
    window.show()
    from PySide6.QtTest import QTest
    for stage in ("lang", "mode", "lang", "mode"):  # switching steps never grows the window
        window.welcome.show_stage(stage)
        QTest.qWait(30)
        assert window.width() == 1320
    window.open_mode("company")
    QTest.qWait(50)                                 # let the layout settle
    window.resize(10, 10)
    QTest.qWait(50)
    window.resize(10, 10)                           # again, against the settled minimum
    lay = window.layout()
    assert window.width() == window.minimumWidth() <= 960
    assert window.height() == window.minimumHeight() <= 728              # fits a 1366×768 screen
    assert window.minimumWidth() >= lay.minimumSize().width()
