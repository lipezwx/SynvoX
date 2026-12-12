import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import APP_NAME, ORG_NAME, __version__, paths
from .app import App
from .theme import font


def selftest():
    """`SynvoxInvoiceExtractor.exe --selftest`: import every module, build the window offscreen,
    write the result to selftest.txt next to the exe (a windowed exe has no console) and exit.
    The installer build runs this so a broken bundle never ships. Each stage is written as it
    starts, so a hang shows where it stopped."""
    import os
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
        from . import ai_vision, core, docintel, finance, i18n, ocr  # noqa: F401
        log("stage qapp")
        app = QApplication(sys.argv)
        log("stage window")
        App()
        log("stage ocr")
        os.environ.setdefault("SYNVOX_OCR_ENGINE", "rapidocr")   # don't probe external binaries
        engine = ocr.get_engine()
        try:
            import zxingcpp  # noqa: F401
            codes = "yes"
        except ImportError:
            codes = "no"
        log(f"OK {__version__} ocr={engine.name if engine else 'none'} barcodes={codes}")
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
