# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec: one-folder, windowed build of Scontrino, for Windows, macOS and Linux.
#   pyinstaller installer/scontrino.spec --noconfirm
# Windows: dist/Scontrino/Scontrino.exe   (packaged by scontrino.iss)
# macOS:   dist/Scontrino.app                       (packaged by build_macos.sh)
# Linux:   dist/Scontrino/Scontrino       (packaged by build_linux.sh)
import os
import re
import sys

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(SRC, "scontrino", "assets")
with open(os.path.join(SRC, "scontrino", "__init__.py"), encoding="utf-8") as f:
    VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', f.read()).group(1)

MAC, WIN = sys.platform == "darwin", sys.platform == "win32"

# OCR: RapidOCR ships its ONNX models and config as data files; ONNX Runtime and pdfium ship native libs
ocr_datas, ocr_bins, ocr_hidden = [], [], []
for pkg in ("rapidocr_onnxruntime", "onnxruntime", "pypdfium2", "pypdfium2_raw", "zxingcpp"):
    try:
        d, b, h = collect_all(pkg)
        ocr_datas += d
        ocr_bins += b
        ocr_hidden += h
    except Exception:
        pass
# onnxruntime's training / quantization tools are not used, and pull in onnx, torch, etc.
DROP = ("onnxruntime.quantization", "onnxruntime.transformers", "onnxruntime.tools", "onnxruntime.training")
ocr_hidden = [m for m in ocr_hidden if not m.startswith(DROP)]

a = Analysis(
    [os.path.join(SPECPATH, "launch.py")],       # not __main__.py: see launch.py
    pathex=[SRC],
    binaries=ocr_bins,
    datas=[(ASSETS, os.path.join("scontrino", "assets"))] + ocr_datas,
    hiddenimports=["scontrino", "scontrino.__main__", "pypdf", "openpyxl", "PIL"] + ocr_hidden,
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
              "PySide6.Qt3DCore", "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtMultimedia",
              *DROP],
    noarchive=False,
)
pyz = PYZ(a.pure)

if WIN:
    icon = os.path.join(ASSETS, "scontrino_icon.ico")
elif MAC:
    icon = os.path.join(ASSETS, "scontrino_icon.icns")
else:
    icon = None

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Scontrino",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=icon,
    argv_emulation=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Scontrino",
)

if MAC:
    app = BUNDLE(
        coll,
        name="Scontrino.app",
        icon=icon,
        bundle_identifier="com.scontrino.app",
        version=VERSION,
        info_plist={
            "CFBundleName": "Scontrino",
            "CFBundleDisplayName": "Scontrino",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "12.0",
            "NSHumanReadableCopyright": "Scontrino",
            "LSApplicationCategoryType": "public.app-category.finance",
        },
    )
