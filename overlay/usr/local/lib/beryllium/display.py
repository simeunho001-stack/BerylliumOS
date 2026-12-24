"""Adapt the installed Orbit Wave panels and backdrop to the live X11 display."""
from pathlib import Path
import subprocess as sp
import json
import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk

home = Path.home()
folder = home / ".local/share/orbit-wave"
screen = Gdk.Screen.get_default()
if not screen or not (folder / "layout-v2").is_file():
    raise SystemExit(0)


def setprop(channel, prop, typ, value):
    sp.run(["xfconf-query", "-c", channel, "-p", prop, "-n", "-t", typ, "-s", str(value)], check=True)


def panel(prop, value):
    setprop("xfce4-panel", prop, "string", value)


backup = folder / "previous.json"
initial = not backup.exists()
if initial:
    old = [
        ["xsettings", "/Net/ThemeName", "string", "Adwaita"],
        ["xsettings", "/Net/IconThemeName", "string", "Adwaita"],
        ["xfwm4", "/general/theme", "string", "Default"],
        ["xfce4-desktop", "/desktop-icons/style", "int", 2],
        ["xfce4-panel", "/panels/dark-mode", "bool", "true"],
        ["xfce4-panel", "/panels", "int", [1, 2]],
    ]
    for i in range(screen.get_n_monitors()):
        name = screen.get_monitor_plug_name(i) or str(i)
        prefix = f"/backdrop/screen0/monitor{name}/workspace0/"
        for key, kind, value in [("last-image", "string", folder / "Orbit.png"),
                                 ("image-style", "int", 3), ("backdrop-cycle-enable", "bool", "false")]:
            old.append(["xfce4-desktop", prefix + key, kind, None])
            setprop("xfce4-desktop", prefix + key, kind, value)
    r = screen.get_monitor_geometry(0)
    panel("/panels/panel-81/position", f"p=10;x={r.x+r.width//2};y={r.y+r.height-1}")
    panel("/panels/panel-82/position", f"p=0;x={r.x+r.width-93};y={r.y+36}")
    if r.width < 1050:
        for key in ("digital-time-format", "digital-format"):
            panel("/plugins/plugin-817/" + key, '<span font="Noto Sans CJK KR Medium 12">  %H:%M </span>')
    backup.write_text(json.dumps(old, ensure_ascii=False, indent=2))
    state = home / ".local/state/orbit-wave"
    state.mkdir(parents=True, exist_ok=True)
    (state / "original.json").write_bytes(backup.read_bytes())
