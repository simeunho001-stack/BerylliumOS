#!/usr/bin/python3
"""BerylliumOS welcome screen and tmibo preferences."""
import shlex
LIVE = "boot=live" in open("/proc/cmdline").read().split()
import subprocess
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango
import tmibo, glowy_policy

ASSETS = Path(__file__).resolve().parents[2] / "share/beryllium"
PYZ = str(ASSETS / "Orbit-Wave-3.4.pyz")
TERMINAL = ["/usr/bin/xfce4-terminal", "--disable-server"]


def box(vertical=False, spacing=8, name=None):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=spacing)
    if name:
        b.set_name(name)
    return b


def add(parent, child, expand=False):
    parent.pack_start(child, expand, True, 0)
    return child


def label(parent, text, name=None, expand=False):
    l = Gtk.Label(label=text, xalign=0)
    if name:
        l.set_name(name)
    return add(parent, l, expand)


def icon(name, size):
    path = ASSETS / ("be.svg" if name == "be" else "icons/" + name + ".svg")
    if not path.exists():
        theme = {"orbit-shell":"utilities-terminal","orbit-browser":"web-browser","orbit-terminal":"utilities-terminal",
                 "orbit-user":"system-log-out","orbit-power":"system-shutdown","orbit-gear":"preferences-system",
                 "orbit-back":"view-refresh","orbit-download":"system-software-update","orbit-left":"go-previous","orbit-right":"go-next"}
        image = Gtk.Image.new_from_icon_name(theme.get(name,name),Gtk.IconSize.BUTTON)
        image.set_pixel_size(size)
        return image
    return Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), size, size, True))


def button(parent, title, action, style="flat", image=None):
    b = Gtk.Button()
    b.set_name(style)
    if image:
        row = box(False, 9)
        row.set_halign(Gtk.Align.CENTER)
        add(row, icon(image, 36 if style == "app" else 20))
        label(row, title)
        b.add(row)
    else:
        b.set_label(title)
    b.get_accessible().set_name(title)
    b.connect("clicked", lambda _: action())
    return add(parent, b)


class Center(Gtk.Window):
    def __init__(self, page):
        super().__init__(title="베릴륨OS")
        self.set_name("be")
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_from_file(str(ASSETS / "be.svg"))
        css = Gtk.CssProvider()
        css.load_from_path(str(ASSETS / "center.css"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.connect("destroy", lambda *_: Gtk.main_quit())
        self.connect("key-press-event", self.key)
        self.page = None
        self.show_page(page)

    def key(self, _win, event):
        if event.keyval == Gdk.KEY_Escape:
            if self.page == "home":
                self.destroy()
            else:
                self.show_page("home")
            return True
        return False

    def show_page(self, page):
        self.page = page
        if self.get_child():
            self.remove(self.get_child())
        self.content = box(True, 14)
        self.content.set_margin_start(21)
        self.content.set_margin_end(21)
        self.content.set_margin_top(20)
        self.content.set_margin_bottom(16)
        self.content.set_size_request(552, -1)
        self.add(self.content)
        try:
            self.cfg = tmibo.read_config()
        except (OSError, ValueError):
            self.cfg = None
        self.mode = tmibo.effective_mode(self.cfg) if self.cfg else None
        if page == "home":
            self.home()
        elif page == "glowy":
            self.glowy_settings()
        elif page == "tmibo":
            self.settings()
        else:
            self.commands()
        self.show_all()

    def alert(self, title, text, ask=False):
        dlg = Gtk.MessageDialog(transient_for=self, modal=True, text=title,
            message_type=Gtk.MessageType.QUESTION if ask else Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK_CANCEL if ask else Gtk.ButtonsType.CLOSE)
        dlg.format_secondary_text(text)
        result = dlg.run()
        dlg.destroy()
        return result == Gtk.ResponseType.OK

    def launch(self, argv, reload=False, close=False):
        try:
            p = subprocess.Popen(argv, start_new_session=True)
        except OSError as e:
            self.alert("실행할 수 없습니다", str(e))
            return
        if close:
            self.destroy()
        elif reload:
            self.content.set_sensitive(False)
            def poll():
                if p.poll() is None:
                    return True
                self.show_page(self.page)
                self.present()
                if p.returncode:
                    self.alert("설정을 적용하지 못했습니다", "인증이 취소되었거나 작업이 끝나지 않았습니다.")
                return False
            GLib.timeout_add(200, poll)

    def home(self):
        self.set_title("베릴륨OS 시작하기")
        hero = add(self.content, box(False, 14, "intro"))
        add(hero, icon("be", 75))
        desc = add(hero, box(True, 3))
        title = add(desc, box(False, 11))
        label(title, "베릴륨OS", "title")
        pill = label(title, "1.0 Unstable", "pill")
        pill.set_valign(Gtk.Align.CENTER)
        label(desc, "Debian 13 Trixie   ·   XFCE 4.20" + ("   ·   Orbit Wave 3.4" if Path(PYZ).exists() else ""))
        quick = add(self.content, box(False, 11))
        quick.set_homogeneous(True)
        for title, image, argv in [
            ("터미널", "orbit-shell", TERMINAL),
            ("초로미 서퍼", "orbit-browser", ["/usr/local/bin/glowy-surfer"]),
            ("내 파일", "folder", ["/usr/bin/thunar"]),
        ]:
            button(quick, title, lambda a=argv: self.launch(a, close=True), "app", image)
        line = add(self.content, box(False, 12, "surface"))
        add(line, icon("orbit-terminal", 27))
        desc = add(line, box(True, 4), True)
        label(desc, tmibo.MODES.get(self.mode, "tmibo 설정 확인 필요"), "lead")
        label(desc, "명령 앞에 tmibo를 붙여 실행하세요." if self.mode != "open" else "일반 터미널을 바로 열 수 있습니다.", "sub")
        button(line, "tmibo 설정", lambda: self.show_page("tmibo"), "primary")
        button(self.content, "Orbit 스테이션   ·   팀 보드, 퀴즈, 설문과 기기 관리", lambda: self.launch(["/usr/local/bin/orbit-station"]), "standard")
        notes = add(self.content, box(True, 4))
        if not LIVE:
            label(notes, "설치형  ·  파일과 설정은 재시작해도 유지됩니다.", "note")
            label(notes, "기관용 선택 프로필  ·  계정의 나이로 자동 적용하지 않습니다.", "note")
        else:
            label(notes, "재부팅 복원 켜짐  ·  재시작하면 ISO 초기 상태로 돌아갑니다.", "note")
            label(notes, "Linux 초기 암호는 beryllium입니다. tmibo 암호는 따로 설정합니다.", "note")
        row = add(self.content, box(False, 4))
        if Path(PYZ).exists():
            button(row, "Orbit Wave 복구", lambda: self.launch(["/usr/bin/python3", PYZ]), image="orbit-back")
        button(row, "XFCE 설정", lambda: self.launch(["/usr/bin/xfce4-settings-manager"]), image="orbit-gear")
        button(row, "업데이트", lambda: self.launch(
            [*TERMINAL, "--hold", "--title=베릴륨OS 업데이트", "-x", "/usr/local/bin/beryllium-update"]),
            image="orbit-download")
        add(row, box(), True)
        button(row, "닫기", self.destroy, "standard")

    def header(self, title, back):
        self.set_title(title + "  ·  베릴륨OS")
        row = add(self.content, box(False, 10))
        button(row, "뒤로", lambda: self.show_page(back), image="orbit-left")
        label(row, title, "headline", True)

    def change(self, args):
        self.launch([*TERMINAL, "--title=tmibo 인증", "-x", "/usr/local/bin/tmibo", *args], reload=True)

    def reset(self):
        if self.alert("tmibo 설정을 초기화할까요?", "사용자 명령을 모두 지우고 일반 모드로 돌아갑니다. tmibo 전용 암호는 유지됩니다.", True):
            self.change(["--reset"])

    def settings(self):
        self.header("tmibo 설정", "home")
        card = add(self.content, box(True, 9, "surface"))
        row = add(card, box(False, 8))
        label(row, "tmibo 모드", "lead", True)
        modes = add(row, Gtk.ComboBoxText())
        for key, title in tmibo.MODES.items():
            modes.append(key, title)
        modes.set_active_id(self.mode or "open")
        locked = bool(tmibo.lease().get("guided"))
        modes.set_sensitive(self.cfg is not None and not locked)
        modes.connect("changed", lambda widget: self.change(["--mode", widget.get_active_id()]))
        label(card, "스테이션에서 모드 고정 중" if locked else "일반 이외의 모드는 새 Bash 창에서 tmibo 접두어를 사용합니다.", "sub")
        label(card, "kids와 teen은 tmibo sudo도 제한합니다. 초로미 서퍼에는 사이트 제한이 적용됩니다.", "sub")
        add(card, Gtk.Separator()).set_name("line")
        row = add(card, box())
        label(row, "tmibo 전용 비밀번호", "lead", True)
        button(row, "변경" if tmibo.password_path().is_file() else "처음 설정", lambda: self.change(["--passwd"])).set_sensitive(self.mode == "open")
        add(card, Gtk.Separator()).set_name("line")
        row = add(card, box())
        label(row, "사용자 명령", "lead", True)
        if self.cfg:
            button(row, f'{len(self.cfg["commands"])}개 관리', lambda: self.show_page("commands"), image="orbit-right")
        else:
            label(row, "설정 초기화 필요", "sub")
        info = add(self.content, box(True, 5))
        button(info, "초로미 서퍼  ·  사이트 제한 설정", lambda:self.show_page("glowy"),"standard")
        label(info, "tmibo sudo apt update   ·   tmibo 인증 후 Linux 암호로 승인합니다.", "note")
        label(info, "tmibo   ·   인증 후 Bash를 엽니다. exit로 돌아옵니다.", "note")
        row = add(self.content, box())
        button(row, "설정 초기화", self.reset)
        add(row, box(), True)
        button(row, "터미널 열기", lambda: self.launch(TERMINAL), "primary")

    def glowy_settings(self):
        self.header("초로미 서퍼  ·  사이트 제한","tmibo")
        allowed = self.mode == "open"
        card = add(self.content,box(True,12,"surface"))
        label(card,"tmibo-kids   ·   16 이하 · 선택 적용","lead")
        label(card,"등록된 SNS와 커뮤니티 사이트는 항상 제한합니다.","sub")
        prefs = glowy_policy.preferences(self.cfg or {})
        toggles = []
        for key,title in [("kids_youtube","YouTube 허용"),("kids_ai","AI 사이트 허용"),
                          ("teen_block_ai","AI 사이트 제한"),("block_downloads","파일 다운로드 제한")]:
            if key=="block_downloads":
                add(card,Gtk.Separator())
                label(card,"non-tmibo · tmibo","lead")
            if key=="teen_block_ai":
                add(card,Gtk.Separator())
                label(card,"tmibo-teen   ·   13~19 · 선택 적용","lead")
            row = add(card,box())
            label(row,title,None,True)
            toggle = add(row,Gtk.Switch())
            toggle.set_active(prefs[key])
            toggle.set_sensitive(allowed)
            toggle.get_accessible().set_name(key)
            toggles.append(toggle)
        label(self.content,"일반 모드에서 tmibo 전용 암호로 인증한 뒤 저장할 수 있습니다.","note")
        label(self.content,"적용 중인 제한이 달라지면 열려 있는 탭이 초기화됩니다.","note")
        button(self.content,"인증 후 저장",lambda:self.change(["--glowy"]+
               [str(int(t.get_active())) for t in toggles]),"primary").set_sensitive(allowed)

    def commands(self):
        self.header("사용자 명령", "tmibo")
        if not self.cfg:
            label(self.content, "설정을 읽을 수 없습니다. tmibo 설정에서 초기화하세요.")
            return
        label(self.content, "예를 들어 ‘웹’에 glowy-surfer를 등록하면 tmibo @웹으로 열 수 있습니다.", "sub")
        fields = add(self.content, box())
        name = add(fields, Gtk.Entry(placeholder_text="이름", width_chars=10, max_length=32))
        cmd = add(fields, Gtk.Entry(placeholder_text="프로그램과 인수", width_chars=20), True)
        def save():
            try:
                alias, argv = name.get_text().strip(), shlex.split(cmd.get_text())
                tmibo.check_alias(alias, argv)
                if alias in self.cfg["commands"] and not self.alert("명령을 바꿀까요?", "@" + alias, True):
                    return
                tmibo.main(["--add", alias, *argv])
                self.show_page("commands")
            except (OSError, ValueError) as e:
                self.alert("저장할 수 없습니다", str(e))
        cmd.connect("activate", lambda _: save())
        button(fields, "저장", save, "primary")
        scroll = add(self.content, Gtk.ScrolledWindow())
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_size_request(-1, 192)
        items = box(True, 4, "surface")
        scroll.add(items)
        def remove(alias):
            if self.alert("명령을 삭제할까요?", "@" + alias, True):
                tmibo.main(["--remove", alias])
                self.show_page("commands")
        for alias, argv in sorted(self.cfg["commands"].items()):
            row = add(items, box())
            for s, role in [("@" + alias, "lead"), (shlex.join(argv), "sub")]:
                text = label(row, s, role, True)
                text.set_max_width_chars(17 if role == "lead" else 24)
                text.set_ellipsize(Pango.EllipsizeMode.END)
                text.set_tooltip_text(s)
            button(row, "삭제", lambda a=alias: remove(a))
        if not self.cfg["commands"]:
            label(items, "저장한 명령이 없습니다.", "sub")
        label(self.content, "파이프와 리디렉션은 해석하지 않습니다. 비밀번호는 저장하지 마세요.", "sub")


if __name__ == "__main__":
    Center("tmibo" if "--tmibo" in sys.argv else "home")
    Gtk.main()
