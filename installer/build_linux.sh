#!/usr/bin/env bash
# Builds the Linux packages for Synvox Invoice Extractor.
#
#   installer/build_linux.sh              # version read from src/synvox_invoice/__init__.py
#   SKIP_APPIMAGE=1 installer/build_linux.sh
#
# Needs: Python 3.10-3.12, and for the AppImage: appimagetool on PATH (or APPIMAGETOOL=/path)
# Output: installer/Output/Synvox-Invoice-Extractor-<version>-x86_64.AppImage
#         installer/Output/synvox-invoice-extractor_<version>_amd64.deb
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
PY=${PYTHON:-python3}
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' src/synvox_invoice/__init__.py)
ARCH=$(uname -m)
DEBARCH=$([ "$ARCH" = "aarch64" ] && echo arm64 || echo amd64)
OUT="$ROOT/installer/Output"
step() { printf '\n\033[36m[%s] %s\033[0m\n' "$1" "$2"; }
echo "Synvox Invoice Extractor $VERSION ($ARCH)"

step 1 "Assets"
"$PY" scripts/make_assets.py

step 2 "Bundling with PyInstaller"
rm -rf build dist
"$PY" -m PyInstaller installer/synvox.spec --noconfirm --clean --log-level WARN
APPDIR_SRC="dist/SynvoxInvoiceExtractor"
[ -x "$APPDIR_SRC/SynvoxInvoiceExtractor" ] || { echo "PyInstaller produced nothing"; exit 1; }

step 3 "Self-test of the bundle"
rm -f "$APPDIR_SRC/selftest.txt"
timeout 180 "$APPDIR_SRC/SynvoxInvoiceExtractor" --selftest || true
REPORT=$(cat "$APPDIR_SRC/selftest.txt" 2>/dev/null || echo "(no report written)")
rm -f "$APPDIR_SRC/selftest.txt"
LAST=$(printf '%s\n' "$REPORT" | tail -n 1)
case "$LAST" in OK*) echo "    $LAST" ;; *) echo "self-test failed:"; echo "$REPORT"; exit 1 ;; esac

mkdir -p "$OUT"
ICON=src/synvox_invoice/assets/synvox_icon.png

step 4 "Debian package (.deb)"
PKG=$(mktemp -d)/synvox-invoice-extractor_${VERSION}_${DEBARCH}
mkdir -p "$PKG/DEBIAN" "$PKG/opt/synvox-invoice-extractor" "$PKG/usr/bin" \
         "$PKG/usr/share/applications" "$PKG/usr/share/icons/hicolor/512x512/apps"
cp -a "$APPDIR_SRC/." "$PKG/opt/synvox-invoice-extractor/"
ln -s /opt/synvox-invoice-extractor/SynvoxInvoiceExtractor "$PKG/usr/bin/synvox-invoice-extractor"
cp installer/linux/synvox.desktop "$PKG/usr/share/applications/synvox-invoice-extractor.desktop"
cp "$ICON" "$PKG/usr/share/icons/hicolor/512x512/apps/synvox-invoice-extractor.png"
SIZE=$(du -sk "$PKG/opt" | cut -f1)
cat > "$PKG/DEBIAN/control" <<CTL
Package: synvox-invoice-extractor
Version: $VERSION
Section: office
Priority: optional
Architecture: $DEBARCH
Installed-Size: $SIZE
Depends: libxcb-cursor0, libxkbcommon-x11-0, libegl1, libgl1, libfontconfig1, libdbus-1-3
Maintainer: Synvox <noreply@github.com>
Homepage: https://github.com/lipezwx/SynvoX
Description: Synvox Invoice Extractor
 Reads invoice PDFs (NF-e, NFS-e, CT-e, boletos) with AI, barcodes and OCR,
 keeps your bills, income and balance, with a daily summary and smart categories.
CTL
cat > "$PKG/DEBIAN/postinst" <<'POST'
#!/bin/sh
command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q /usr/share/icons/hicolor || true
exit 0
POST
chmod 755 "$PKG/DEBIAN/postinst"
dpkg-deb --root-owner-group --build "$PKG" "$OUT/synvox-invoice-extractor_${VERSION}_${DEBARCH}.deb" >/dev/null
echo "    $OUT/synvox-invoice-extractor_${VERSION}_${DEBARCH}.deb"

if [ -z "${SKIP_APPIMAGE:-}" ]; then
  step 5 "AppImage"
  TOOL=${APPIMAGETOOL:-appimagetool}
  APPDIR=$(mktemp -d)/Synvox.AppDir
  mkdir -p "$APPDIR/usr/lib/synvox"
  cp -a "$APPDIR_SRC/." "$APPDIR/usr/lib/synvox/"
  sed 's/^Exec=.*/Exec=SynvoxInvoiceExtractor %F/' installer/linux/synvox.desktop > "$APPDIR/synvox-invoice-extractor.desktop"
  cp "$ICON" "$APPDIR/synvox-invoice-extractor.png"
  cp "$ICON" "$APPDIR/.DirIcon"
  cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/synvox/SynvoxInvoiceExtractor" "$@"
RUN
  chmod 755 "$APPDIR/AppRun"
  ARCH=$ARCH "$TOOL" --no-appstream "$APPDIR" "$OUT/Synvox-Invoice-Extractor-${VERSION}-${ARCH}.AppImage"
  echo "    $OUT/Synvox-Invoice-Extractor-${VERSION}-${ARCH}.AppImage"
fi
echo -e "\n\033[32mDone.\033[0m"
