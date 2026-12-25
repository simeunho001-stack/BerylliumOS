# 1.0 Unstable 빌드 및 검증

Debian 13 amd64에서 실행합니다. 기본 도구는 bash, git, python3, curl, dpkg-dev, apt-utils, gnupg, xorriso입니다. 하위 경로에 공백이 없는 작업 폴더를 사용하세요. ISO와 중간 파일은 Git 추적 대상에서 제외합니다.

## 설치판

```sh
bash scripts/installer.sh
```

스크립트는 저장소의 서명된 패키지와 Debian 13.8.0 amd64 netinst 원본을 사용합니다. 원본 다운로드 주소가 변경되면 [Debian CD 보관소](https://cdimage.debian.org/mirror/cdimage/archive/)에서 같은 ISO를 받아 첫 번째 인수로 지정하세요. 최초 제작 시 [공식 서명](https://www.debian.org/CD/verify)을 확인했으며 빌드 스크립트가 해당 SHA-256을 대조합니다. Debian Installer가 인터넷에서 패키지를 가져오므로 네트워크 연결과 Debian 미러가 필요합니다. 파티션이나 계정 암호를 미리 지정하지 않습니다.

데스크톱을 수정할 때는 다음과 같이 새 버전을 지정합니다. 공개 배포 전에는 패키지와 운영체제 버전 표시를 함께 갱신합니다.

```sh
VERSION=1.0~unstable2 scripts/desktop.sh
scripts/installer.sh /path/to/debian-13.8.0-amd64-netinst.iso apt/beryllium-desktop_1.0~unstable2_amd64.deb
```

## 라이브판

mmdebstrap, uidmap, debootstrap, debian-archive-keyring, squashfs-tools, grub-common, grub-efi-amd64-bin, isolinux, syslinux-common, xorriso, mtools, initramfs-tools-core, zstd가 필요합니다. 일반 사용자 네임스페이스와 해당 사용자의 하위 UID·GID 매핑이 구성된 환경에서 빌드하세요.

```sh
bash scripts/build.sh
```

최초 제작본은 격리한 Debian 가상 환경에서 준비한 루트 파일 시스템을 `scripts/pack.sh /path/to/root.tar.zst`로 조립했습니다. 새 환경에서 mmdebstrap 경로의 전체 재빌드는 검증하지 않았습니다. 시점별 Debian 패키지 차이로 이미지 해시가 달라질 수 있습니다.

## 업데이트 발행

배포용 서명 비밀키는 저장소에 포함하지 않습니다. 발행자는 승인된 키가 들어 있는 GNUPGHOME을 사용합니다. 자체 배포판은 overlay/usr/share/keyrings/beryllium.gpg와 overlay/usr/share/beryllium-archive.list를 자체 공개키와 저장소 주소로 바꾸고 두 이미지도 다시 만드세요. 키가 만료되기 전에 새 공개키를 포함하는 패키지를 기존 키로 서명하여 먼저 배포하세요.

```sh
GNUPGHOME=/path/to/secure/keyring scripts/sign-apt.sh
tests/check-apt.sh
```

클라이언트가 받는 Packages와 InRelease, 패키지 파일을 한 커밋으로 관리합니다. 공개 후에는 다음 명령으로 원격 패키지를 로컬 원본과 대조합니다.

```sh
tests/check-apt.sh https://raw.githubusercontent.com/simeunho001-stack/BerylliumOS/main/apt/
```

## 검사

```sh
python3 -B -m unittest discover -s tests
bash tests/check-iso.sh
bash scripts/package-glowy.sh
```

초로미 단독 패키지에는 브라우저 코드와 MIT 고지문을 포함합니다. GTK 테스트용 데스크톱에서 PYTHONPATH를 overlay/usr/local/lib/beryllium으로 지정하고 tests/glowy_webkit.py와 tests/glowy_station.py를 실행할 수 있습니다.

1.0 시험 범위는 QEMU에서 라이브 로그인, 설치판 BIOS·UEFI 부팅 메뉴, 사무용 설치 목록 전달, 양쪽 패키지 구성의 의존성 계산, 격리한 Debian 13 루트에서 설치 마무리와 dpkg 검사입니다. 실제 PC의 디스크 설치부터 재부팅까지 전체 경로, 여러 PC의 내부망 통신, 기관 규모 배포는 검증하지 않았습니다.

## 선택 설치용 Firefox 패키지

`scripts/firefox-option.sh`는 실행 파일 없이 Debian Firefox ESR 및 한국어 패키지를 의존성으로 지정하는 `firefox` 메타패키지를 만듭니다. 배포 시 데스크톱 패키지와 함께 `scripts/sign-apt.sh`를 실행합니다. 새 데스크톱 빌드 자체에는 Firefox를 포함하지 않습니다.
