"""Entry point. Runs three ways:
    python -m synvox_invoice          (from an install, or with src/ on the path)
    python src/synvox_invoice/__main__.py
    SynvoxInvoiceExtractor.exe        (PyInstaller runs this file as a plain script)
The last two have no parent package, so this file must only use absolute imports."""
import os
import sys

if not __package__:                      # run as a script: make the package importable
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from synvox_invoice import APP_NAME, ORG_NAME, __version__, paths  # noqa: E402
from synvox_invoice.app import App  # noqa: E402
from synvox_invoice.theme import font  # noqa: E402


def selftest():
    """`SynvoxInvoiceExtractor.exe --selftest`: import every module, build the window offscreen,
    write the result to selftest.txt next to the exe (a windowed exe has no console) and exit.
    The installer build runs this so a broken bundle never ships. Each stage is written as it
    starts, so a hang shows where it stopped."""
    import traceback
    frozen = getattr(sys, "frozen", False)
    out = os.path.join(os.path.dirname(os.path.abspath(sys.executable if frozen else __file__)), "selftest.txt")

    def log(line):
        with open(out, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    open(out, "w").close()
    code = 1
    try:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"      # no real window: works on headless CI
        log("stage imports")
        from synvox_invoice import ai_vision, core, finance, finance_ui, ocr  # noqa: F401
        log("stage qapp")
        app = QApplication(sys.argv)
        log("stage window")
        App()
        log("stage ocr")
        os.environ.setdefault("SYNVOX_OCR_ENGINE", "builtin")    # bundled engines only, no Tesseract
        engine = ocr.get_engine()
        log(f"OK {__version__} ocr={engine.name if engine else 'none'}")
        code = 0
        del app
    except Exception:
        log("FAIL\n" + traceback.format_exc())
    return code


def main():
    if "--selftest" in sys.argv:
        return selftest()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationVersion(__version__)
    app.setFont(font(15))
    app.setWindowIcon(QIcon(paths.asset("synvox_icon.png")))
    window = App()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
