import json
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from synvox_invoice import ai_vision, daily_tip, finance

TODAY = date(2026, 12, 9)


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr(daily_tip.paths, "data_dir", lambda: str(tmp_path))
    lg = finance.Ledger(str(tmp_path / "p.db"), "personal")
    yield lg
    lg.close()


def test_local_tip_priorities(ledger):
    assert "add this month's income" in daily_tip.local_tip(ledger, TODAY)
    ledger.add_income("Salário Callebaut", 1400, received=TODAY - timedelta(days=4), recurring=True)
    ledger.add_bill("USF", 227.5, due=TODAY + timedelta(days=2), category="Education")
    assert daily_tip.local_tip(ledger, TODAY).startswith("Set aside R$ 227,50 for USF")
    ledger.add_bill("Enel", 92.3, due=TODAY - timedelta(days=2), category="Utilities")
    assert daily_tip.local_tip(ledger, TODAY).startswith("Pay Enel (R$ 92,30) today: it is 2 days late")


def test_local_tip_short_month(ledger):
    ledger.add_income("Salário", 100, received=TODAY)
    ledger.add_bill("Aluguel", 900, due=TODAY + timedelta(days=10), category="Housing")
    assert "end R$ 800,00 short" in daily_tip.local_tip(ledger, TODAY)


def test_facts_have_totals_but_no_names(ledger):
    ledger.add_income("Salário Callebaut", 1400, received=TODAY, notes="employer secret")
    ledger.add_bill("Faculdade USF", 227.5, due=TODAY + timedelta(days=3), category="Education",
                    notes="boleto 123")
    f = daily_tip.facts(ledger, TODAY)
    assert "R$ 1.400,00" in f and "Education" in f
    for private in ("Callebaut", "USF", "employer", "boleto"):
        assert private not in f


def test_cache_is_per_day_and_space(ledger):
    daily_tip.save("personal", daily_tip.Tip(TODAY.isoformat(), "Do X.", "qwen"))
    assert daily_tip.cached("personal", TODAY).text == "Do X."
    assert daily_tip.cached("company", TODAY) is None
    assert daily_tip.cached("personal", TODAY + timedelta(days=1)) is None


@pytest.mark.parametrize("raw,want", [
    ("<think>hmm</think>**Pay Enel today.** It is late.", "Pay Enel today. It is late."),
    ('"Suggestion: Move R$ 100 to savings."', "Move R$ 100 to savings."),
    ("One. Two. Three.", "One. Two."),
])
def test_clean(raw, want):
    assert daily_tip.clean(raw) == want


class _Fake(BaseHTTPRequestHandler):
    reply, status, seen = "Pay the overdue bill first.", 200, []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Fake.seen.append(body)
        self.send_response(_Fake.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": _Fake.reply}}]}).encode())

    def log_message(self, *a):
        pass


def test_ask_model_against_openai_compatible_server():
    srv = HTTPServer(("127.0.0.1", 0), _Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    st = ai_vision.AiSettings(enabled=True, provider="custom", model="m",
                              base_url=f"http://127.0.0.1:{srv.server_port}/v1")
    try:
        assert daily_tip.ask_model("Balance now: R$ 10,00.", st) == "Pay the overdue bill first."
        assert "R$ 10,00" in _Fake.seen[-1]["messages"][0]["content"]
        _Fake.status = 500
        with pytest.raises(ai_vision.AiError):
            daily_tip.ask_model("x", st)
    finally:
        _Fake.status = 200
        srv.shutdown()


def test_tip_follows_the_language(ledger, monkeypatch):
    from synvox_invoice import i18n
    ledger.add_bill("Enel", 92.3, due=TODAY - timedelta(days=2), category="Utilities")
    monkeypatch.setitem(i18n._state, "lang", "pt")
    assert daily_tip.local_tip(ledger, TODAY).startswith("Pague Enel (R$ 92,30) hoje: já são 2 dias de atraso")
    daily_tip.save("personal", daily_tip.Tip(TODAY.isoformat(), "Pague a Enel.", "m"))
    assert daily_tip.cached("personal", TODAY).text == "Pague a Enel."
    monkeypatch.setitem(i18n._state, "lang", "en")          # another language: ask again
    assert daily_tip.cached("personal", TODAY) is None
