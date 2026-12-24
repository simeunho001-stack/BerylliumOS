"""Session-scoped Orbit Station server. Only local calls have admin privileges."""
import base64, hashlib, ipaddress, json, secrets, socket, socketserver, ssl
import subprocess, tempfile, threading, time
from pathlib import Path
from glowy_policy import station_policy

PORT = 48220
ACTIONS = {"screen":"화면 한 장 공유", "pause":"화면 가리기 60초", "kernel":"커널 확인 · uname -r",
           "space":"디스크 확인 · df -h /", "guided":"tmibo 모드 고정", "limited":"tmibo sudo 제한"}
KINDS = ("프로젝트", "퀴즈", "설문")


def local(addr):
    if not any(ipaddress.IPv4Address(addr) in ipaddress.ip_network(n)
               for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","127.0.0.0/8")):
        raise ValueError("사설 IPv4 주소를 입력하세요.")
    return addr


def clean(value, size):
    if not isinstance(value,str) or not value.strip() or len(value)>size or not value.isprintable():
        raise ValueError("내용과 길이를 확인하세요.")
    return value.strip()


class Room:
    def __init__(self):
        self.lock = threading.RLock()
        self.members = {}
        self.cards = []
        self.keys = {}
        self.invite = secrets.token_hex(12)

    def prune(self):
        for uid,m in list(self.members.items()):
            if time.monotonic()-m["seen"] > 12:
                del self.members[uid]

    def browser(self, uid, disabled, domains):
        # This method belongs to the local administrator UI only.
        rule = station_policy(disabled,domains)
        with self.lock:
            self.prune()
            self.members[uid]["browser"] = rule

    def request(self, uid, action):
        with self.lock:
            self.prune()
            m = self.members[uid]
            if action == "posting":
                m["readonly"] = not m["readonly"]
                m["result"] = "게시 제한" if m["readonly"] else "게시 허용"
            elif action == "release":
                m.update(browser=station_policy(),readonly=False,flags=[],pending=None,result="제한 해제",image=None)
            elif action in ACTIONS and not m["pending"]:
                m.update(pending=[action,secrets.token_hex(6)],result="응답 대기",image=None)
            else:
                raise ValueError("이전 요청을 먼저 해제하세요.")

    def handle(self, data, admin=False):
        with self.lock:
            self.prune()
            op = data.get("op","poll")
            if admin:
                name = "관리자"
            elif op == "join":
                if not secrets.compare_digest(self.invite,data["code"]) or len(self.members)>=32:
                    raise ValueError("초대 코드나 방 인원을 확인하세요.")
                name = clean(data["name"],16)
                if name == "관리자" or any(m["name"]==name for m in self.members.values()):
                    raise ValueError("다른 이름을 선택하세요.")
                uid = secrets.token_hex(24)
                self.members[uid] = dict(name=name,seen=time.monotonic(),pending=None,
                                         result="연결됨",browser=station_policy(),readonly=False,flags=[],image=None)
                return {"uid":uid}
            else:
                uid = data["uid"]
                m = self.members[uid]
                name = m["name"]
                m["seen"] = time.monotonic()
                if op == "leave":
                    del self.members[uid]
                    return {}
                if op == "reply":
                    if not m["pending"] or data["ticket"]!=m["pending"][1]:
                        raise ValueError("만료된 요청입니다.")
                    action = m["pending"][0]
                    result = "거절"
                    if data.get("ok") is True:
                        result = "승인"
                        if action in ("limited","guided") and action not in m["flags"]:
                            m["flags"].append(action)
                        elif action == "screen":
                            pixels = base64.b64decode(data["image"],validate=True)
                            if len(pixels)!=640*360*3:
                                raise ValueError("잘못된 이미지")
                            m["image"] = pixels
                        elif action in ("kernel","space"):
                            result = clean(data["result"],240)
                    m.update(pending=None,result=ACTIONS[action]+" · "+result)
            if op == "post":
                kind = data["kind"]
                if (not admin and m["readonly"]) or len(self.cards)>=100 or kind not in KINDS or (kind!=KINDS[0] and not admin):
                    raise ValueError("게시 권한 또는 카드 한도(100개)를 확인하세요.")
                title = clean(data["title"],240)
                options = [] if kind==KINDS[0] else [clean(x,40) for x in data["options"]]
                index = len(self.cards)
                if kind!=KINDS[0] and not 2<=len(set(options))==len(options)<=5:
                    raise ValueError("서로 다른 선택지를 2~5개 입력하세요.")
                if kind=="퀴즈":
                    key = int(data["key"])
                    if not 0<=key<len(options):
                        raise ValueError("정답 번호를 확인하세요.")
                    self.keys[index] = key
                self.cards.append(dict(title=title,kind=kind,author=name,options=options,votes={}))
            if op == "vote":
                index, choice = data["index"], data["choice"]
                if type(index)!=int or not 0<=index<len(self.cards):
                    raise ValueError("카드를 확인하세요.")
                card = self.cards[index]
                if type(choice)!=int or not 0<=choice<len(card["options"]):
                    raise ValueError("선택지를 확인하세요.")
                card["votes"].setdefault(name,choice)
            cards = []
            for i,card in enumerate(self.cards):
                votes = card["votes"]
                item = {k:v for k,v in card.items() if k!="votes"}
                item["mine"] = votes.get(name)
                if i in self.keys and name in votes:
                    item["correct"] = votes[name]==self.keys[i]
                if admin or i not in self.keys:
                    item["counts"] = [list(votes.values()).count(j) for j in range(len(card["options"]))]
                cards.append(item)
            if admin:
                return {"cards":cards,"members":{k:v.copy() for k,v in self.members.items()}}
            return dict(cards=cards,browser=m["browser"],readonly=m["readonly"],flags=m["flags"][:],pending=m["pending"])


def receive(stream):
    with stream.makefile("rb") as f:
        line = f.readline(1200001)
    if len(line)>1200000 or not line.endswith(b"\n"):
        raise ValueError("전송 크기 초과")
    value = json.loads(line)
    if not isinstance(value,dict):
        raise ValueError("메시지 오류")
    return value


def send(stream,value):
    stream.sendall(json.dumps(value,ensure_ascii=False).encode()+b"\n")


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            local(self.client_address[0])
            self.request.settimeout(4)
            with self.server.context.wrap_socket(self.request,server_side=True) as stream:
                try:
                    reply = self.server.room.handle(receive(stream))
                except (ValueError,KeyError,TypeError,RecursionError,OverflowError):
                    reply = {"error":"요청 거부 · 코드, 이름, 연결 상태를 확인하세요."}
                send(stream,reply)
        except (ValueError,OSError):
            pass
        finally:
            self.server.slots.release()


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def process_request(self,request,address):
        if self.slots.acquire(False):
            super().process_request(request,address)
        else:
            self.shutdown_request(request)

    def __init__(self,addr,port=PORT):
        self.room = Room()
        self.slots = threading.BoundedSemaphore(40)
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        with tempfile.TemporaryDirectory() as tmp:
            crt,key = Path(tmp)/"cert",Path(tmp)/"key"
            subprocess.run(["/usr/bin/openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:P-256",
                            "-nodes","-days","1","-subj","/CN=Orbit","-keyout",key,"-out",crt],
                           check=True,stderr=subprocess.DEVNULL)
            self.context.load_cert_chain(crt,key)
            der = ssl.PEM_cert_to_DER_cert(crt.read_text())
            self.code = hashlib.sha256(der).hexdigest()[:32]+"-"+self.room.invite
        super().__init__((local(addr),port),Handler)
        threading.Thread(target=self.serve_forever,args=(0.1,),daemon=True).start()

    def close(self):
        self.shutdown()
        self.server_close()


def call(addr,code,data,port=PORT):
    pin,invite = code.strip().split("-")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # Pin the ephemeral certificate before sending any data.
    with socket.create_connection((local(addr),port),timeout=4) as raw, ctx.wrap_socket(raw) as stream:
        if not secrets.compare_digest(pin,hashlib.sha256(stream.getpeercert(True)).hexdigest()[:32]):
            raise ValueError("관리자 인증서 불일치")
        send(stream,dict(data,code=invite))
        response = receive(stream)
    if "error" in response:
        raise ValueError(response["error"])
    return response
