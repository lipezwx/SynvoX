"""Scontrino 2.0 takes over a Synvox 1.x data folder once, without touching the original."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from scontrino import paths  # noqa: E402


def test_synvox_data_is_copied_once(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    old = tmp_path / "Synvox" / "InvoiceExtractor"
    (old / "logs").mkdir(parents=True)
    (old / "ledger_personal.db").write_bytes(b"db")
    (old / "ai_settings.json").write_text("{}")
    new = paths.data_dir()
    assert new.endswith("Scontrino")
    assert open(os.path.join(new, "ledger_personal.db"), "rb").read() == b"db"
    assert os.path.isdir(os.path.join(new, "logs"))
    assert (old / "ledger_personal.db").exists()           # the original stays
    (old / "late.txt").write_text("x")
    paths.data_dir()
    assert not os.path.exists(os.path.join(new, "late.txt"))   # only on the first run
