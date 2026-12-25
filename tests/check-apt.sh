#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .build
d=$(mktemp -d "$PWD/.build/apt-test.XXXXXX")
mkdir -p "$d"/{lists/partial,archives/partial}
url=${1:-file:$PWD/apt/}
echo "deb [arch=amd64 signed-by=$PWD/overlay/usr/share/keyrings/beryllium.gpg] $url ./" >"$d/test.list"
opts=(-o "Dir::Etc::sourcelist=$d/test.list" -o Dir::Etc::sourceparts=- -o "Dir::State::lists=$d/lists" -o "Dir::Cache=$d" -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache= -o APT::Get::List-Cleanup=false)
apt-get "${opts[@]}" update --error-on=any
apt-cache "${opts[@]}" policy beryllium-desktop
(cd "$d"; apt-get "${opts[@]}" download beryllium-desktop)
cmp "$d"/beryllium-desktop*.deb apt/"$(basename "$d"/beryllium-desktop*.deb)"
(cd "$d"; apt-get "${opts[@]}" download firefox)
cmp "$d"/firefox_*.deb apt/"$(basename "$d"/firefox_*.deb)"
test "$(dpkg-deb -f "$d"/firefox_*.deb Depends)" = "firefox-esr, firefox-esr-l10n-ko"
if dpkg-deb -f "$d"/beryllium-desktop*.deb Depends Recommends | grep -q firefox; then
    echo "Firefox must remain optional" >&2
    exit 1
fi
