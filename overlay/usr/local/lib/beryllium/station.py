"""Orbit Station GTK client and local administration."""
import base64, json, os, subprocess, threading, time, tempfile
from center import ASSETS, Gtk, Gdk, GdkPixbuf, GLib, add, box, label, button, icon
import room, tmibo, glowy_policy


def entry(parent, placeholder, length=240):
    return add(parent, Gtk.Entry(placeholder_text=placeholder, max_length=length), True)


def wrap(parent, text, style="sub"):
    widget = label(parent, text, style)
    widget.set_line_wrap(True)
    widget.set_line_wrap_mode(2)
    widget.set_max_width_chars(54)
    return widget


class Station(Gtk.Window):
    def __init__(self):
        super().__init__(title="Orbit 스테이션  ·  베릴륨OS")
        self.set_name("be")
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_from_file(str(ASSETS/"be.svg"))
        css = Gtk.CssProvider()
        css.load_from_path(str(ASSETS/"center.css"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.server = self.uid = self.last = self.curtain = None
        self.closed = self.busy = False
        self.approved = set()
        self.owner = os.urandom(12).hex()
        self.connect("destroy",self.close)
        root = box(True,12)
        root.set_border_width(18)
        root.set_size_request(650,-1)
        self.add(root)
        banner = add(root,box(False,15,"intro"))
        add(banner,icon("be",56))
        col = add(banner,box(True,3),True)
        label(col,"Orbit 스테이션","headline")
        self.status = label(col,"같은 네트워크에서 함께하는 팀 작업실")
        button(banner,"종료",self.destroy,"standard")
        self.body = add(root,box(True,10),True)
        self.note = wrap(root,"초대 코드는 팀원에게만 전달하세요. 방을 닫으면 게시물이 사라집니다.")
        host = add(self.body,box(True,10,"surface"))
        label(host,"01    관리자 서버 열기","lead")
        row = add(host,box())
        addr = entry(row,"이 PC의 내부망 IPv4")
        for ip in subprocess.run(["/usr/bin/hostname","-I"],capture_output=True,text=True).stdout.split()+["127.0.0.1"]:
            try:
                addr.set_text(room.local(ip))
                break
            except ValueError:
                continue
        button(row,"방 만들기",lambda:self.open_room(addr.get_text().strip()),"primary")
        label(host,"127.0.0.1은 이 PC에서만 접속할 수 있습니다.  ·  TCP 48220","sub")
        join = add(self.body,box(True,10,"surface"))
        label(join,"02    팀원으로 참여하기","lead")
        row = add(join,box())
        ip = entry(row,"관리자 IPv4",15)
        name = entry(row,"표시할 이름",16)
        row = add(join,box())
        code = entry(row,"관리자가 전달한 초대 코드",57)
        button(row,"참여하기",lambda:self.join(ip.get_text().strip(),code.get_text(),name.get_text()),"primary")
        wrap(join,"참여 중에는 관리자가 초로미 서퍼 사용과 사이트 접근을 제한할 수 있습니다. 제한 변경 시 탭이 초기화됩니다.")
        self.show_all()

    def open_room(self,addr):
        try:
            self.server = room.Server(addr)
        except (ValueError,OSError,subprocess.SubprocessError) as exc:
            self.note.set_text(str(exc))
            return
        self.addr = addr
        self.start()

    def join(self,ip,code,name):
        if self.busy:
            return
        self.addr,self.code,self.name = ip,code,name
        self.body.set_sensitive(False)
        self.submit(op="join",name=name)

    def close(self,*args):
        self.closed = True
        if self.server:
            self.server.close()
        elif self.uid:
            self.browser_lease({})
            self.policy([])
            threading.Thread(target=self.leave).start()
        if self.curtain:
            self.curtain.destroy()
        if Gtk.main_level():
            Gtk.main_quit()

    def leave(self):
        try:
            room.call(self.addr,self.code,dict(op="leave",uid=self.uid))
        except (ValueError,OSError):
            pass

    def start(self):
        for w in self.body.get_children():
            w.destroy()
        self.body.set_sensitive(True)
        self.set_default_size(730,640)
        self.resize(730,640)
        self.status.set_text(("관리자" if self.server else self.name)+"   ·   "+self.addr)
        self.note.set_text("연결됨   ·   게시물은 이 방에서만 보입니다.")
        if self.server:
            row = add(self.body,box())
            label(row,"초대 코드","lead")
            code = entry(row,"")
            code.set_text(self.server.code)
            code.set_editable(False)
            button(row,"복사",lambda:Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.server.code,-1),"standard")
        tabs = add(self.body,Gtk.Notebook(),True)
        board = box(True,8)
        board.set_border_width(10)
        tabs.append_page(board,Gtk.Label(label="  팀 보드  "))
        row = add(board,box())
        self.kind = add(row,Gtk.ComboBoxText())
        for name in room.KINDS if self.server else room.KINDS[:1]:
            self.kind.append_text(name)
        self.kind.set_active(0)
        self.title_field = entry(row,"아이디어나 질문을 입력하세요")
        self.publish = button(row,"게시",self.post,"primary")
        if self.server:
            extra = add(board,box())
            self.options = entry(extra,"선택지 2~5개를 | 로 구분하세요")
            self.key = add(extra,Gtk.SpinButton.new_with_range(1,5,1))
            label(extra,"번 정답","sub")
            extra.set_no_show_all(True)
            for w in extra.get_children():
                w.show()
            self.kind.connect("changed",lambda k:(extra.set_visible(k.get_active()>0), self.key.set_sensitive(k.get_active()==1)))
        scroll = add(board,Gtk.ScrolledWindow(),True)
        scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.set_size_request(-1,155)
        self.feed = box(True,8)
        scroll.add(self.feed)
        if self.server:
            panel = box(True,10)
            panel.set_border_width(14)
            tabs.append_page(panel,Gtk.Label(label="  참여 기기 관리  "))
            row = add(panel,box())
            self.people = add(row,Gtk.ComboBoxText(),True)
            self.people.connect("changed",lambda *_:self.details())
            self.action = add(row,Gtk.ComboBoxText())
            for k,v in room.ACTIONS.items():
                self.action.append(k,v)
            self.action.set_active(0)
            button(row,"요청",lambda:self.request(self.action.get_active_id()),"primary")
            button(row,"해제",lambda:self.request("release"),"standard")
            self.result = wrap(panel,"")
            tools = add(panel,box())
            button(tools,"공유받은 화면 보기",self.view,"standard")
            self.rights = button(tools,"게시 제한",lambda:self.request("posting"),"standard")
            button(tools,"초로미 서퍼 관리",self.manage_browser,"primary")
            self.browser_status = wrap(panel,"")
            wrap(panel,"브라우저와 게시 제한은 참여 중 적용됩니다. 화면 공유와 진단, 모드 고정, sudo 제한은 별도 승인이 필요합니다. 해제하면 이 기기의 제한과 공유 이미지를 지웁니다.")
            self.members = {}
        else:
            row = add(self.body,box())
            self.pending = None
            self.prompt = label(row,"요청 없음","lead",True)
            self.yes = button(row,"승인",lambda:self.respond(True),"primary")
            self.no = button(row,"거절",lambda:self.respond(False),"standard")
            self.rules = label(self.body,"","sub")
            self.browser_status = wrap(self.body,"")
            self.yes.set_sensitive(False)
            self.no.set_sensitive(False)
        self.show_all()
        GLib.timeout_add(1800,self.poll)
        self.poll()

    def poll(self):
        if self.closed:
            return False
        if not self.busy:
            self.submit()
        return True

    def submit(self,**data):
        if self.busy:
            self.note.set_text("전송 중입니다. 잠시 후 다시 시도하세요.")
            return
        self.busy = True
        def work():
            try:
                state = self.server.room.handle(data,admin=True) if self.server else room.call(self.addr,self.code,dict(data,uid=self.uid))
                GLib.idle_add(self.update_ui,state,data.get("op"))
            except Exception as exc:
                GLib.idle_add(self.error,str(exc))
        threading.Thread(target=work,daemon=True).start()

    def error(self,message):
        self.busy = False
        self.body.set_sensitive(True)
        self.note.set_text("연결 또는 입력 확인 · "+message[:120])
        if self.uid:
            self.approved.clear()
            self.policy([])
            self.yes.set_sensitive(False)
            self.no.set_sensitive(False)

    def post(self):
        data = dict(op="post",kind=self.kind.get_active_text(),title=self.title_field.get_text())
        if self.server:
            data.update(options=self.options.get_text().split("|"),key=self.key.get_value_as_int()-1)
        self.submit(**data)

    def update_ui(self,state,op):
        if self.closed:
            return
        self.busy = False
        if op=="join":
            self.uid = state["uid"]
            self.start()
            return
        if op=="post":
            self.title_field.set_text("")
            if self.server:
                self.options.set_text("")
        if self.server:
            members = state["members"]
            if list(members)!=list(self.members):
                old = self.people.get_active_id()
                self.people.remove_all()
                for uid,m in members.items():
                    self.people.append(uid,m["name"])
                self.people.set_active(0)
                if old in members:
                    self.people.set_active_id(old)
            self.members = members
            self.details()
            self.note.set_text(f"참여 {len(members)}명   ·   카드 {len(state['cards'])}개   ·   종료하면 방이 닫힙니다.")
        else:
            self.browser_lease(state.get("browser",{}))
            self.publish.set_sensitive(not state["readonly"])
            self.approved.intersection_update(state["flags"])
            self.policy(sorted(self.approved))
            self.pending = state["pending"]
            self.prompt.set_text("요청  ·  "+room.ACTIONS[self.pending[0]] if self.pending else "관리자 요청 없음")
            for w in (self.yes,self.no):
                w.set_sensitive(bool(self.pending))
            self.note.set_text("게시 제한 중   ·   퀴즈와 설문에는 참여할 수 있습니다." if state["readonly"] else "연결됨   ·   종료하면 참여와 임시 제한이 끝납니다.")
        if state["cards"]!=self.last:
            self.last = state["cards"]
            self.render()

    def render(self):
        for child in self.feed.get_children():
            child.destroy()
        if not self.last:
            wrap(self.feed,"첫 카드를 게시해 팀 프로젝트를 시작하세요.")
        for index,card in reversed(list(enumerate(self.last))):
            tile = add(self.feed,box(True,6,"surface"))
            wrap(tile,card["kind"]+"    ·    "+card["author"])
            wrap(tile,card["title"],"lead")
            for j,text in enumerate(card["options"]):
                row = add(tile,box())
                button(row,"✓" if card["mine"]==j else str(j+1),
                       lambda i=index,c=j:self.submit(op="vote",index=i,choice=c),"standard").set_sensitive(card["mine"] is None)
                wrap(row,text+("    ·    "+str(card["counts"][j])+"표" if "counts" in card else ""))
            if "correct" in card:
                label(tile,"정답입니다!" if card["correct"] else "오답입니다.","status")
        self.feed.show_all()

    def details(self):
        m = self.members.get(self.people.get_active_id())
        self.browser_status.set_text(self.describe(m["browser"]) if m else "")
        self.rights.set_label("게시 허용" if m and m["readonly"] else "게시 제한")
        self.result.set_text(m["result"]+"   "+" · ".join(room.ACTIONS[k] for k in m["flags"]) if m else "참여 기기를 선택하세요.")

    @staticmethod
    def describe(rule):
        status = "사용 중지" if rule["disabled"] else "사용 가능"
        sites = rule["domains"]
        return "초로미 서퍼   ·   "+status+f"   ·   차단 도메인 {len(sites)}개"

    def manage_browser(self):
        uid = self.people.get_active_id()
        member = self.members.get(uid)
        if not member:
            self.note.set_text("참여 기기를 먼저 선택하세요.")
            return
        dialog = Gtk.Dialog(title="초로미 서퍼 관리",transient_for=self,modal=True)
        dialog.add_button("취소",Gtk.ResponseType.CANCEL)
        dialog.add_button("적용",Gtk.ResponseType.OK)
        content = dialog.get_content_area()
        content.set_border_width(18)
        content.set_spacing(10)
        wrap(content,member["name"]+"   ·   초로미 서퍼","lead")
        disabled = add(content,Gtk.CheckButton(label="이 기기에서 초로미 서퍼 사용 중지"))
        disabled.set_active(member["browser"]["disabled"])
        wrap(content,"차단할 도메인을 한 줄에 하나씩 적으세요. 하위 도메인도 함께 차단됩니다. 예) example.org")
        scroll = add(content,Gtk.ScrolledWindow(),True)
        scroll.set_size_request(435,172)
        edit = Gtk.TextView()
        edit.set_left_margin(8)
        edit.set_top_margin(8)
        scroll.add(edit)
        buf = edit.get_buffer()
        buf.set_text("\n".join(member["browser"]["domains"]))
        note = wrap(content,"최대 100개   ·   제한을 변경하면 해당 기기의 탭이 초기화됩니다.")
        dialog.show_all()
        while dialog.run()==Gtk.ResponseType.OK:
            try:
                lines = buf.get_text(*buf.get_bounds(),False).splitlines()
                self.server.room.browser(uid,disabled.get_active(),[s.strip() for s in lines if s.strip()])
                self.poll()
                break
            except ValueError as exc:
                note.set_text(str(exc))
            except KeyError:
                self.note.set_text("참여 기기의 연결이 종료됐습니다.")
                break
        dialog.destroy()

    def browser_lease(self,data):
        path = tmibo.CONFIG.with_name("glowy-room-"+self.owner+".json")
        try:
            rule = glowy_policy.station_policy(**data)
        except (TypeError,ValueError):
            self.browser_status.set_text("브라우저 정책 형식 오류")
            return
        self.browser_status.set_text(self.describe(rule))
        if not rule["disabled"] and not rule["domains"]:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as f:
            json.dump(dict(until=time.monotonic()+12,policy=rule),f)
        os.replace(f.name,path)

    def request(self,action):
        try:
            self.server.room.request(self.people.get_active_id(),action)
            self.poll()
        except (KeyError,ValueError) as exc:
            self.note.set_text(str(exc) if isinstance(exc,ValueError) else "참여 기기를 선택하세요.")

    def view(self):
        data = self.members.get(self.people.get_active_id(),{}).get("image")
        if data:
            pix = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(data),GdkPixbuf.Colorspace.RGB,False,8,640,360,1920)
            self.preview(pix,False)
        else:
            self.note.set_text("공유된 화면이 없습니다.")

    def preview(self,pix,ask):
        dialog = Gtk.Dialog(title="화면 한 장 · 전송 미리보기" if ask else "공유된 화면",transient_for=self,modal=True)
        dialog.add_button("닫기",Gtk.ResponseType.CANCEL)
        if ask:
            dialog.add_button("이 화면 전송",Gtk.ResponseType.OK)
        dialog.get_content_area().add(Gtk.Image.new_from_pixbuf(pix))
        dialog.show_all()
        ok = dialog.run()==Gtk.ResponseType.OK
        dialog.destroy()
        return ok

    def policy(self,flags):
        path = tmibo.CONFIG.with_name("station.json")
        self.rules.set_text("임시 설정   ·   "+(" / ".join(room.ACTIONS[k] for k in flags) or "없음"))
        if not flags:
            if tmibo.lease().get("owner")==self.owner:
                path.unlink(missing_ok=True)
            return
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as f:
            json.dump(dict(owner=self.owner,until=time.monotonic()+12,guided="guided" in flags,limited="limited" in flags),f)
        os.replace(f.name,path)

    def respond(self,ok):
        if self.busy or not self.pending:
            return
        act,ticket = self.pending
        data = dict(op="reply",ticket=ticket,ok=ok)
        if ok and act=="screen":
            root = Gdk.get_default_root_window()
            pix = Gdk.pixbuf_get_from_window(root,0,0,root.get_width(),root.get_height())
            if not pix:
                return
            rgb = pix.composite_color_simple(640,360,GdkPixbuf.InterpType.BILINEAR,255,8,0,0)
            self.busy = True
            data["ok"] = self.preview(rgb,True)
            self.busy = False
            if data["ok"]:
                data["image"] = base64.b64encode(rgb.get_pixels()).decode()
        elif ok and act in ("kernel","space"):
            cmd = ["/usr/bin/uname","-r"] if act=="kernel" else ["/usr/bin/df","-h","/"]
            data["result"] = " ".join(subprocess.check_output(cmd,text=True,timeout=3).split())[:240]
        elif ok and act=="pause":
            win = Gtk.Window(title="집중 시간")
            self.curtain = win
            win.set_name("be")
            row = box(True,20)
            row.set_valign(Gtk.Align.CENTER)
            row.set_halign(Gtk.Align.CENTER)
            win.add(row)
            label(row,"Orbit 스테이션   ·   1분 집중 시간","headline")
            button(row,"지금 화면으로 돌아가기",win.destroy,"primary")
            win.connect("key-press-event",lambda _,e:win.destroy() if e.keyval==Gdk.KEY_Escape else False)
            win.fullscreen()
            win.show_all()
            GLib.timeout_add_seconds(60,win.destroy)
        if self.busy or self.pending != [act,ticket]:
            self.note.set_text("요청 상태가 바뀌었습니다. 다시 확인하세요.")
            return
        if ok and act in ("guided","limited"):
            self.approved.add(act)
        self.submit(**data)


if __name__=="__main__":
    Station()
    Gtk.main()
