#!/bin/bash
# Build on Debian 13 amd64 with newuidmap/newgidmap and configured subordinate IDs.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $EUID == 0 || $(dpkg --print-architecture) != amd64 ]]; then
    echo "Debian 13 amd64 일반 계정에서 실행하세요." >&2
    exit 1
fi
for cmd in mmdebstrap newuidmap newgidmap zstd sqfstar xorriso grub-mkstandalone \
           python3 mformat mcopy mmd lsinitramfs; do
    command -v "$cmd" >/dev/null || { echo "필요한 도구 $cmd" >&2; exit 1; }
done
mkdir -p .build
tmp=$(mktemp -d "$PWD/.build/debian.XXXXXX")
pkgs=$(xargs <packages.txt | tr ' ' ',')
mmdebstrap --mode=unshare --variant=minbase --architectures=amd64 --format=tar \
    --aptopt='APT::Install-Recommends "false"' --include="$pkgs" \
    --setup-hook='mkdir -p "$1/etc/initramfs-tools/conf.d"' \
    --setup-hook='printf "COMPRESS=zstd\nCOMPRESSLEVEL=3\nRESUME=none\n" >"$1/etc/initramfs-tools/conf.d/beryllium"' \
    --customize-hook='cp scripts/configure-guest.sh "$1/run/beryllium-build-target"' \
    --customize-hook='chroot "$1" /bin/bash /run/beryllium-build-target' \
    trixie - \
    'deb https://deb.debian.org/debian trixie main' \
    'deb https://deb.debian.org/debian trixie-updates main' \
    'deb https://deb.debian.org/debian-security trixie-security main' \
    | zstd -T4 -2 -o "$tmp/root.tar.zst"
scripts/pack.sh "$tmp/root.tar.zst"
