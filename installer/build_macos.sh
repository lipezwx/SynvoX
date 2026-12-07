#!/usr/bin/env bash
# Builds the macOS disk image for Synvox Invoice Extractor.
#
#   installer/build_macos.sh          # version read from src/synvox_invoice/__init__.py
#
# Needs: Python 3.10-3.12 (the arch of this Python is the arch of the app: arm64 on Apple silicon)
# Output: installer/Output/Synvox-Invoice-Extractor-<version>-macOS-<arch>.dmg
#
# Signing: the app is ad-hoc signed (no Apple Developer ID), so the first launch needs
# right-click > Open, or System Settings > Privacy & Security > Open Anyway. Set
# MACOS_SIGN_IDENTITY="Developer ID Application: ..." to sign with a real identity instead.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
PY=${PYTHON:-python3}
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' src/synvox_invoice/__init__.py)
ARCH=$("$PY" -c "import platform; print(platform.machine())")
APP="dist/Synvox Invoice Extractor.app"
OUT="$ROOT/installer/Output"
DMG="$OUT/Synvox-Invoice-Extractor-${VERSION}-macOS-${ARCH}.dmg"
step() { printf '\n\033[36m[%s] %s\033[0m\n' "$1" "$2"; }
echo "Synvox Invoice Extractor $VERSION (macOS $ARCH)"

step 1 "Assets"
"$PY" scripts/make_assets.py

step 2 "Bundling with PyInstaller"
rm -rf build dist
"$PY" -m PyInstaller installer/synvox.spec --noconfirm --clean --log-level WARN
[ -d "$APP" ] || { echo "PyInstaller produced no .app"; exit 1; }

step 3 "Self-test of the bundle"
BIN="$APP/Contents/MacOS/SynvoxInvoiceExtractor"
REPORT_FILE="$APP/Contents/MacOS/selftest.txt"
rm -f "$REPORT_FILE"
( "$BIN" --selftest & PID=$!; ( sleep 180; kill $PID 2>/dev/null ) & wait $PID ) || true
REPORT=$(cat "$REPORT_FILE" 2>/dev/null || echo "(no report written)")
rm -f "$REPORT_FILE"
LAST=$(printf '%s\n' "$REPORT" | tail -n 1)
case "$LAST" in OK*) echo "    $LAST" ;; *) echo "self-test failed:"; echo "$REPORT"; exit 1 ;; esac

step 4 "Signing"
IDENTITY=${MACOS_SIGN_IDENTITY:--}
codesign --force --deep --timestamp=none --sign "$IDENTITY" "$APP"
codesign --verify --deep --strict "$APP" && echo "    signed (${IDENTITY/#-/ad-hoc})"

step 5 "Disk image (.dmg)"
mkdir -p "$OUT"
STAGE=$(mktemp -d)
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
cat > "$STAGE/First launch - read me.txt" <<TXT
Synvox Invoice Extractor $VERSION

1. Drag "Synvox Invoice Extractor" onto Applications.
2. The first time, right-click the app in Applications and choose Open, then Open again.
   (Or: System Settings > Privacy & Security > "Open Anyway".)
   macOS asks once because this build is not notarized by Apple.

Your data lives in ~/Library/Application Support/Synvox/InvoiceExtractor
TXT
rm -f "$DMG"
hdiutil create -volname "Synvox Invoice Extractor" -srcfolder "$STAGE" -fs HFS+ \
        -format UDZO -imagekey zlib-level=9 -ov "$DMG" >/dev/null
echo "    $DMG"
echo -e "\n\033[32mDone.\033[0m"
