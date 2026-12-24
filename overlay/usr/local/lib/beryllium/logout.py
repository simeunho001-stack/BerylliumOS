"""BerylliumOS Orbit Wave session chooser."""
import getpass
from center import LIVE, ASSETS, Gdk, Gtk, add, box, button, icon, label
import subprocess


def choose(action, title, note):
    message.set_text(note)
    confirm.set_label(title)
    confirm.set_name("danger" if action == "--halt" else "primary")
    confirm.set_sensitive(True)
    confirm.action = action
    for key, b in options.items():
        b.set_name("selected" if key == action else "app")


def finish(b):
    result = subprocess.run(["/usr/bin/xfce4-session-logout", b.action, "--fast"])
    if result.returncode == 0:
        win.destroy()
    else:
        message.set_text("작업이 취소되었거나 실행되지 않았습니다.")


win = Gtk.Window(title="베릴륨OS  ·  전원 및 로그아웃")
win.set_name("be")
win.set_position(Gtk.WindowPosition.CENTER)
win.set_resizable(False)
win.set_keep_above(True)
win.set_icon_from_file(str(ASSETS / "be.svg"))
css = Gtk.CssProvider()
css.load_from_path(str(ASSETS / "center.css"))
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
root = box(True, 16)
root.set_border_width(20)
root.set_size_request(548, -1)
win.add(root)
hero = add(root, box(False, 16, "intro"))
add(hero, icon("be", 64))
col = add(hero, box(True, 4))
label(col, "전원 및 로그아웃", "headline")
label(col, getpass.getuser()+"   ·   베릴륨OS 1.0 Unstable")
row = add(root, box(False, 12))
row.set_homogeneous(True)
options = {}
for key, title, glyph, note in [
    ("--logout", "로그아웃", "orbit-user", "열린 앱을 닫고 로그인 화면으로 돌아갑니다."),
    ("--reboot", "재부팅 복원" if LIVE else "다시 시작", "orbit-back", "ISO 기본 상태로 복원합니다. 저장하지 않은 작업은 사라집니다." if LIVE else "진행 중인 작업을 저장하세요."),
    ("--halt", "전원 끄기", "orbit-power", "전원을 끄면 라이브 세션의 파일과 설정이 사라집니다." if LIVE else "진행 중인 작업을 저장하세요."),
]:
    b = add(row, Gtk.Button())
    b.set_name("app")
    content = box(True, 9)
    add(content, icon(glyph, 34))
    caption = label(content, title, "lead")
    caption.set_xalign(0.5)
    b.add(content)
    b.get_accessible().set_name(title)
    b.connect("clicked", lambda _, k=key, t=title, n=note: choose(k,t,n))
    options[key] = b
message = label(root, "작업을 저장한 뒤 원하는 동작을 선택하세요.", "note")
bottom = add(root, box())
button(bottom, "기타 옵션", lambda: (subprocess.Popen(["/usr/bin/xfce4-session-logout"]), win.destroy()))
add(bottom, box(), True)
cancel = button(bottom, "취소", win.destroy, "standard")
confirm = add(bottom, Gtk.Button(label="확인"))
confirm.set_sensitive(False)
confirm.connect("clicked", finish)
win.connect("key-press-event", lambda w,e: w.destroy() if e.keyval == Gdk.KEY_Escape else False)
win.connect("destroy", lambda *_: Gtk.main_quit())
win.show_all()
cancel.grab_focus()
Gtk.main()
