"""AI reader: JSON parsing, merge rules and the full HTTP round trip against a fake local server."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from synvox_invoice import ai_vision, core  # noqa: E402
from test_core import make_key  # noqa: E402

PIL = pytest.importorskip("PIL")
from PIL import Image  # noqa: E402


def test_parse_json_reply_tolerates_chatter():
    raw = '<think>hmm {not json}</think>Sure!\n```json\n{"numero": "123", "fornecedor": "A {B}"}\n```'
    assert ai_vision.parse_json_reply(raw) == {"numero": "123", "fornecedor": "A {B}"}
    with pytest.raises(ai_vision.AiError):
        ai_vision.parse_json_reply("no json here")


def test_merge_ai_fills_and_validates():
    row = [""] * len(core.HEADERS)
    key = make_key(number="000261073", yymm="2611")
    touched = core.merge_ai(row, {
        "tipo": "NF", "numero": "999", "chave_acesso": key, "emissao": "05/11/2026",
        "vencimento": "20/11/2026", "valor_total": 1234.56, "fornecedor": "ACME TRANSPORTES LTDA",
        "pedido": "4500123456"})
    assert row[core.NF] == "261073"                    # checksummed key beats the model's number
    assert row[core.EMIS] == "05/11/2026" and row[core.COMP] == "11/2026"
    assert row[core.VENC] == "20/11/2026"
    assert row[core.VAL] == "1.234,56"
    assert row[core.FORN] == "ACME TRANSPORTES LTDA"
    assert core.VAL in touched


def test_merge_ai_rejects_bad_values():
    row = [""] * len(core.HEADERS)
    row[core.VAL] = "10,00"
    core.merge_ai(row, {"emissao": "31/02/2026", "vencimento": "01/01/2020", "valor_total": "abc",
                        "numero": "00042"})
    assert row[core.EMIS] == "" and row[core.VAL] == "10,00" and row[core.NF] == "42"


class _FakeModel(BaseHTTPRequestHandler):
    reply = {}
    verify_reply = {}
    calls = []
    reject_schema = False

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        parts = body["messages"][0]["content"]
        assert any(p["type"] == "image_url" for p in parts)
        fmt = (body.get("response_format") or {}).get("type")
        _FakeModel.calls.append(fmt)
        if fmt == "json_schema" and _FakeModel.reject_schema:
            data = b'{"error": {"message": "response_format json_schema not supported"}}'
            self.send_response(400)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        again = "Look again" in parts[0]["text"]
        out = {"choices": [{"message": {"content": json.dumps(self.verify_reply if again else self.reply)}}]}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


@pytest.fixture
def fake_server():
    srv = HTTPServer(("127.0.0.1", 0), _FakeModel)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/v1"
    srv.shutdown()


@pytest.fixture
def image_pdf(tmp_path):
    path = tmp_path / "scan.pdf"
    Image.new("RGB", (800, 1100), "white").save(str(path), "PDF", resolution=100)
    return str(path)


def test_extract_with_ai_end_to_end(fake_server, image_pdf):
    _FakeModel.reply = {"tipo": "Boleto", "numero": "7788", "emissao": "01/12/2026",
                        "vencimento": "10/12/2026", "valor_total": 89.9, "fornecedor": "ENERGIA SA"}
    st = ai_vision.AiSettings(enabled=True, provider="custom", base_url=fake_server, model="fake-vl")
    row, missing, source, note = core.extract_invoice_ex(image_pdf, "Ana", ai_settings=st)
    assert source == "ai" and not note and not missing
    assert row[core.NF] == "7788" and row[core.VAL] == "89,90" and row[core.TIPO] == "Boleto"


def test_ai_failure_falls_back(image_pdf):
    st = ai_vision.AiSettings(enabled=True, provider="custom", base_url="http://127.0.0.1:9/v1",
                              model="x", ocr_fallback=False)
    with pytest.raises(ValueError, match="AI reader unavailable"):
        core.extract_invoice_ex(image_pdf, ai_settings=st, use_ocr=False)


def test_settings_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(ai_vision.paths, "data_dir", lambda: str(tmp_path))
    st = ai_vision.AiSettings(enabled=True, provider="openrouter", model="qwen/x:free",
                              api_keys={"openrouter": "k"})
    st.save()
    back = ai_vision.AiSettings.load()
    assert back == st and back.api_key == "k" and back.ready()[0]


def test_structured_output_falls_back_when_schema_is_refused(fake_server, image_pdf):
    _FakeModel.calls, _FakeModel.reject_schema = [], True
    _FakeModel.reply = {"tipo": "NF", "numero": "55", "emissao": "01/12/2026", "vencimento": "10/12/2026",
                        "valor_total": 10.0, "fornecedor": "ACME LTDA"}
    st = ai_vision.AiSettings(enabled=True, provider="custom", base_url=fake_server, model="fake-vl", verify=False)
    x = core.extract_document(image_pdf, "Ana", ai_settings=st)
    _FakeModel.reject_schema = False
    assert x.source == "ai" and x.row[core.NF] == "55"
    assert _FakeModel.calls[:2] == ["json_schema", "json_object"]


def test_second_look_rereads_doubtful_fields(fake_server, image_pdf):
    _FakeModel.calls = []
    _FakeModel.reply = {"tipo": "Boleto", "numero": "7788", "emissao": "01/12/2026", "vencimento": "10/12/2026",
                        "valor_total": 89.0, "fornecedor": "ENERGIA SA",
                        "confianca": {"valor_total": 0.3, "numero": 0.95, "emissao": 0.9, "vencimento": 0.9,
                                      "fornecedor": 0.9},
                        "parcelas": [], "impostos": {"icms": 12.5}}
    _FakeModel.verify_reply = {"valor_total": 89.9}
    st = ai_vision.AiSettings(enabled=True, provider="custom", base_url=fake_server, model="fake-vl")
    x = core.extract_document(image_pdf, "Ana", ai_settings=st)
    assert len(_FakeModel.calls) == 2                       # one read + one focused second look
    assert x.row[core.VAL] == "89,90"
    assert x.confidence[core.VAL] < 0.6                     # the two looks disagreed: flag it amber
    assert x.details["impostos"]["icms"] == 12.5
    assert any("Second look" in c.text for c in x.checks)

