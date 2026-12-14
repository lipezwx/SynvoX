"""Every string the UI asks to translate has a Brazilian Portuguese version, and formatting works."""
import ast
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from synvox_invoice import i18n  # noqa: E402
from synvox_invoice.i18n_pt import PT  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "src", "synvox_invoice")


def literal_keys():
    keys = set()
    for f in glob.glob(os.path.join(SRC, "*.py")):
        for n in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
            if isinstance(n, ast.Call) and getattr(n.func, "id", None) in ("tr", "trn", "trc"):
                args = n.args[1:2] if n.func.id == "trc" else n.args[:2 if n.func.id == "trn" else 1]
                for a in args:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        keys.add(a.value)
    return keys


def test_every_ui_string_has_portuguese():
    missing = sorted(k for k in literal_keys() if k not in PT)
    assert not missing, missing


def test_placeholders_match():
    for en, pt in PT.items():
        assert set(re.findall(r"{(\w+)}", en.split("|")[-1])) == set(re.findall(r"{(\w+)}", pt)), en


def test_tr_switches_language():
    try:
        i18n.set_lang("pt", persist=False)
        assert i18n.tr("Bills") == "Contas"
        assert i18n.trn("{n} bill", "{n} bills", 3) == "3 contas"
        assert i18n.trc("filter", "Paid") == "Pagas" and i18n.tr("Paid") == "Paga"
        assert i18n.tr("never translated") == "never translated"
    finally:
        i18n.set_lang("en", persist=False)
    assert i18n.tr("Bills") == "Bills"
