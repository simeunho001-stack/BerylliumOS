#!/bin/bash
# Inspect the actual ISO without mounts.
set -euo pipefail
cd "$(dirname "$0")/.."
image="$PWD/dist/BerylliumOS-1.0-unstable-glowy4-live-amd64.iso"
work=$(mktemp -d "$PWD/.build/inspect.XXXXXX")
(cd dist && sha256sum -c "$(basename "$image").sha256")
xorriso -indev "$image" -report_el_torito plain 2>&1 | tee "$work/boot.txt"
grep -Eq 'BIOS +y' "$work/boot.txt"
grep -Eq 'UEFI +y' "$work/boot.txt"
fs="$work/fs.squashfs"
xorriso -osirrox on -indev "$image" -extract /live/filesystem.squashfs "$fs" -extract /live/filesystem.packages "$work/packages" 2>&1 | tail -5
cmp "$work/packages" dist/packages-amd64.txt
unsquashfs -cat "$fs" etc/apt/sources.list.d/beryllium.list | cmp - overlay/usr/share/beryllium-archive.list
unsquashfs -cat "$fs" usr/share/keyrings/beryllium.gpg | cmp - overlay/usr/share/keyrings/beryllium.gpg
if grep -Eq "^firefox(-esr)?[[:space:]]" "$work/packages"; then exit 1; fi
for pkg in gstreamer1.0-libav gstreamer1.0-plugins-bad live-boot xfce4 xfce4-terminal xfwm4 gir1.2-webkit2-4.1 bubblewrap fcitx5-hangul linux-image-amd64 sudo python3-gi qt6-svg-plugins at-spi2-core; do
    grep "^$pkg[[:space:]]" "$work/packages"
done
if grep -Ei '^(gnome-mahjongg|gnome-shell|lxqt-session|mate-session|plasma-desktop|cinnamon|virtualbox|qemu-|user-mode-linux)' "$work/packages"; then exit 1; fi
unsquashfs -lln "$fs" >"$work/files"
grep -Eq '^.rwsr-xr-x +0/0 .*squashfs-root/usr/bin/sudo$' "$work/files"
grep -Eq '^.rwsr-xr-x +0/0 .*squashfs-root/usr/bin/su$' "$work/files"
grep -Eq '^.rwxr-xr-x +0/0 .*squashfs-root/usr/local/bin/tmibo$' "$work/files"
grep -q '1000/1000 .*squashfs-root/home/beryllium/.local/share/orbit-wave/menu.py$' "$work/files"
grep -q 'squashfs-root/usr/share/xsessions/xfce.desktop$' "$work/files"
test "$(grep -Ec '/(x|wayland-)sessions/.*\.desktop$' "$work/files")" -eq 1
if grep -E 'squashfs-root/(home/[^b]|debootstrap/|debs/|etc/skel/\.config/tmibo/|var/cache/apt/archives/.*\.deb)' "$work/files"; then exit 1; fi
unsquashfs -cat "$fs" etc/os-release | grep '베릴륨OS'
unsquashfs -cat "$fs" etc/hostname | grep '^beryllium$'
unsquashfs -cat "$fs" etc/debian_version | grep '^13'
unsquashfs -cat "$fs" etc/locale.conf 2>/dev/null | grep 'ko_KR' || unsquashfs -cat "$fs" etc/default/locale | grep ko_KR
unsquashfs -cat "$fs" usr/local/share/beryllium/Orbit-Wave-3.4.pyz | cmp - assets/Orbit-Wave-3.4.pyz
unsquashfs -cat "$fs" usr/local/lib/beryllium/tmibo.py | cmp - overlay/usr/local/lib/beryllium/tmibo.py
unsquashfs -cat "$fs" usr/local/lib/beryllium/center.py | cmp - overlay/usr/local/lib/beryllium/center.py
unsquashfs -cat "$fs" home/beryllium/.bashrc | grep 'tmibo --is-guided'
unsquashfs -cat "$fs" etc/lightdm/lightdm.conf.d/60-beryllium.conf | grep greeter-hide-users=false
for command in glowy-surfer orbit-station gdfix beryllium-update xfce4-session-logout; do
    grep -Eq "^.rwxr-xr-x +0/0 .*squashfs-root/usr/local/bin/$command$" "$work/files"
    unsquashfs -cat "$fs" "usr/local/bin/$command" | cmp - "overlay/usr/local/bin/$command"
done
unsquashfs -cat "$fs" etc/os-release | grep '1.0 Unstable'
for item in usr/local/lib/beryllium/glowy.py usr/local/lib/beryllium/glowy_policy.py usr/local/lib/beryllium/glowy.svg usr/local/lib/beryllium/room.py usr/local/lib/beryllium/station.py etc/lightdm/lightdm-gtk-greeter.conf usr/local/lib/beryllium/logout.py usr/share/themes/Beryllium-Greeter/gtk-3.0/gtk.css; do
    unsquashfs -cat "$fs" "$item" | cmp - "overlay/$item"
done
if grep -q 'password.scrypt$' "$work/files"; then exit 1; fi
echo 'BerylliumOS image checks passed.'
