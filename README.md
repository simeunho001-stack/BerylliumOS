# 베릴륨OS 1.0 Unstable

학교 컴퓨터실, 공공기관, 기업의 공용 PC와 사무 환경을 위한 한국어 Debian 13 Trixie 기반 배포판입니다. 첫 공개판은 amd64와 XFCE 4.20 X11을 지원합니다. Orbit Wave 3.4, 초로미 서퍼, tmibo, Orbit 스테이션이 들어 있습니다.

**불안정판입니다.** 업무용 PC를 교체하기 전에 별도 가상 머신에서 설치와 업데이트를 먼저 시험하세요. [Glowy 4 수정판 다운로드](https://github.com/simeunho001-stack/BerylliumOS/releases/tag/v1.0-unstable-glowy4) · 저장소는 빌드 가능한 소스와 서명된 APT 패키지를 제공합니다. ISO 제작 절차는 [빌드 안내](BUILD.md)에 있습니다.

![라이브 데스크톱](docs/live.png)

## 설치판과 라이브판

| 이미지 | 사용 방법 |
|---|---|
| BerylliumOS-1.0-unstable-glowy4-install-amd64.iso | Debian 네트워크 설치. 계정과 디스크를 직접 지정하고 설치 이후에도 파일과 설정을 유지합니다. |
| BerylliumOS-1.0-unstable-glowy4-live-amd64.iso | 디스크 없이 시험할 수 있습니다. 사용자 이름과 초기 암호는 모두 `beryllium`입니다. 재부팅하면 변경이 사라집니다. |

![설치 선택 화면](docs/installation.png)

1. 설치판으로 부팅해 XFCE 기본형 또는 **XFCE + LibreOffice**를 선택합니다. 사무용 구성에는 Writer, Calc, Impress와 한국어 지원이 포함됩니다.
2. Debian 설치 화면에서 인터넷 연결을 설정하고 개인 계정과 암호를 만듭니다. 첫 계정에는 sudo 권한이 있습니다.
3. 대상 디스크와 파티션 변경 내용을 확인하세요. 디스크 전체 사용은 기존 자료를 삭제합니다. 설치 완료 후 ISO를 분리하고 재시작합니다.
4. 초로미 서퍼는 기본 웹 브라우저입니다. 한영 전환은 Ctrl+Space, 터미널은 Ctrl+Alt+T입니다.

## 시스템 사양

| 항목 | 1.0 시험 최소 기준 | 사무용 권장 |
|---|---|---|
| CPU | x86-64 2코어 | x86-64 4코어 이상 |
| 메모리 | 2 GiB | 8 GiB 이상 |
| 설치 디스크 | 20 GiB | 64 GiB 이상 SSD |
| 화면 | 1024×768 | 1280×800 이상 |
| 네트워크 | 설치판은 인터넷 필요 | 유선 LAN과 인터넷 |

QEMU 2 vCPU, RAM 2 GiB에서 라이브 로그인과 XFCE 시작 화면을 확인했습니다. 설치 사양은 [Debian 데스크톱 기준](https://www.debian.org/releases/trixie/amd64/ch03s04.en.html)과 패키지 용량을 고려한 프로젝트 기준입니다. 디스크와 화면의 물리적 하한은 측정하지 않았습니다. 여러 탭과 문서를 동시에 사용할 때는 권장 사양을 적용하세요.

## 업데이트

설치판의 시작 화면에서 **업데이트**를 누르거나 `beryllium-update`를 실행합니다. 첫 실행에서 저장소 서명을 확인하면 APT에 자동 등록합니다. `beryllium-update --os`는 저장소 등록을 다시 시도하고 실패하면 중단합니다. `--preview`는 실행 계획만 보여줍니다. 성공한 뒤에는 gdfix 실행을 선택할 수 있습니다.

Debian 패키지와 함께 `beryllium-desktop`의 새 버전을 받습니다. 이 패키지에 시작 화면, 버전 정보, 브라우저, tmibo, 스테이션, 새 계정에 적용할 테마가 포함됩니다. 사용 중인 홈 디렉터리의 개별 설정은 덮어쓰지 않습니다. Debian 메이저 버전 전환과 라이브 ISO 교체는 별도입니다.

- [APT 저장소](apt/) 공개키 지문은 `5FFA 537D CBFD EE40 61C3 217A D44A B2F7 D167 C9B7`입니다.
- 서명 확인에 실패하면 저장소 등록을 중단하고 키와 배포 경로를 확인하세요.
- 설치판 계정과 라이브 계정은 서로 다릅니다. 라이브 세션에서 업데이트한 내용은 저장되지 않습니다.

## 브라우저 업데이트와 선택 설치

**glowy4 · 다운로드 버그 수정**

설치판은 초로미 서퍼를 닫고 `beryllium-update --os`를 실행하면 서명된 저장소를 등록하고 패키지 목록을 갱신합니다. glowy2부터 데스크톱 패키지에 GStreamer 동영상 파서와 디코더를 추가했습니다. glowy3에서는 일반 계정의 파일 다운로드 제한도 기본으로 꺼져 있습니다. 기존 관리 프로필과 Orbit Station 정책은 유지됩니다.

glowy4 라이브판에는 서명된 저장소가 등록돼 있습니다. 패키지를 설치하기 전에 `sudo apt update`로 목록을 갱신하세요. 재부팅하면 라이브 세션의 변경 사항이 사라집니다.

Firefox는 기본 설치나 일반 업데이트에 포함하지 않습니다. 관리자가 별도로 설치하려면 저장소 등록 후 다음 명령을 사용하세요.

```sh
sudo apt install firefox
```

베릴륨OS의 `firefox`는 Debian의 Firefox ESR과 한국어팩을 선택하는 메타패키지입니다. 실행 코드와 브라우저 바이너리는 Debian에서 받습니다. 초로미 서퍼의 도메인 정책은 다른 브라우저에 자동 적용되지 않습니다. 관리 기기에서는 설치 전에 기관 정책을 확인하세요.

## 선택형 운영 프로필

시작 화면의 **tmibo 설정**에서 프로필을 고릅니다. 초기값은 non-tmibo입니다. 나이, 생년월일, 소속을 수집하거나 기준에 따라 강제 전환하지 않습니다. 명칭과 연령대는 관리자가 운영 방식을 정할 때 참고하는 분류입니다.

| 프로필 | 적용 내용 |
|---|---|
| non-tmibo | 일반 터미널, 인증 후 초로미 제한 설정 변경 |
| tmibo | 새 Bash 창에 tmibo 입력 도우미 적용 |
| tmibo-teen (13~19) | 도우미, tmibo sudo 제한, 선택적 AI 도메인 차단 |
| tmibo-kids (16 이하) | 도우미, tmibo sudo 제한, SNS·커뮤니티 차단, 기본적으로 YouTube와 AI 제한 |

tmibo 암호는 Linux 계정 암호와 별도로 설정합니다. tmibo는 사용자 계정에서 동작하는 도우미입니다. 다른 셸이나 시스템의 관리자 권한을 통제하는 기능은 제공하지 않습니다. 실제 기관의 보안 정책은 별도 계정, 시스템 권한과 네트워크 관리가 필요합니다.

[초로미 서퍼 사용 안내](GLOWY.md) · [내부망과 운영 도구](docs/operations.md)

## 라이선스

이 프로젝트가 권리를 보유한 코드 및 자산, Orbit Wave 3.4와 초로미 서퍼는 [MIT](LICENSE)입니다. 학교, 기업, 기관, 개인 모두 무료로 사용·수정·재배포할 수 있습니다. 배포 시 저작권 표시와 허가문을 유지하세요. 초로미의 [개별 고지](overlay/usr/local/lib/beryllium/LICENSE-Glowy.txt)도 포함합니다.

전체 운영체제에는 여러 라이선스가 적용됩니다. [Debian](https://www.debian.org/legal/licenses/), [LibreOffice](https://www.libreoffice.org/about-us/licenses/), [WebKitGTK](https://webkit.org/licensing-webkit/) 등은 각 구성요소의 조건을 따릅니다. ISO나 수정 패키지를 재배포하기 전 /usr/share/doc 아래의 패키지별 copyright, 고지문과 대응 소스 제공 요건을 확인하세요. 이 프로젝트는 Debian의 공식 배포판이 아닙니다.
