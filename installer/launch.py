"""Entry point for the frozen app (PyInstaller).

PyInstaller runs its entry script as a plain top-level script, so it can't be
synvox_invoice/__main__.py itself: that file uses package-relative imports
("from . import ..."), which fail outside a package. Before 1.6 this made every
bundled build die on start-up; the windowed bootloader then sat on its error
dialog, and the CI self-test timed out with "no report written".
"""
import sys

from synvox_invoice.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
