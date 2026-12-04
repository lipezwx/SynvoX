"""The installer runs synvox_invoice/__main__.py as a plain script (PyInstaller does that), where
relative imports fail with "attempted relative import with no known parent package". Run it that
way, and as a module, and check the self-test reaches OK."""
import os
import subprocess
import sys

import pytest

pytest.importorskip("PySide6")

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
MAIN = os.path.join(SRC, "synvox_invoice", "__main__.py")
REPORT = os.path.join(SRC, "synvox_invoice", "selftest.txt")


@pytest.mark.parametrize("how", ["script", "module"])
def test_entry_point_starts(how, tmp_path):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_DATA_HOME=str(tmp_path),
               LOCALAPPDATA=str(tmp_path), PYTHONPATH="")
    if os.path.exists(REPORT):
        os.remove(REPORT)
    cmd = [sys.executable, MAIN, "--selftest"] if how == "script" else \
          [sys.executable, "-m", "synvox_invoice", "--selftest"]
    res = subprocess.run(cmd, cwd=SRC if how == "module" else tmp_path, env=env,
                         capture_output=True, text=True, timeout=120)
    assert "relative import" not in res.stderr, res.stderr
    with open(REPORT, encoding="utf-8") as f:
        last = f.read().strip().splitlines()[-1]
    os.remove(REPORT)
    assert last.startswith("OK"), last
