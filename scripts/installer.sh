#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .build dist
iso=${1:-.build/release/debian-13.8.0-amd64-netinst.iso}
if [ ! -f "$iso" ]; then
    mkdir -p "$(dirname "$iso")"
    curl -fL --retry 2 https://cdimage.debian.org/debian-cd/13.8.0/amd64/iso-cd/debian-13.8.0-amd64-netinst.iso -o "$iso"
fi
echo "3770c7a54890f7574a68a8b402e553806a81d6bccfb379554caad3a9a857931e  $iso" | sha256sum -c -
work=$(mktemp -d "$PWD/.build/installer.XXXXXX")
out=BerylliumOS-1.0-unstable-glowy4-install-amd64.iso
mkdir -p "$work"/{beryllium,isolinux,boot/grub}
cp installer/finish "$work/beryllium/"
cp "${2:-apt/beryllium-desktop_1.0~unstable1+glowy4_amd64.deb}" "$work/beryllium/desktop.deb"
xorriso -osirrox on -indev "$iso" -extract /md5sum.txt "$work/orig" -extract /boot/grub/grub.cfg "$work/header"
awk '/^insmod play|^menuentry/{exit} {print}' "$work/header" > "$work/boot/grub/grub.cfg"
cat > "$work/isolinux/isolinux.cfg" <<EOF
path
prompt 0
timeout 0
default vesamenu.c32
menu title BerylliumOS 1.0 Unstable | Debian 13 amd64 | Internet required
EOF
pkgs=$(tr ' ' '\n' <packages.txt | grep -vE '^($|linux-image-amd64|initramfs-tools|live-boot|live-boot-initramfs-tools|systemd-sysv|busybox)$' | xargs)
for mode in standard office; do
    title='BerylliumOS 1.0 Unstable - XFCE'
    extra=''
    if [ "$mode" = office ]; then
        title="$title + LibreOffice"
        extra='libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-gtk3 libreoffice-l10n-ko'
    fi
    cp installer/common.cfg "$work/beryllium/$mode.cfg"
    echo "d-i pkgsel/include string gpgv $pkgs $extra" >> "$work/beryllium/$mode.cfg"
    args="locale=ko_KR.UTF-8 keyboard-configuration/xkb-keymap=kr file=/cdrom/beryllium/$mode.cfg"
    cat >> "$work/isolinux/isolinux.cfg" <<EOF
label $mode
    menu label $title
    kernel /install.amd/vmlinuz
    append vga=788 initrd=/install.amd/gtk/initrd.gz $args --- quiet
EOF
    cat >> "$work/boot/grub/grub.cfg" <<EOF
menuentry '$title' {
    linux /install.amd/vmlinuz vga=788 $args --- quiet
    initrd /install.amd/gtk/initrd.gz
}
EOF
done
(cd "$work"; grep -vE '  \./(isolinux/isolinux.cfg|boot/grub/grub.cfg)$' orig >md5sum.txt
md5sum ./beryllium/* ./isolinux/isolinux.cfg ./boot/grub/grub.cfg >>md5sum.txt)
xorriso -indev "$iso" -outdev "$work/$out" -overwrite on \
 -map "$work/beryllium" /beryllium -map "$work/isolinux/isolinux.cfg" /isolinux/isolinux.cfg \
 -map "$work/boot/grub/grub.cfg" /boot/grub/grub.cfg -map "$work/md5sum.txt" /md5sum.txt \
 -boot_image any replay -commit -end
mv "$work/$out" dist/
(cd dist; sha256sum "$out" > "$out.sha256")
