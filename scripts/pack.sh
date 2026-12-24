#!/bin/bash
# Pack one clean Debian rootfs tar into a BIOS + x86_64 UEFI live ISO.
set -euo pipefail
cd "$(dirname "$0")/.."
archive=${1:-.build/glowy/root.tar.zst}
mkdir -p .build dist
work=$(mktemp -d "$PWD/.build/iso.XXXXXX")
echo "$work" > .build/current-iso
iso=$work/tree
mkdir -p "$iso"/{isolinux,live,boot/grub,EFI/BOOT,.disk}
img=BerylliumOS-1.0-unstable-glowy1-live-amd64.iso
cp assets/isolinux.cfg /usr/lib/ISOLINUX/isolinux.bin /usr/lib/syslinux/modules/bios/{ldlinux.c32,menu.c32,libcom32.c32,libutil.c32} "$iso/isolinux/"
cp assets/grub.cfg "$iso/boot/grub/"
grub-mkstandalone -O x86_64-efi --fonts="" --locales="" --themes="" \
    --modules="part_gpt part_msdos fat iso9660 search search_fs_file linux normal" \
    -o "$iso/EFI/BOOT/BOOTX64.EFI" "boot/grub/grub.cfg=assets/grub.cfg"
truncate -s 16M "$iso/boot/efi.img"
mformat -i "$iso/boot/efi.img" -v BERYLLIUM ::
mmd -i "$iso/boot/efi.img" ::EFI ::EFI/BOOT
mcopy -i "$iso/boot/efi.img" "$iso/EFI/BOOT/BOOTX64.EFI" ::EFI/BOOT/
printf '%s\n' "BerylliumOS 1.0 Unstable (trixie) - Live amd64" >"$iso/.disk/info"
zstd -dc "$archive" | /usr/bin/python3 scripts/compose.py "$iso/live" | \
    sqfstar -no-progress -processors 8 -comp zstd -Xcompression-level 8 -b 256K -default-uid 0 -default-gid 0 "$iso/live/filesystem.squashfs"
cp "$iso/live/filesystem.packages" dist/packages-amd64.txt
! grep -Eqi '^(virtualbox|qemu-|user-mode-linux)' dist/packages-amd64.txt || exit 1
lsinitramfs "$iso/live/initrd.img" > "$work/initrd.lst"
grep -x 'scripts/live' "$work/initrd.lst"
grep -E '/squashfs\.ko(\..+)?$' "$work/initrd.lst"
grep -E '/overlay\.ko(\..+)?$' "$work/initrd.lst"
xorriso -as mkisofs -quiet -iso-level 3 -r -J -joliet-long -V BEOS_10_LIVE \
    -isohybrid-mbr /usr/lib/ISOLINUX/isohdpfx.bin \
    -b isolinux/isolinux.bin -c isolinux/boot.cat -no-emul-boot -boot-load-size 4 -boot-info-table \
    -eltorito-alt-boot -e boot/efi.img -no-emul-boot -isohybrid-gpt-basdat \
    -o "$work/$img" "$iso"
mv "$work/$img" "dist/$img"
(cd dist && sha256sum "$img" >"$img.sha256")
ls -lh "dist/$img"
