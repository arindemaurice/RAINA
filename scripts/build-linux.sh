#!/usr/bin/env bash
# RAINA Linux Standalone Desktop Application Builder (`scripts/build-linux.sh`)
# Author: Arinde Maurice
# Compiles native Rust binaries + standalone Linux packages for ALL major distributions:
#   - Debian / Ubuntu / Mint / Pop!_OS / Kali : RAINA_1.1.0_amd64.deb
#   - Fedora / RHEL / CentOS / Rocky / openSUSE: RAINA-1.1.0-1.x86_64.rpm
#   - Arch / Manjaro / EndeavourOS / SteamOS   : RAINA-1.1.0-1-x86_64.pkg.tar.zst
#   - Universal Linux (any distro)             : RAINA-1.1.0-Linux-x86_64.AppImage (with AppStream metainfo)
#   - Portable Archive                         : RAINA-1.1.0-Linux-x86_64.tar.gz
set -euo pipefail

VERSION="1.1.0"
RELEASE="1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_ROOT}"

echo "=================================================================="
echo " RAINA v${VERSION} — All-Distribution Linux Build"
echo " (.deb / .rpm / Arch .pkg.tar.zst / .AppImage / .tar.gz)"
echo " Author: Arinde Maurice · Pure Standalone · Zero Cloud APIs"
echo "=================================================================="

cargo build --workspace --release

PY_BIN="${PYTHON_BIN:-python3}"
"${PY_BIN}" -m pip install --upgrade pip pyinstaller Pillow sounddevice numpy mss pystray faster-whisper
"${PY_BIN}" -m PyInstaller --noconfirm --clean RAINA.spec

mkdir -p dist/RAINA/bin dist/linux
for rbin in raina-agent raina-ai raina-hardware; do
    if [ -f "target/release/${rbin}" ]; then
        cp "target/release/${rbin}" "dist/RAINA/bin/"
        chmod +x "dist/RAINA/bin/${rbin}"
    fi
done

APPDATA_XML="$(cat <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<component type="desktop-application">
  <id>com.arindemaurice.raina</id>
  <metadata_license>CC0-1.0</metadata_license>
  <project_license>LicenseRef-Proprietary</project_license>
  <name>RAINA</name>
  <summary>Offline Desktop AI Robot Companion and Local Computer Agent</summary>
  <description>
    <p>RAINA is a standalone, offline-first AI robot companion powered locally by llama.cpp, faster-whisper, and Rust with zero cloud APIs.</p>
  </description>
  <launchable type="desktop-id">raina.desktop</launchable>
  <url type="homepage">https://github.com/arindemaurice/RAINA</url>
  <developer id="com.arindemaurice">
    <name>Arinde Maurice</name>
  </developer>
  <content_rating type="oars-1.1"/>
  <releases>
    <release version="${VERSION}" date="2026-12-18"/>
  </releases>
</component>
EOF
)"

# 1. Portable tar.gz
tar -czf "dist/linux/RAINA-${VERSION}-Linux-x86_64.tar.gz" -C dist RAINA

# 2. Native Debian/Ubuntu/Mint/Pop!_OS .deb package
DEB_ROOT="$(mktemp -d)/raina_${VERSION}_amd64"
mkdir -p "${DEB_ROOT}/DEBIAN" "${DEB_ROOT}/opt/RAINA" "${DEB_ROOT}/usr/bin" \
         "${DEB_ROOT}/usr/share/applications" "${DEB_ROOT}/usr/share/icons/hicolor/256x256/apps" \
         "${DEB_ROOT}/usr/share/metainfo"
cp -a dist/RAINA/* "${DEB_ROOT}/opt/RAINA/"
cp "robot/appearance/assets/raina_head.png" "${DEB_ROOT}/usr/share/icons/hicolor/256x256/apps/raina.png"
printf '%s\n' "${APPDATA_XML}" > "${DEB_ROOT}/usr/share/metainfo/com.arindemaurice.raina.metainfo.xml"

cat > "${DEB_ROOT}/usr/bin/raina" <<'EOF'
#!/usr/bin/env bash
exec /opt/RAINA/RAINA "$@"
EOF
chmod 0755 "${DEB_ROOT}/usr/bin/raina"

cat > "${DEB_ROOT}/usr/share/applications/raina.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=RAINA
Comment=RAINA Local Autonomous AI Robot Companion
Exec=/usr/bin/raina
Icon=raina
Terminal=false
Categories=Utility;ArtificialIntelligence;Accessibility;
StartupWMClass=RAINA
EOF

cat > "${DEB_ROOT}/DEBIAN/control" <<EOF
Package: raina
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: amd64
Replaces: ryna
Conflicts: ryna
Maintainer: Arinde Maurice <arindemaurice@users.noreply.github.com>
Description: RAINA — Offline Desktop AI Robot Companion & Local Computer Agent
 Intelligent offline voice-interactive desktop robot powered locally by llama.cpp and Rust.
 Pure standalone mode (cross-device sync planned for a future release).
EOF

cat > "${DEB_ROOT}/DEBIAN/preinst" <<'EOF'
#!/bin/sh
set -e
pkill -f RYNA 2>/dev/null || true
rm -rf /opt/RYNA /usr/bin/ryna /usr/share/applications/ryna.desktop 2>/dev/null || true
exit 0
EOF
chmod 0755 "${DEB_ROOT}/DEBIAN/preinst"

dpkg-deb --build --root-owner-group "${DEB_ROOT}" "dist/linux/RAINA_${VERSION}_amd64.deb"

# 3. Native Fedora / RHEL / CentOS / Rocky / AlmaLinux / openSUSE .rpm package
if command -v rpmbuild >/dev/null 2>&1; then
    RPM_TOP="$(mktemp -d)"
    mkdir -p "${RPM_TOP}"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}
    cat > "${RPM_TOP}/SPECS/raina.spec" <<EOF
%global debug_package %{nil}
%global __os_install_post %{nil}
%define _build_id_links none

Name:           raina
Version:        ${VERSION}
Release:        ${RELEASE}
Summary:        RAINA — Offline Desktop AI Robot Companion & Local Computer Agent
License:        Proprietary
URL:            https://github.com/arindemaurice/RAINA
BuildArch:      x86_64
AutoReqProv:    no

%description
Intelligent offline voice-interactive desktop robot powered locally by llama.cpp,
faster-whisper, and Rust. Pure standalone mode with zero cloud AI APIs.

%install
mkdir -p %{buildroot}/opt/RAINA
mkdir -p %{buildroot}/usr/bin
mkdir -p %{buildroot}/usr/share/applications
mkdir -p %{buildroot}/usr/share/icons/hicolor/256x256/apps
mkdir -p %{buildroot}/usr/share/metainfo
cp -a "${PROJECT_ROOT}/dist/RAINA/." %{buildroot}/opt/RAINA/
cp "${PROJECT_ROOT}/robot/appearance/assets/raina_head.png" %{buildroot}/usr/share/icons/hicolor/256x256/apps/raina.png
cat > %{buildroot}/usr/bin/raina <<'LAUNCHER'
#!/usr/bin/env bash
exec /opt/RAINA/RAINA "\$@"
LAUNCHER
chmod 0755 %{buildroot}/usr/bin/raina
cat > %{buildroot}/usr/share/applications/raina.desktop <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=RAINA
Comment=RAINA Local Autonomous AI Robot Companion
Exec=/usr/bin/raina
Icon=raina
Terminal=false
Categories=Utility;Accessibility;
StartupWMClass=RAINA
DESKTOP
cat > %{buildroot}/usr/share/metainfo/com.arindemaurice.raina.metainfo.xml <<'METAINFO'
${APPDATA_XML}
METAINFO

%pre
pkill -f RYNA 2>/dev/null || true
rm -rf /opt/RYNA /usr/bin/ryna /usr/share/applications/ryna.desktop 2>/dev/null || true

%files
/opt/RAINA
/usr/bin/raina
/usr/share/applications/raina.desktop
/usr/share/icons/hicolor/256x256/apps/raina.png
/usr/share/metainfo/com.arindemaurice.raina.metainfo.xml
EOF
    rpmbuild --define "_topdir ${RPM_TOP}" -bb "${RPM_TOP}/SPECS/raina.spec"
    find "${RPM_TOP}/RPMS" -name '*.rpm' -exec cp {} "dist/linux/RAINA-${VERSION}-${RELEASE}.x86_64.rpm" \;
    echo "[OK] Built RPM: dist/linux/RAINA-${VERSION}-${RELEASE}.x86_64.rpm"
else
    echo "[WARN] rpmbuild not found; skipping .rpm build"
fi

# 4. Native Arch Linux / Manjaro / EndeavourOS / SteamOS .pkg.tar.zst package
if command -v zstd >/dev/null 2>&1; then
    ARCH_STAGE="$(mktemp -d)"
    mkdir -p "${ARCH_STAGE}/opt/RAINA" "${ARCH_STAGE}/usr/bin" \
             "${ARCH_STAGE}/usr/share/applications" "${ARCH_STAGE}/usr/share/icons/hicolor/256x256/apps" \
             "${ARCH_STAGE}/usr/share/metainfo"
    cp -a dist/RAINA/* "${ARCH_STAGE}/opt/RAINA/"
    cp "robot/appearance/assets/raina_head.png" "${ARCH_STAGE}/usr/share/icons/hicolor/256x256/apps/raina.png"
    printf '%s\n' "${APPDATA_XML}" > "${ARCH_STAGE}/usr/share/metainfo/com.arindemaurice.raina.metainfo.xml"
    cat > "${ARCH_STAGE}/usr/bin/raina" <<'EOF'
#!/usr/bin/env bash
exec /opt/RAINA/RAINA "$@"
EOF
    chmod 0755 "${ARCH_STAGE}/usr/bin/raina"
    cat > "${ARCH_STAGE}/usr/share/applications/raina.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=RAINA
Comment=RAINA Local Autonomous AI Robot Companion
Exec=/usr/bin/raina
Icon=raina
Terminal=false
Categories=Utility;Accessibility;
StartupWMClass=RAINA
EOF
    PKG_BYTES="$(du -sb "${ARCH_STAGE}/opt" "${ARCH_STAGE}/usr" | awk '{s+=$1} END{print s}')"
    BUILD_DATE="$(date +%s)"
    cat > "${ARCH_STAGE}/.PKGINFO" <<EOF
pkgname = raina
pkgbase = raina
pkgver = ${VERSION}-${RELEASE}
pkgdesc = RAINA — Offline Desktop AI Robot Companion & Local Computer Agent
url = https://github.com/arindemaurice/RAINA
builddate = ${BUILD_DATE}
packager = Arinde Maurice <arindemaurice@users.noreply.github.com>
size = ${PKG_BYTES}
arch = x86_64
license = custom:Proprietary
conflict = ryna
replaces = ryna
EOF
    cat > "${ARCH_STAGE}/.INSTALL" <<'EOF'
pre_install() {
  pkill -f RYNA 2>/dev/null || true
  rm -rf /opt/RYNA /usr/bin/ryna /usr/share/applications/ryna.desktop 2>/dev/null || true
}
pre_upgrade() {
  pre_install
}
EOF
    tar --zstd -cf "dist/linux/RAINA-${VERSION}-${RELEASE}-x86_64.pkg.tar.zst" -C "${ARCH_STAGE}" .PKGINFO .INSTALL opt usr
    echo "[OK] Built Arch package: dist/linux/RAINA-${VERSION}-${RELEASE}-x86_64.pkg.tar.zst"
else
    echo "[WARN] zstd not found; skipping Arch .pkg.tar.zst build"
fi

# 5. Universal Linux .AppImage with validated AppStream metadata
APPDIR="$(mktemp -d)/RAINA.AppDir"
mkdir -p "${APPDIR}/usr/bin" "${APPDIR}/usr/share/metainfo" "${APPDIR}/usr/share/applications" "${APPDIR}/usr/share/icons/hicolor/256x256/apps"
cp -a dist/RAINA/* "${APPDIR}/usr/bin/"
cp "robot/appearance/assets/raina_head.png" "${APPDIR}/raina.png"
cp "robot/appearance/assets/raina_head.png" "${APPDIR}/usr/share/icons/hicolor/256x256/apps/raina.png"
printf '%s\n' "${APPDATA_XML}" > "${APPDIR}/usr/share/metainfo/com.arindemaurice.raina.metainfo.xml"
cat > "${APPDIR}/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${0}")")"
exec "${HERE}/usr/bin/RAINA" "$@"
EOF
chmod +x "${APPDIR}/AppRun"
cat > "${APPDIR}/raina.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=RAINA
Exec=RAINA
Icon=raina
Categories=Utility;
Terminal=false
EOF
cp "${APPDIR}/raina.desktop" "${APPDIR}/usr/share/applications/raina.desktop"

if ! command -v appimagetool >/dev/null 2>&1; then
    curl -fsSL https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage -o /tmp/appimagetool
    chmod +x /tmp/appimagetool
    ARCH=x86_64 /tmp/appimagetool --appimage-extract-and-run "${APPDIR}" "dist/linux/RAINA-${VERSION}-Linux-x86_64.AppImage"
else
    ARCH=x86_64 appimagetool "${APPDIR}" "dist/linux/RAINA-${VERSION}-Linux-x86_64.AppImage"
fi

(cd dist/linux && sha256sum RAINA* > SHA256SUMS.txt)
echo "[OK] Built all Linux packages in dist/linux/"
