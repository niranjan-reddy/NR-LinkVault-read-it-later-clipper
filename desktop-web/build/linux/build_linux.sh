#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DESKTOP_WEB="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
REPOSITORY_ROOT="$(cd -- "$DESKTOP_WEB/.." && pwd)"
PYTHON_ENVIRONMENT="$DESKTOP_WEB/.venv-packaging"
OUTPUT_DIR="$SCRIPT_DIR/output"

for command_name in dpkg-deb tar; do
    command -v "$command_name" >/dev/null 2>&1 || {
        printf 'Missing required command: %s\n' "$command_name" >&2
        exit 1
    }
done

if [[ -n "${PYTHON:-}" ]]; then
    BUILD_PYTHON="$PYTHON"
else
    if [[ ! -x "$PYTHON_ENVIRONMENT/bin/python" ]]; then
        python3 -m venv "$PYTHON_ENVIRONMENT"
    fi
    BUILD_PYTHON="$PYTHON_ENVIRONMENT/bin/python"
fi
"$BUILD_PYTHON" -m pip install --upgrade pip
"$BUILD_PYTHON" -m pip install -r "$DESKTOP_WEB/requirements.txt"
"$BUILD_PYTHON" "$DESKTOP_WEB/build/make_icon.py"

"$BUILD_PYTHON" -m PyInstaller --noconfirm --clean \
    --distpath "$SCRIPT_DIR/dist" \
    --workpath "$SCRIPT_DIR/work" \
    "$SCRIPT_DIR/LinkVault-linux.spec"

ARCH="$(dpkg --print-architecture)"
VERSION="1.0.0"
mkdir -p "$OUTPUT_DIR"
PACKAGE_ROOT="$SCRIPT_DIR/package-root"
rm -rf -- "$PACKAGE_ROOT"
install -d "$PACKAGE_ROOT/opt/linkvault" \
    "$PACKAGE_ROOT/usr/bin" \
    "$PACKAGE_ROOT/usr/share/applications" \
    "$PACKAGE_ROOT/usr/share/icons/hicolor/256x256/apps" \
    "$PACKAGE_ROOT/usr/share/doc/linkvault" \
    "$PACKAGE_ROOT/usr/share/linkvault" \
    "$PACKAGE_ROOT/DEBIAN"
cp -a "$SCRIPT_DIR/dist/linkvault/." "$PACKAGE_ROOT/opt/linkvault/"
ln -s /opt/linkvault/linkvault "$PACKAGE_ROOT/usr/bin/linkvault"
install -m 0644 "$SCRIPT_DIR/linkvault.png" \
    "$PACKAGE_ROOT/usr/share/icons/hicolor/256x256/apps/linkvault.png"
install -m 0644 "$REPOSITORY_ROOT/EULA.md" "$PACKAGE_ROOT/usr/share/doc/linkvault/EULA.md"
install -m 0644 "$REPOSITORY_ROOT/LICENSE" "$PACKAGE_ROOT/usr/share/doc/linkvault/LICENSE"
install -m 0644 "$SCRIPT_DIR/linkvault.service" "$PACKAGE_ROOT/usr/share/linkvault/linkvault.service"
install -m 0755 "$SCRIPT_DIR/install_service.sh" "$PACKAGE_ROOT/usr/share/linkvault/install_service.sh"

cat > "$PACKAGE_ROOT/usr/share/applications/linkvault.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=LinkVault
Comment=Offline-first read-it-later library
Exec=/usr/bin/linkvault
Icon=linkvault
Terminal=false
Categories=Office;Utility;
DESKTOP

cat > "$PACKAGE_ROOT/DEBIAN/control" <<CONTROL
Package: linkvault
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Depends: libc6 (>= 2.31), libstdc++6, libgcc-s1, libxcb-cursor0
Maintainer: LinkVault
Description: Local-first offline article reader and knowledge base
 LinkVault clips articles locally, indexes them with SQLite FTS5, and offers
 desktop, web, and optional Android synchronization workflows.
CONTROL

DEBIAN_PATH="$OUTPUT_DIR/linkvault_${VERSION}_${ARCH}.deb"
dpkg-deb --build --root-owner-group "$PACKAGE_ROOT" "$DEBIAN_PATH"

ARCHIVE_ROOT="$SCRIPT_DIR/archive-root"
rm -rf -- "$ARCHIVE_ROOT"
mkdir -p "$ARCHIVE_ROOT/LinkVault-linux-$ARCH"
cp -a "$SCRIPT_DIR/dist/linkvault" "$ARCHIVE_ROOT/LinkVault-linux-$ARCH/"
install -m 0644 "$REPOSITORY_ROOT/EULA.md" "$ARCHIVE_ROOT/LinkVault-linux-$ARCH/EULA.md"
install -m 0644 "$REPOSITORY_ROOT/LICENSE" "$ARCHIVE_ROOT/LinkVault-linux-$ARCH/LICENSE"
install -m 0644 "$SCRIPT_DIR/linkvault.service" "$ARCHIVE_ROOT/LinkVault-linux-$ARCH/linkvault.service"
install -m 0755 "$SCRIPT_DIR/install_service.sh" "$ARCHIVE_ROOT/LinkVault-linux-$ARCH/install_service.sh"
tar -C "$ARCHIVE_ROOT" -czf "$OUTPUT_DIR/linkvault-linux-${ARCH}.tar.gz" "LinkVault-linux-$ARCH"

printf 'Created:\n  %s\n  %s\n' \
    "$DEBIAN_PATH" \
    "$OUTPUT_DIR/linkvault-linux-${ARCH}.tar.gz"