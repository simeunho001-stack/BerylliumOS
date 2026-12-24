#!/bin/bash
set -euo pipefail
umask 022
cd "$(dirname "$0")/../apt"
export GNUPGHOME=${GNUPGHOME:-"$PWD/../.build/keyring"}
key=../overlay/usr/share/keyrings/beryllium.gpg
id=$(gpg --batch --show-keys --with-colons "$key" | awk -F: '/^fpr:/{print $10;exit}')
dpkg-scanpackages . /dev/null >Packages
gzip -n -9 -c Packages >Packages.gz
apt-ftparchive -o APT::FTPArchive::Release::Origin=BerylliumOS -o APT::FTPArchive::Release::Label=BerylliumOS release . >Release
gpg --batch --yes --local-user "$id" --clearsign -o InRelease Release
gpgv --keyring "$PWD/$key" InRelease
