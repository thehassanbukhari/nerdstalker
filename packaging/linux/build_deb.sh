#!/usr/bin/env bash
# Builds a distro independent .deb. No GTK or WebKit is bundled: the system's
# own libraries are used, so one package works on Ubuntu 22.04 and 24.04 style systems.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

VERSION="$(grep -m1 '^version' pyproject.toml | cut -d'"' -f2)"
PKG="nerdstalker_${VERSION}_all"
STAGE="build/deb/${PKG}"
LIB="${STAGE}/usr/lib/nerdstalker"

rm -rf build/deb
mkdir -p "${LIB}" "${STAGE}/DEBIAN" "${STAGE}/usr/bin" \
         "${STAGE}/usr/share/applications" "${STAGE}/usr/share/icons/hicolor/256x256/apps" \
         "${STAGE}/usr/share/doc/nerdstalker" dist

# 1. pinned third party dependencies, then the app itself, no dependency resolution
python3 -m pip install --quiet --no-deps --no-compile --target "${LIB}" \
    -r packaging/linux/vendor-requirements.txt
rm -rf "${LIB}/bin"
python3 -m pip install --quiet --no-deps --no-compile --target "${LIB}" .
rm -rf "${LIB}/bin"

# 2. guard: pure Python only, otherwise the package is tied to one Python version
if find "${LIB}" \( -name '*.so' -o -name '*.pyd' \) | grep -q .; then
    echo "ERROR: compiled extension found, package would not be portable" >&2
    exit 1
fi

# 3. launcher, desktop entry, icon, license
cat > "${STAGE}/usr/bin/nerdstalker" << 'LAUNCH'
#!/bin/sh
PYTHONPATH="/usr/lib/nerdstalker${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
exec /usr/bin/python3 -c "from nerdstalker.app import main; main()" "$@"
LAUNCH

cat > "${STAGE}/usr/share/applications/nerdstalker.desktop" << 'DESKTOP'
[Desktop Entry]
Type=Application
Name=Nerd Stalker
Comment=GitHub analytics dashboard
Exec=nerdstalker
Icon=nerdstalker
Categories=Development;
StartupWMClass=nerdstalker
Terminal=false
DESKTOP

cp src/nerdstalker/assets/icon.png "${STAGE}/usr/share/icons/hicolor/256x256/apps/nerdstalker.png"
cp LICENSE "${STAGE}/usr/share/doc/nerdstalker/copyright"

# 4. package metadata and maintainer scripts
cat > "${STAGE}/DEBIAN/control" << CONTROL
Package: nerdstalker
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.9), python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1 | gir1.2-webkit2-4.0, python3-requests
Maintainer: Syed Hassan Ali Bukhari <thehassanbukhari@gmail.com>
Homepage: https://github.com/thehassanbukhari/nerdstalker
Description: Turn a GitHub username into a personal analytics dashboard
 Nerd Stalker is a local desktop app. It fetches public GitHub data and
 renders languages, commits, repositories and stars as a dashboard.
CONTROL

cat > "${STAGE}/DEBIAN/postinst" << 'POSTINST'
#!/bin/sh
set -e
python3 -m compileall -q /usr/lib/nerdstalker >/dev/null 2>&1 || true
exit 0
POSTINST

cat > "${STAGE}/DEBIAN/postrm" << 'POSTRM'
#!/bin/sh
set -e
if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then
    find /usr/lib/nerdstalker -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
    rmdir /usr/lib/nerdstalker 2>/dev/null || true
fi
exit 0
POSTRM

# 5. permissions, then build
find "${STAGE}" -type d -exec chmod 755 {} +
find "${STAGE}" -type f -exec chmod 644 {} +
chmod 755 "${STAGE}/usr/bin/nerdstalker" "${STAGE}/DEBIAN/postinst" "${STAGE}/DEBIAN/postrm"

dpkg-deb --build --root-owner-group "${STAGE}" "dist/${PKG}.deb" > /dev/null
echo "Built dist/${PKG}.deb"
dpkg-deb --info "dist/${PKG}.deb" | grep -E "Package|Version|Depends|Installed-Size"
