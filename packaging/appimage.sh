#!/usr/bin/env bash
# Wrap the PyInstaller output (dist/SolarTroubleshooter/) into a single portable AppImage.
# Usage: python packaging/build.py && bash packaging/appimage.sh
set -euo pipefail
cd "$(dirname "$0")/.."
APPDIR=build/AppDir
rm -rf "$APPDIR" && mkdir -p "$APPDIR/usr/bin"
cp -r dist/SolarTroubleshooter/. "$APPDIR/usr/bin/"
cp packaging/icon.png "$APPDIR/solartroubleshooter.png"
cat > "$APPDIR/solartroubleshooter.desktop" <<'DESK'
[Desktop Entry]
Type=Application
Name=Solar Install Troubleshooter
Comment=Answer solar installer questions from the manuals, with page citations
Exec=SolarTroubleshooter
Icon=solartroubleshooter
Categories=Development;
Terminal=false
DESK
cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/SolarTroubleshooter" "$@"
RUN
chmod +x "$APPDIR/AppRun"
TOOL=build/appimagetool
if [ ! -x "$TOOL" ]; then
  curl -fsSL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi
ARCH=x86_64 "$TOOL" --appimage-extract-and-run "$APPDIR" dist/SolarTroubleshooter-x86_64.AppImage
echo "Built dist/SolarTroubleshooter-x86_64.AppImage"
