#!/bin/bash
# Run inside the disposable Debian root only.
set -euo pipefail
test -e /run/beryllium-build-target || exit 1
export DEBIAN_FRONTEND=noninteractive
printf 'en_US.UTF-8 UTF-8\nko_KR.UTF-8 UTF-8\n' >/etc/locale.gen
locale-gen
update-locale LANG=ko_KR.UTF-8 LANGUAGE=ko_KR:ko
ln -sf /usr/share/zoneinfo/Asia/Seoul /etc/localtime
echo Asia/Seoul > /etc/timezone
echo beryllium > /etc/hostname
echo '127.0.0.1 localhost
127.0.1.1 beryllium
::1 localhost ip6-localhost ip6-loopback' > /etc/hosts
adduser --disabled-password --gecos 'Beryllium' --uid 1000 beryllium
for group in sudo audio video plugdev netdev cdrom render; do
  if getent group "$group"; then usermod -aG "$group" beryllium; fi
done
echo beryllium:beryllium | chpasswd
passwd -l root
systemctl enable lightdm
systemctl set-default graphical.target
echo 'deb https://deb.debian.org/debian trixie main
deb https://deb.debian.org/debian trixie-updates main
deb https://deb.debian.org/debian-security trixie-security main' >/etc/apt/sources.list
k=$(basename /lib/modules/*)
depmod "$k"
if [ ! -e "/boot/initrd.img-$k" ]; then update-initramfs -c -k "$k"; fi
lsinitramfs "/boot/initrd.img-$k" | grep -x 'scripts/live'
dpkg-query -W -f='${Package}\t${Version}\n' >/root/package-list
apt-get clean
rm -f /var/log/*.log /var/log/apt/* /var/log/installer/* /var/lib/systemd/random-seed /var/lib/dbus/machine-id
: >/etc/machine-id
ln -s /etc/machine-id /var/lib/dbus/machine-id
rm -f /etc/resolv.conf
touch /etc/resolv.conf
