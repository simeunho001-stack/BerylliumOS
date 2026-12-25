#!/bin/bash
set -euo pipefail
umask 022
cd "$(dirname "$0")/.."
mkdir -p .build apt
root=$(mktemp -d "$PWD/.build/desktop.XXXXXX")
version=${VERSION:-1.0~unstable1+glowy4}
dpkg --validate-version "$version"
python3 scripts/compose.py "$root" --desktop
mkdir -p "$root/DEBIAN" "$root/usr/share/beryllium"
cp assets/bashrc.inc "$root/usr/share/beryllium/bashrc"
cat > "$root/DEBIAN/control" <<EOF
Package: beryllium-desktop
Version: $version
Architecture: amd64
Section: x11
Priority: optional
Maintainer: BerylliumOS <simeunho001-stack@users.noreply.github.com>
Depends: xfce4, xfce4-terminal, lightdm, lightdm-gtk-greeter, python3, python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1, gstreamer1.0-plugins-good, gstreamer1.0-plugins-bad, gstreamer1.0-libav, openssl, curl, gpgv, librsvg2-common, libwnck-3-0, sudo, ca-certificates, fonts-noto-cjk
Description: BerylliumOS desktop and management tools for Debian 13
 Orbit Wave, Glowy Surfer, tmibo and Orbit Station.
EOF
cat > "$root/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -eu
if [ "$1" = configure ]; then
    ln -sfn ../usr/lib/beryllium/os-release /etc/os-release
    if ! grep -qs 'tmibo --is-guided' /etc/bash.bashrc; then
        cat /usr/share/beryllium/bashrc >>/etc/bash.bashrc
    fi
fi
EOF
chmod 755 "$root/DEBIAN/postinst"
chmod -R go-w "$root"
find "$root/etc" -type f -printf '/etc/%P\n' | sort > "$root/DEBIAN/conffiles"
dpkg-deb --root-owner-group -Zxz --build "$root" "apt/beryllium-desktop_${version}_amd64.deb"
