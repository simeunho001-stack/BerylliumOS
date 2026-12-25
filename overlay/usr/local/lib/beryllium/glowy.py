#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Glowy Surfer · an ephemeral, policy-aware WebKitGTK browser."""
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import quote_plus, urlsplit

import gi
gi.require_version("Gtk","3.0")
gi.require_version("Gdk","3.0")
gi.require_version("WebKit2","4.1")
from gi.repository import Gdk, GLib, Gtk, Pango, WebKit2 as Web
import glowy_policy as policy

ICON = str(Path(__file__).with_name("glowy.svg"))
STYLE = b"""
#surfer {background:#f2f6ff;color:#152c58;font:14px "Noto Sans CJK KR",sans-serif;}
#surfer label {color:inherit;}
#surfer notebook, #surfer header {background:#e1eaff;border:none;box-shadow:none;}
#surfer tab {padding:3px 8px;margin:5px 3px 0;border-radius:10px 10px 0 0;box-shadow:none;}
#surfer tab:checked {background:#fff;color:#224bd0;}
#surfer button {padding:6px 11px;border:1px solid transparent;border-radius:10px;background:transparent;color:#27457f;box-shadow:none;text-shadow:none;font-weight:600;}
#surfer button:hover {background:#d9e5ff;}
#surfer button:disabled {opacity:.35;}
#surfer entry {border:1px solid #cddcf6;border-radius:16px;padding:5px 14px;color:#193661;background:white;box-shadow:none;}
#surfer entry:focus {border:1px solid #4883fc;box-shadow:0 0 0 2px #d3e2ff;}
#surfer #bar {background:#fff;padding:7px;}
#surfer #hero {background:linear-gradient(152deg,#e3f3ff,#f7f9ff 42%,#ebecff);}
#surfer #title {font-size:32px;font-weight:900;letter-spacing:-1px;}
#surfer #info {font-size:13px;color:#4a6189;}
#surfer #badge {font-size:13px;background:#ebf2ff;color:#2557ba;border-radius:14px;padding:5px 11px;font-weight:bold;}
#surfer #go {border-radius:15px;background:#275be2;color:white;padding:8px 21px;}
#surfer #go:hover {background:#1546c5;}
#surfer #tile {background:#fff;border:1px solid #d5e2f8;border-radius:14px;padding:12px 18px;}
#surfer #tile:hover {background:#eef6ff;border-color:#7fa7ff;}
#surfer #search {padding:11px 19px;}
#surfer #close {padding:0;min-height:20px;min-width:22px;}
"""


def box(parent, vertical=False, gap=7, expand=False):
    w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=gap)
    parent.pack_start(w,expand,True,0)
    return w


def label(parent,text,style="info"):
    w = Gtk.Label(label=text)
    w.set_name(style)
    parent.pack_start(w,False,True,0)
    return w


def button(parent,text,action,style="",tip=None):
    w = Gtk.Button(label=text)
    w.set_name(style)
    if tip:
        w.set_tooltip_text(tip)
        w.get_accessible().set_name(tip)
    w.connect("clicked",lambda *_:action())
    parent.pack_start(w,False,True,0)
    return w


def destination(raw):
    text = raw.strip()
    if "://" in text:
        return text
    if not any(c.isspace() for c in text) and ("." in text or text.startswith(("localhost","["))):
        return "https://"+text
    return "https://html.duckduckgo.com/html/?q="+quote_plus(text)


class Tab(Gtk.Box):
    def __init__(self,app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.app = app
        self.view = None
        self.header = Gtk.Box(spacing=5)
        self.caption = label(self.header,"새 탭","caption")
        self.caption.set_width_chars(13)
        self.caption.set_ellipsize(Pango.EllipsizeMode.END)
        button(self.header,"×",lambda:app.close_tab(self),"close","탭 닫기")
        self.header.show_all()
        bar = box(self)
        bar.set_name("bar")
        self.back = button(bar,"←",lambda:self.view.go_back(),tip="뒤로")
        self.forward = button(bar,"→",lambda:self.view.go_forward(),tip="앞으로")
        self.refresh = button(bar,"↻",self.reload,tip="새로고침")
        button(bar,"홈",self.home)
        self.address = Gtk.Entry(placeholder_text="웹 주소 또는 검색어")
        bar.pack_start(self.address,True,True,0)
        self.address.connect("activate",self.submit)
        self.badge = label(bar,app.badge(),"badge")
        self.body = box(self,True,0,True)
        self.home()

    def clear(self):
        if self.view:
            view,self.view = self.view,None
            view.stop_loading()
        for w in self.body.get_children():
            w.destroy()
        for w in (self.back,self.forward,self.refresh):
            w.set_sensitive(False)
        self.address.set_progress_fraction(0)

    def home(self,message="",uri=""):
        self.clear()
        self.caption.set_text("접근 제한" if message else "새 탭")
        self.address.set_text(uri)
        area = box(self.body,True,0,True)
        area.set_name("hero")
        col = box(area,True,14,True)
        col.set_halign(Gtk.Align.CENTER)
        col.set_valign(Gtk.Align.CENTER)
        logo = Gtk.Image.new_from_file(ICON)
        logo.set_pixel_size(78)
        col.pack_start(logo,False,True,0)
        label(col,"사이트를 열 수 없습니다" if message else "초로미 서퍼","title")
        label(col,message or "GLOWY  SURFER     /     WebKitGTK     ·     1.0 Unstable")
        row = box(col,False,8)
        query = Gtk.Entry(placeholder_text="웹 주소 입력 또는 DuckDuckGo 검색",width_chars=37)
        query.set_name("search")
        row.pack_start(query,True,True,0)
        query.connect("activate",self.submit)
        button(row,"이동",lambda:self.submit(query),"go")
        links = box(col,False,9)
        links.set_halign(Gtk.Align.CENTER)
        for name,url in (("위키백과","https://ko.wikipedia.org/"),("국립중앙도서관","https://www.nl.go.kr/"),("Debian","https://www.debian.org/")):
            button(links,name,lambda u=url:self.open(u),"tile")
        groups = " · ".join(k for k,_ in self.app.current.groups)
        label(col,"제한 중    "+groups if groups else "이 창을 닫으면 방문 기록과 쿠키가 사라집니다.")
        self.show_all()

    def submit(self,entry):
        if entry.get_text().strip():
            self.open(destination(entry.get_text()))

    def open(self,uri):
        if not self.app.ready or self.app.current.disabled:
            return
        reason = self.app.current.reason(uri)
        if reason:
            self.home(reason,uri)
            return
        if not self.view:
            self.clear()
            v = self.view = Web.WebView.new_with_context(self.app.context)
            if self.app.filter:
                v.get_user_content_manager().add_filter(self.app.filter)
            v.get_settings().set_enable_developer_extras(False)
            v.connect("decide-policy",self.decide)
            v.connect("notify::uri",self.changed)
            v.connect("notify::title",self.changed)
            v.connect("notify::estimated-load-progress",self.changed)
            v.connect("load-changed",self.changed)
            v.connect("load-failed",self.failed)
            v.connect("context-menu",lambda *_:True)
            v.connect("permission-request",self.deny)
            v.connect("create",self.popup)
            self.body.pack_start(v,True,True,0)
            v.show()
        self.address.set_text(uri)
        self.view.load_uri(uri)
        self.view.grab_focus()

    def deny(self,view,request):
        request.deny()
        return True

    def popup(self,view,action):
        if action.is_user_gesture():
            GLib.idle_add(self.app.new_tab,action.get_request().get_uri())
        return None

    def decide(self,v,decision,kind):
        if kind==Web.PolicyDecisionType.RESPONSE:
            uri = decision.get_request().get_uri()
            if not self.app.ready or self.app.current.reason(uri):
                decision.ignore()
                return True
            if not decision.is_mime_type_supported():
                if decision.is_main_frame_main_resource() and self.app.current.can_download(uri):
                    decision.download()
                else:
                    decision.ignore()
                return True
            return False
        action = decision.get_navigation_action()
        uri = action.get_request().get_uri()
        # Save a page-generated file without navigating away from the editor.
        if uri and uri.startswith("blob:"):
            if (self.app.ready and v is self.view
                    and self.app.current.can_download(uri,v.get_uri())):
                decision.download()
            else:
                decision.ignore()
            return True
        # WebKit reports an unnamed iframe as a navigation, just like the main
        # page. An internal blank document makes no external request.
        if (uri == "about:blank" and kind == Web.PolicyDecisionType.NAVIGATION_ACTION
                and v is self.view and self.app.ready and not self.app.current.disabled):
            return False
        reason = self.app.current.reason(uri)
        if reason or not self.app.ready:
            decision.ignore()
            if v is self.view and action.get_frame_name() is None:
                GLib.idle_add(self.show_error,v,reason,uri)
            return True
        return False

    def show_error(self,v,message,uri):
        if v is self.view:
            self.home(message,uri)

    def failed(self,v,event,uri,error):
        if error.matches(Web.policy_error_quark(),Web.PolicyError.FRAME_LOAD_INTERRUPTED_BY_POLICY_CHANGE):
            return True
        if not error.matches(Web.network_error_quark(),Web.NetworkError.CANCELLED):
            GLib.idle_add(self.show_error,v,"네트워크 연결과 사이트 주소를 확인하세요.",uri)
        return True

    def changed(self,v,*args):
        if v is not self.view:
            return
        uri = v.get_uri() or ""
        if uri and not self.address.has_focus():
            self.address.set_text(uri)
        self.caption.set_text((v.get_title() or urlsplit(uri).hostname or "불러오는 중")[:90])
        self.back.set_sensitive(v.can_go_back())
        self.forward.set_sensitive(v.can_go_forward())
        self.refresh.set_sensitive(True)
        self.address.set_progress_fraction(v.get_estimated_load_progress() if v.is_loading() else 0)

    def reload(self):
        if self.view:
            self.view.reload()


class Surfer(Gtk.Window):
    def __init__(self,initial=""):
        super().__init__(title="초로미 서퍼  ·  Glowy Surfer")
        self.set_name("surfer")
        self.set_default_size(1060,720)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_from_file(ICON)
        css = Gtk.CssProvider()
        css.load_from_data(STYLE)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.connect("key-press-event",self.key)
        self.connect("destroy",self.dispose)
        self.temp = tempfile.TemporaryDirectory(prefix="glowy-")
        self.store = Web.UserContentFilterStore.new(self.temp.name)
        self.current = self.filter = self.context = None
        self.ready = False
        self.generation = 0
        self.transfers = set()
        self.chooser = None
        self.initial = initial
        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(self.root)
        self.tick = GLib.timeout_add(600,self.check)
        self.check()

    def dispose(self,*args):
        GLib.source_remove(self.tick)
        self.generation += 1
        self.ready = False
        self.cancel_downloads()
        self.temp.cleanup()
        if Gtk.main_level():
            Gtk.main_quit()

    def badge(self):
        mode = self.current.mode
        return {"open":"non-tmibo","guided":"tmibo"}.get(mode,"tmibo-"+mode)

    def screen(self,message):
        self.ready = False
        self.cancel_downloads()
        for w in self.root.get_children():
            w.destroy()
        self.context = self.filter = None
        col = box(self.root,True,15,True)
        col.set_valign(Gtk.Align.CENTER)
        col.pack_start(Gtk.Image.new_from_file(ICON),False,True,0)
        label(col,"초로미 서퍼","title")
        label(col,message)
        self.show_all()

    def check(self):
        try:
            new = policy.load()
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            new = policy.Policy("error",True,())
        if new==self.current:
            return True
        self.current = new
        self.generation += 1
        if new.disabled:
            self.initial = ""
            self.screen("프로필을 읽지 못했습니다. 설정을 확인하세요." if new.mode=="error" else new.reason(""))
        elif new.groups:
            self.screen("사이트 제한을 적용하고 있습니다.")
            rules = GLib.Bytes.new(json.dumps(new.rules()).encode())
            self.store.save("rules-"+str(self.generation),rules,None,self.compiled,self.generation)
        else:
            self.start()
        return True

    def compiled(self,store,result,generation):
        if generation!=self.generation:
            return
        try:
            self.start(store.save_finish(result))
        except GLib.Error:
            self.screen("사이트 필터를 준비하지 못해 탐색을 중지했습니다.")

    def start(self,content_filter=None):
        self.screen("준비 중")
        for w in self.root.get_children():
            w.destroy()
        self.filter = content_filter
        self.context = Web.WebContext.new_ephemeral()
        self.context.set_sandbox_enabled(True)
        self.context.connect("download-started",self.download_started)
        self.book = Gtk.Notebook()
        self.book.set_scrollable(True)
        self.root.pack_start(self.book,True,True,0)
        tools = Gtk.Box(spacing=4)
        button(tools,"＋",self.new_tab,tip="새 탭 (Ctrl+T)")
        button(tools,"정보",self.about)
        self.book.set_action_widget(tools,Gtk.PackType.END)
        tools.show_all()
        self.ready = True
        self.new_tab(self.initial)
        self.initial = ""
        self.show_all()

    def cancel_downloads(self):
        if self.chooser:
            self.chooser.response(Gtk.ResponseType.CANCEL)
        for download in tuple(self.transfers):
            download.cancel()
        self.transfers.clear()

    def allowed_transfer(self,download,uri):
        view = download.get_web_view()
        return self.current.can_download(uri,view.get_uri() if view else None)

    def download_started(self,context,download):
        if (not self.ready or context is not self.context or self.chooser
                or not self.allowed_transfer(download,download.get_request().get_uri())):
            download.cancel()
            return
        self.transfers.add(download)
        download.connect("finished",self.transfers.discard)
        download.connect("decide-destination",self.destination_dialog)

    def choose_file(self,name):
        dialog = self.chooser = Gtk.FileChooserDialog(
            title="다운로드 파일 저장", transient_for=self, modal=True,
            action=Gtk.FileChooserAction.SAVE)
        dialog.add_buttons("취소",Gtk.ResponseType.CANCEL,"저장",Gtk.ResponseType.ACCEPT)
        folder = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
        if folder and Path(folder).is_dir():
            dialog.set_current_folder(folder)
        dialog.set_do_overwrite_confirmation(False)
        safe = "".join(c for c in Path(name or "").name if c.isprintable()).lstrip(". ")
        dialog.set_current_name(safe or "download")
        try:
            while dialog.run()==Gtk.ResponseType.ACCEPT:
                filename = dialog.get_filename()
                if filename and not Path(filename).exists() and not Path(filename).is_symlink():
                    return filename
                dialog.set_title("같은 이름의 파일이 있습니다. 다른 이름을 선택하세요.")
        finally:
            self.chooser = None
            dialog.destroy()

    def destination_dialog(self,download,name):
        response = download.get_response()
        if not response or self.chooser or not self.allowed_transfer(download,response.get_uri()):
            download.cancel()
            return True
        filename = self.choose_file(name)
        if self.ready:
            self.check()
        if not filename or not self.ready or download not in self.transfers:
            download.cancel()
            return True
        target = Path(filename)
        if target.exists() or target.is_symlink() or not self.allowed_transfer(download,response.get_uri()):
            download.cancel()
            return True
        download.set_allow_overwrite(False)
        download.set_destination(target.as_uri())
        return True

    def about(self):
        d = Gtk.AboutDialog(transient_for=self,modal=True,program_name="초로미 서퍼",
                            version="1.0 Unstable",license=Path(__file__).with_name("LICENSE-Glowy.txt").read_text(),wrap_license=True,
                            comments="Glowy Surfer  ·  WebKitGTK\n사이트 제한은 등록된 도메인과 하위 도메인에 적용됩니다.\n프로필이나 차단 규칙이 바뀌면 열려 있는 탭이 초기화됩니다.")
        d.run()
        d.destroy()

    def new_tab(self,uri=""):
        if not self.ready:
            return
        tab = Tab(self)
        self.book.append_page(tab,tab.header)
        self.book.set_current_page(-1)
        if uri:
            tab.open(uri)
        else:
            tab.address.grab_focus()

    def close_tab(self,tab):
        if self.book.get_n_pages()==1:
            self.destroy()
        else:
            tab.destroy()

    def key(self,win,event):
        if not self.ready:
            return False
        tab = self.book.get_nth_page(self.book.get_current_page())
        key = Gdk.keyval_name(event.keyval)
        if key=="F5":
            tab.reload()
            return True
        if event.state & Gdk.ModifierType.CONTROL_MASK:
            if key=="l":
                tab.address.grab_focus()
                tab.address.select_region(0,-1)
            elif key=="t":
                self.new_tab()
            elif key=="w":
                self.close_tab(tab)
            elif key=="r":
                tab.reload()
            else:
                return False
            return True
        return False


if __name__=="__main__":
    GLib.set_application_name("초로미 서퍼")
    app = Surfer(sys.argv[1] if len(sys.argv)>1 else "")
    Gtk.main()
