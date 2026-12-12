"""Deterministic anchors: access keys, boletos (incl. the 2025 due-date factor reset), PIX, CNPJ,
barcodes on rendered pages, and the reconcile step that lays them over a reading."""
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from synvox_invoice import docintel as di  # noqa: E402
from test_core import make_key  # noqa: E402

REF = date(2026, 12, 11)


def make_barcode(bank="341", amount_cents=12345, due=date(2026, 12, 20), free="1" * 25):
    factor = (due - date(2025, 2, 22)).days + 1000
    body = f"{bank}9{factor:04d}{amount_cents:010d}{free}"
    dv = di._mod11_boleto(body)
    return body[:4] + str(dv) + body[4:]


def test_key_parse_and_check():
    k = make_key(number="000261073", yymm="2611")
    p = di.parse_key(k)
    assert p["number"] == "261073" and p["kind"] == "NF-e" and (p["year"], p["month"]) == (2026, 11)
    bad = k[:-1] + str((int(k[-1]) + 1) % 10)
    assert di.parse_key(bad) is None


def test_cnpj_cpf():
    assert di.cnpj_ok("11.222.333/0001-81")
    assert not di.cnpj_ok("11.222.333/0001-82")
    assert di.cpf_ok("529.982.247-25") and not di.cpf_ok("529.982.247-24")


def test_boleto_roundtrip_and_factor_reset():
    code = make_barcode(amount_cents=92300, due=date(2026, 12, 20))
    b = di.boleto_from_barcode(code, REF)
    assert b and b.amount == 923.0 and b.due == date(2026, 12, 20) and b.bank == "Itaú"
    # the typed line carries the same data, with its own block check digits
    line = b.line
    b2 = di.boleto_from_line(line, REF)
    assert b2.barcode == code
    # a single wrong digit in the line is caught
    d = di.digits(line)
    broken = d[:15] + str((int(d[15]) + 1) % 10) + d[16:]
    assert di.boleto_from_line(broken, REF) is None
    # factor 1000 is 22/02/2025 now, not 03/07/2000
    assert di.factor_to_date(1000, REF) == date(2025, 2, 22)
    assert di.factor_to_date(9999, date(2025, 1, 1)) == date(2025, 2, 21)


def test_find_boletos_in_text():
    code = make_barcode(amount_cents=15075, due=date(2027, 1, 5))
    line = di.boleto_from_barcode(code, REF).line
    text = f"Recibo do pagador\nLinha digitável: {line}\nVencimento 05/01/2027"
    found = di.find_boletos(text, REF)
    assert len(found) == 1 and found[0].amount == 150.75


def _pix(amount="150.00", name="ENEL CE"):
    def f(tag, val):
        return f"{tag}{len(val):02d}{val}"
    body = (f("00", "01") + f("26", f("00", "br.gov.bcb.pix") + f("01", "chave@exemplo.com"))
            + f("52", "0000") + f("53", "986") + f("54", amount) + f("58", "BR") + f("59", name)
            + f("60", "FORTALEZA") + f("62", f("05", "***")) + "6304")
    return body + di._crc16(body)


def test_pix_payload():
    p = di.parse_pix(_pix())
    assert p["valid"] and p["amount"] == 150.0 and p["name"] == "ENEL CE" and p["key"] == "chave@exemplo.com"
    assert not di.parse_pix(_pix()[:-1] + "0")["valid"]


def test_reconcile_fixes_misreads_with_anchors():
    k = make_key(number="000261073", yymm="2611")
    code = make_barcode(amount_cents=123456, due=date(2026, 12, 20))
    anc = di.anchors(text=f"CHAVE {k}\n{di.boleto_from_barcode(code, REF).line}", ref=REF)
    r = di.reconcile({"number": "261078", "issue": date(2026, 11, 5), "due": date(2026, 12, 2),
                      "amount": 1234.50, "supplier": "ACME"}, {"amount": 0.9}, anc, today=REF)
    assert r.fields["number"] == "261073" and r.fields["amount"] == 1234.56
    assert r.fields["due"] == date(2026, 12, 20)
    assert r.confidence["amount"] == 1.0 and r.confidence["number"] == 1.0
    assert sum(not c.ok for c in r.checks) == 3            # number, amount and due were corrected


def test_reconcile_arithmetic_flags():
    anc = di.Anchors()
    r = di.reconcile({"number": "1", "issue": date(2026, 11, 1), "due": date(2026, 10, 1),
                      "amount": 300.0, "supplier": "X", "cnpj": "11222333000182"}, {}, anc,
                     {"parcelas": [{"valor": 100}, {"valor": 100}]}, today=REF)
    texts = [c.text for c in r.checks if not c.ok]
    assert any("Installments" in t for t in texts)
    assert any("before the issue" in t for t in texts)
    assert any("CNPJ" in t for t in texts)
    assert r.confidence["amount"] <= 0.5 and r.confidence["cnpj"] < 0.5


def test_barcodes_on_rendered_page():
    zx = pytest.importorskip("zxingcpp")
    from PIL import Image
    code = make_barcode(amount_cents=9990, due=date(2027, 1, 10))
    k = make_key(number="000000777", yymm="2612")
    page = Image.new("L", (2000, 900), 255)
    for i, (fmt, val) in enumerate(((zx.BarcodeFormat.ITF, code), (zx.BarcodeFormat.Code128, k))):
        try:
            if hasattr(zx, "create_barcode"):
                import numpy as np
                img = Image.fromarray(np.array(zx.write_barcode_to_image(zx.create_barcode(val, fmt), scale=3)))
            else:
                img = zx.write_barcode(fmt, val, width=1100, height=160, quiet_zone=20)
            img = img if isinstance(img, Image.Image) else Image.fromarray(img)
        except Exception:
            pytest.skip("this zxing-cpp build can't write barcodes")
        page.paste(img.convert("L"), (100, 100 + i * 400))
    anc = di.anchors(images=[page], ref=REF)
    assert anc.best_boleto() and anc.best_boleto().amount == 99.9
    assert anc.best_key() and anc.best_key()["number"] == "777"
    assert anc.sources["boleto"] == "barcode" and anc.sources["key"] == "barcode"
