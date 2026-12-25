#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
cd "$(dirname "$0")/.."
umask 022
mkdir -p dist .build
root=$(mktemp -d "$PWD/.build/glowy-package.XXXXXX")
app="$root/usr/share/glowy-surfer"
doc="$root/usr/share/doc/glowy-surfer"
mkdir -p "$root/DEBIAN" "$app" "$doc" "$root/usr/bin" "$root/usr/share/applications"
cp overlay/usr/local/lib/beryllium/{glowy.py,glowy_policy.py,glowy.svg,LICENSE-Glowy.txt} "$app/"
cp "$app/LICENSE-Glowy.txt" "$doc/copyright"
cp GLOWY.md "$doc/README.ko.md"
sed -e 's|/usr/local/lib/beryllium|/usr/share/glowy-surfer|g' overlay/usr/local/bin/glowy-surfer > "$root/usr/bin/glowy-surfer"
chmod 755 "$root/usr/bin/glowy-surfer"
sed -e 's|/usr/local/lib/beryllium|/usr/share/glowy-surfer|g;s|/usr/local/bin/|/usr/bin/|g' overlay/usr/local/share/applications/glowy-surfer.desktop > "$root/usr/share/applications/glowy-surfer.desktop"
cat > "$root/DEBIAN/control" <<'EOF'
Package: glowy-surfer
Version: 1.0~unstable1+glowy4
Section: web
Priority: optional
Architecture: all
Maintainer: Glowy Surfer contributors <simeunho001-stack@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1, gstreamer1.0-plugins-good, gstreamer1.0-plugins-bad, gstreamer1.0-libav, librsvg2-common, ca-certificates, bubblewrap, xdg-dbus-proxy
Recommends: fonts-noto-cjk
Description: Glowy Surfer WebKitGTK browser with optional BerylliumOS policies
 A Korean-language browser with private sessions and optional tmibo and
 Orbit Station integration. The standalone package requires a desktop session.
EOF
chmod 755 "$root"
chmod -R go-w "$root"
dpkg-deb --root-owner-group --build "$root" dist/glowy-surfer_1.0~unstable1+glowy4_all.deb
(cd dist && sha256sum glowy-surfer_1.0~unstable1+glowy4_all.deb >glowy-surfer_1.0~unstable1+glowy4_all.deb.sha256)
