"""tmibo 1.0 — interactive, single-command launcher for BerylliumOS."""
import json
import time
import os
from pathlib import Path
import getpass
import hashlib
import hmac
import secrets
import warnings
import re
import shlex
import subprocess
import sys
import tempfile

VERSION = "1.0-unstable"
CONFIG = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "tmibo" / "settings.json"
SETTINGS = "/usr/local/bin/beryllium"
MODES = {"open":"non-tmibo", "guided":"tmibo", "teen":"tmibo-teen · 13~19", "kids":"tmibo-kids · 16 이하"}
ALIASES = {"non-tmibo":"open","tmibo":"guided","tmibo-teen":"teen","tmibo-kids":"kids",
           "kids13":"kids","kids14":"kids","kids16":"kids","teen18":"teen","teen19":"teen"}
HELP = """tmibo  ·  베릴륨OS 터미널 권한 빌리기
  tmibo                   인증한 뒤 일반 Bash 열기 (exit로 종료)
  tmibo glowy-surfer            인증한 뒤 현재 계정으로 앱 하나 실행
  tmibo sudo apt update   sudo 인증 후 패키지 목록 갱신
  tmibo gdfix             현재 커널의 헤더 설치
  tmibo beryllium-update  패키지 업데이트 후 gdfix 실행 선택
  tmibo --passwd          전용 비밀번호 설정 또는 변경
  tmibo --status          현재 모드와 사용자 명령 확인
  tmibo --mode guided     새 터미널에서 tmibo 접두어 사용
  tmibo --mode kids       선택 프로필 kids 또는 teen (연령 자동 적용 없음)
  tmibo --mode open       일반 터미널 사용 (기본값)
  tmibo --add 이름 명령 [인수...]
  tmibo @이름 [인수...]   등록한 명령 실행
  tmibo --remove 이름     사용자 명령 삭제
  tmibo --reset           tmibo 설정만 초기화
  tmibo --settings        설정 창 열기
사용자 명령은 프로그램과 인수로 저장합니다. 셸 문법은 해석하지 않습니다.
tmibo 모드는 입력 도우미입니다. 다른 앱이나 시스템 접근을 차단하지 않습니다."""


def check_alias(name, cmd):
    if not re.fullmatch(r"[\w-]{1,32}", name):
        raise ValueError("이름은 한글, 영문, 숫자, 밑줄, 붙임표로 1~32자까지 입력하세요.")
    if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) and "\0" not in x for x in cmd):
        raise ValueError("실행할 프로그램과 인수를 확인하세요.")
    if not cmd[0] or cmd[0][0] in "-@" or Path(cmd[0]).name in {"sudo", "tmibo"}:
        raise ValueError("일반 프로그램만 등록하세요. sudo는 터미널에서 직접 입력하세요.")


def read_config():
    try:
        d = json.loads(CONFIG.read_text())
    except FileNotFoundError:
        return {"mode": "open", "commands": {}}
    if isinstance(d, dict) and isinstance(d.get("mode"), str):
        d["mode"] = ALIASES.get(d["mode"], d["mode"])
    if not isinstance(d, dict) or d.get("mode") not in MODES or not isinstance(d.get("commands"), dict):
        raise ValueError("저장된 설정을 읽을 수 없습니다. tmibo --reset으로 초기화하세요.")
    for name, cmd in d["commands"].items():
        check_alias(name, cmd)
    return d


def write_config(d):
    CONFIG.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=CONFIG.parent, delete=False) as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(f.name, CONFIG)


def lease():
    try:
        data = json.loads(CONFIG.with_name("station.json").read_text())
        if isinstance(data, dict) and 0 < float(data["until"]) - time.monotonic() <= 12:
            return data
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return {}


def effective_mode(cfg):
    if cfg["mode"] == "open" and lease().get("guided"):
        return "guided"
    return cfg["mode"]


def no_sudo():
    return lease().get("limited") or effective_mode(read_config()) not in ("open", "guided")


def password_path():
    return CONFIG.with_name("password.scrypt")


def secret(prompt):
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            return getpass.getpass(prompt)
        except (getpass.GetPassWarning, EOFError):
            raise ValueError("비밀번호 입력을 취소했습니다.") from None


def digest(value, salt):
    return hashlib.scrypt(value.encode(), salt=salt, n=32768, r=8, p=3,
                          maxmem=64*1024*1024, dklen=32)


def authenticate(change=False):
    if not sys.stdin.isatty():
        raise ValueError("인증에는 대화형 터미널이 필요합니다.")
    path = password_path()
    try:
        record = path.read_bytes()
    except FileNotFoundError:
        record = None
    if record is not None:
        if len(record) != 48:
            raise ValueError("tmibo 인증 파일이 손상되었습니다.")
        current = secret("tmibo 전용 비밀번호 입력  ")
        if not hmac.compare_digest(digest(current, record[:16]), record[16:]):
            raise ValueError("tmibo 비밀번호가 맞지 않습니다.")
        if not change:
            return
    print("Linux 로그인 암호와 다른 tmibo 전용 비밀번호를 정하세요. (8자 이상)", flush=True)
    new = secret("새 tmibo 비밀번호  ")
    if len(new.strip()) < 8 or new == "beryllium":
        raise ValueError("8자 이상으로 설정하고 라이브 계정의 초기 암호는 피하세요.")
    if record is not None and new == current:
        raise ValueError("기존 tmibo 비밀번호와 다르게 설정하세요.")
    if new != secret("한 번 더 입력  "):
        raise ValueError("두 비밀번호가 일치하지 않습니다.")
    salt = secrets.token_bytes(16)
    encoded = salt + digest(new, salt)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(encoded)
    try:
        if record is None:
            os.link(f.name, path)
        else:
            if path.read_bytes() != record:
                raise ValueError("다른 창에서 암호가 변경되었습니다. 다시 시도하세요.")
            os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)
    print("tmibo 전용 비밀번호를 설정했습니다.", flush=True)


def execute(argv):
    if argv and Path(argv[0]).name == "sudo" and no_sudo():
        raise ValueError("현재 프로필에서 tmibo sudo를 사용할 수 없습니다.")
    if argv and argv[0] in ("sudo", "/usr/bin/sudo", "/bin/sudo"):
        if len(argv) < 2 or not argv[1] or argv[1].startswith("-"):
            raise ValueError("tmibo sudo 명령 [인수...] 형식으로 입력하세요.")
        if not sys.stdin.isatty():
            raise ValueError("관리자 인증에는 대화형 터미널이 필요합니다.")
        authenticate()
        print("이제 sudo에 Linux 계정 암호를 입력하세요.", flush=True)
        # -k with a command ignores cached credentials and does not refresh them.
        status = subprocess.call(["/usr/bin/sudo", "-k", "--", *argv[1:]])
        if (status == 0 and sys.stdout.isatty() and len(argv) >= 3
                and argv[1] in ("apt", "apt-get", "/usr/bin/apt", "/usr/bin/apt-get")
                and argv[2] in ("update", "upgrade", "full-upgrade", "dist-upgrade")
                and not any(a in ("--simulate", "-s", "--dry-run", "--no-act", "--just-print",
                                  "--download-only", "-d", "--help", "-h") for a in argv[3:])):
            return subprocess.call(["/usr/local/bin/beryllium-update", "--finish-only"])
        return status
    authenticate()
    if not argv:
        return subprocess.call(["/bin/bash", "-i"], env=dict(os.environ, TMIBO_BORROWED="1"))
    return subprocess.call(argv)


def guided():
    import readline  # line editing, without writing history to disk
    print("tmibo 모드  ·  tmibo 명령을 입력하세요. 도움말은 help, 종료는 exit입니다.")
    while True:
        try:
            line = input("tmibo › ").strip()
            if line in ("exit", "quit"):
                return 0
            if line in ("help", "?"):
                print(HELP)
            elif line:
                args = shlex.split(line)
                if not args or args[0] != "tmibo":
                    print("명령 앞에 tmibo를 붙이세요. 예) tmibo glowy-surfer")
                elif args[1:] == ["--guided"]:
                    print("이미 tmibo 모드입니다.")
                else:
                    main(args[1:])
                    if effective_mode(read_config()) == "open":
                        os.execl("/bin/bash", "bash", "-i")
        except EOFError:
            return 0
        except KeyboardInterrupt:
            print()
        except (ValueError, OSError) as exc:
            print("tmibo ·", exc, file=sys.stderr)


def main(args):
    if args in (["--help"], ["-h"]):
        print(HELP)
        return 0
    if args == ["--version"]:
        print(VERSION)
        return 0
    if (args in (["--passwd"], ["--reset"]) or args[:1] == ["--mode"]) and lease().get("guided"):
        raise ValueError("Orbit 스테이션에서 모드가 고정되어 있습니다.")
    if args == ["--passwd"]:
        if effective_mode(read_config()) != "open":
            raise ValueError("일반 모드에서만 비밀번호를 변경할 수 있습니다.")
        authenticate(change=True)
        return 0
    if args == ["--settings"]:
        return subprocess.call([SETTINGS, "--tmibo"])
    if args == ["--reset"]:
        authenticate()
        CONFIG.unlink(missing_ok=True)
        print("tmibo 설정을 초기화했습니다.")
        return 0
    if args == ["--guided"]:
        return guided()
    d = read_config()
    if args[:1] == ["--glowy"]:
        if len(args) not in (4,5) or not set(args[1:]) <= {"0","1"}:
            raise ValueError("초로미 설정을 확인하세요.")
        if effective_mode(d)!="open":
            raise ValueError("초로미 설정은 일반 모드에서만 변경할 수 있습니다.")
        authenticate()
        d = read_config()
        if effective_mode(d)!="open":
            raise ValueError("인증 도중 모드가 바뀌었습니다.")
        keys = ("kids_youtube","kids_ai","teen_block_ai","block_downloads")
        d.setdefault("glowy",{}).update({k:v=="1" for k,v in zip(keys,args[1:])})
        write_config(d)
        return 0
    commands = d["commands"]
    if args == ["--status"]:
        print(f'tmibo {VERSION} · {MODES[effective_mode(d)]}')
        for key, argv in sorted(commands.items()):
            print(f"  @{key}   {shlex.join(argv)}")
        return 0
    if args == ["--is-guided"]:
        return int(effective_mode(d) == "open")
    if args[:1] == ["--mode"] and len(args)==2:
        args = ["--mode", ALIASES.get(args[1],args[1])]
    if args[:1] == ["--mode"] and len(args) == 2 and args[1] in MODES:
        authenticate()
        d["mode"] = args[1]
        write_config(d)
        print(f"새 터미널부터 {MODES[args[1]]}를 사용합니다.")
        return 0
    if args[:1] == ["--add"] and len(args) > 2:
        check_alias(args[1], args[2:])
        commands[args[1]] = args[2:]
        write_config(d)
        return 0
    if args[:1] == ["--remove"] and len(args) == 2 and args[1] in commands:
        del commands[args[1]]
        write_config(d)
        return 0
    if args and args[0].startswith("@"):
        key = args[0][1:]
        if key not in commands:
            raise ValueError("등록되지 않은 명령입니다. tmibo --status로 확인하세요.")
        args = commands[key] + args[1:]
    if args and (not args[0] or args[0].startswith("-")):
        raise ValueError("형식을 확인하세요. tmibo --help로 사용법을 볼 수 있습니다.")
    return execute(args)


def cli():
    try:
        code = main(sys.argv[1:])
        return code if code >= 0 else 128 - code
    except (OSError, ValueError) as exc:
        print("tmibo ·", exc, file=sys.stderr)
        return 127 if isinstance(exc, FileNotFoundError) else 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(cli())
