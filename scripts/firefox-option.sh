#!/bin/bash
# Build an optional APT name. No browser binary or installer hooks are included.
set -euo pipefail
umask 022
cd "$(dirname "$0")/.."
mkdir -p .build apt
root=$(mktemp -d "$PWD/.build/firefox-option.XXXXXX")
mkdir -p "$root/DEBIAN" "$root/usr/share/doc/firefox"
cp LICENSE "$root/usr/share/doc/firefox/copyright"
cat >"$root/DEBIAN/control" <<'EOF'
Package: firefox
Version: 153~beryllium1
Architecture: all
Section: metapackages
Priority: optional
Maintainer: BerylliumOS <simeunho001-stack@users.noreply.github.com>
Depends: firefox-esr, firefox-esr-l10n-ko
Description: Optional Firefox ESR with Korean localization for BerylliumOS
 This metapackage selects the Debian Firefox ESR packages. It contains
 no Mozilla binaries and does not change the BerylliumOS default browser.
EOF
chmod 755 "$root"
dpkg-deb --root-owner-group --build "$root" apt/firefox_153~beryllium1_all.deb
