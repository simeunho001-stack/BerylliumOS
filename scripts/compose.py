#!/usr/bin/python3
"""Stream a Debian tar archive into sqfstar, preserving ownership without root."""
from pathlib import Path, PurePosixPath
import io
import shutil
import sys
import time
build_time = int(time.time())
import tarfile
import zipfile

base = Path(__file__).resolve().parent.parent
outdir = Path(sys.argv[1])
home = "home/beryllium"
shared = "usr/local/share/beryllium"
extra = {}
boot = {}
seen = set()
sessions = []


def overlay(path, data, mode=0o644):
    extra[path] = (data, mode)


def copy_skeleton(path, data, mode=0o644):
    overlay("etc/skel/" + path, data, mode)
    overlay(home + "/" + path, data, mode)


for f in (base / "overlay").rglob("*"):
    if f.is_dir() or "__pycache__" in f.parts:
        continue
    name = f.relative_to(base / "overlay").as_posix()
    mode = 0o755 if f.stat().st_mode & 0o111 else 0o644
    if name.startswith("etc/skel/"):
        copy_skeleton(name[9:], f.read_bytes(), mode)
    else:
        overlay(name, f.read_bytes(), mode)

pyz = base / "assets/Orbit-Wave-3.4.pyz"
overlay(f"{shared}/{pyz.name}", pyz.read_bytes())
with zipfile.ZipFile(pyz) as bundle:
    for prefix, target in [("icons/", ".icons/Orbit-Wave/"), ("theme/", ".themes/Orbit-Wave/"),
                           ("desktop/", ".local/share/orbit-wave/")]:
        for f in bundle.infolist():
            if f.is_dir() or not f.filename.startswith(prefix):
                continue
            if ".." in PurePosixPath(f.filename).parts:
                raise ValueError("Unsafe Orbit Wave entry")
            copy_skeleton(target + f.filename[len(prefix):], bundle.read(f))
        copy_skeleton(target + ".orbit-wave-installed", b"")
    copy_skeleton(".local/share/orbit-wave/layout-v2", b'{"tasklist":819,"systray":820}')
    overlay(f"{shared}/Orbit.png", bundle.read("desktop/Orbit.png"))
    for icon in ("orbit-terminal", "orbit-shell", "orbit-browser", "folder", "orbit-back", "orbit-left",
                 "orbit-gear", "orbit-right", "orbit-download", "orbit-power", "orbit-user"):
        overlay(f"{shared}/icons/{icon}.svg", bundle.read(f"icons/scalable/{icon}.svg"))

if "--desktop" in sys.argv:
    # Use the exact same Orbit assets in the installed system and live ISO.
    for name,(data,mode) in extra.items():
        if name.startswith("home/") or name in {"etc/motd","etc/issue"}:
            continue
        if name=="etc/os-release":
            name="usr/lib/beryllium/os-release"
        if name=="etc/lightdm/lightdm-gtk-greeter.conf":
            name="etc/lightdm/lightdm-gtk-greeter.conf.d/90-beryllium.conf"
        if name.endswith("/heading.svg"):
            data=data.replace("라이브 계정의 초기 암호는 beryllium입니다.".encode(),"설치할 때 만든 계정으로 로그인하세요.".encode())
        path=outdir/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
    sys.exit(0)

# Live sessions have no installed desktop package to register the signed archive.
overlay("etc/apt/sources.list.d/beryllium.list", (base/"overlay/usr/share/beryllium-archive.list").read_bytes())

with tarfile.open(fileobj=sys.stdin.buffer, mode="r|", bufsize=1024**2) as src, \
     tarfile.open(fileobj=sys.stdout.buffer, mode="w|", bufsize=1024**2) as dest:
    for f in src:
        key = f.name.removeprefix("./")
        if key in ("", ".") or key in extra:
            continue
        if key.startswith("/") or ".." in PurePosixPath(key).parts:
            raise ValueError(key)
        if key.startswith(("var/cache/apt/archives/", "var/lib/apt/lists/", "tmp/", "run/", "var/tmp/",
                           "root/", "var/log/apt/", "var/log/installer/", "debootstrap/", "dev/")):
            if key == "root/package-list":
                (outdir / "filesystem.packages").write_bytes(src.extractfile(f).read())
            continue
        if key in {"etc/skel/.bashrc", home + "/.bashrc"}:
            overlay(key, src.extractfile(f).read() + (base / "assets/bashrc.inc").read_bytes())
            continue
        if key in ("usr/share/xsessions/lightdm-xsession.desktop", "usr/share/wayland-sessions/xfce-wayland.desktop", "var/log/bootstrap.log"):
            continue
        if key.startswith(("usr/share/xsessions/", "usr/share/wayland-sessions/")) and key.endswith(".desktop"):
            sessions.append(key)
        if key.startswith(("boot/vmlinuz-", "boot/initrd.img-")) and f.isfile():
            name = "vmlinuz" if key.startswith("boot/vmlinuz-") else "initrd.img"
            boot[name] = key.split("-", 1)[1]
            with (outdir / name).open("wb") as out:
                shutil.copyfileobj(src.extractfile(f), out)
            continue
        if key in {"vmlinuz", "initrd.img", "vmlinuz.old", "initrd.img.old"} and f.issym():
            continue
        if key == "etc/passwd":
            raw = src.extractfile(f).read()
            assert b"beryllium:x:1000:1000:" in raw, "live account missing"
            overlay(key, raw)
            continue
        f.name = key
        if f.islnk():
            f.linkname = f.linkname.removeprefix("./")
        seen.add(key)
        dest.addfile(f, src.extractfile(f) if f.isfile() else None)

    def add(name, data=None, mode=0o755):
        if name in seen or name in ("", "."):
            return
        add(str(PurePosixPath(name).parent))
        record = tarfile.TarInfo(name)
        record.mode = mode
        record.mtime = build_time
        if name == home or name.startswith(home + "/"):
            record.uid = record.gid = 1000
        if data is None:
            record.type = tarfile.DIRTYPE
            dest.addfile(record)
        else:
            record.size = len(data)
            dest.addfile(record, io.BytesIO(data))
        seen.add(name)

    for key, (data, mode) in sorted(extra.items()):
        add(key, data, mode)
    assert home + "/.bashrc" in extra
    assert sessions == ["usr/share/xsessions/xfce.desktop"], sessions
    assert len(boot) == 2 and boot["vmlinuz"] == boot["initrd.img"], boot
    assert (outdir / "filesystem.packages").is_file()
    assert {"usr/bin/sudo", "usr/bin/bwrap", "usr/lib/x86_64-linux-gnu/girepository-1.0/WebKit2-4.1.typelib", "usr/bin/xfce4-terminal", "usr/bin/xfconf-query",
            "usr/bin/xfdesktop", "usr/bin/xfce4-panel", "usr/bin/live-boot"} <= seen
    print(f"Debian {boot['vmlinuz']} | {len(seen)} files | XFCE only", file=sys.stderr)
