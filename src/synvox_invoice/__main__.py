import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import APP_NAME, ORG_NAME, __version__, paths
from .app import App
from .theme import font


def selftest():
    """`SynvoxInvoiceExtractor.exe --selftest`: import every module, build the window offscreen,
    write the result to selftest.txt next to the exe (a windowed exe has no console) and exit.
    The installer build runs this so a broken bundle never ships."""
    import os
    import traceback
    out = os.path.join(os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False)
                                                       else __file__)), "selftest.txt")
    try:
        from . import ai_vision, core, finance, ocr  # noqa: F401
        app = QApplication(sys.argv)
        App()
        engine = ocr.get_engine()
        msg = f"OK {__version__} ocr={engine.name if engine else 'none'}"
        code = 0
    except Exception:
        msg, code = "FAIL\n" + traceback.format_exc(), 1
    with open(out, "w", encoding="utf-8") as f:
        f.write(msg)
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
