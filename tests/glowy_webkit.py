# SPDX-License-Identifier: MIT
import glowy as g
import time, tempfile, json, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
tmp=tempfile.TemporaryDirectory()
g.policy.ROOT=Path(tmp.name)
def wait(secs=.5):
    until=time.monotonic()+secs
    while time.monotonic()<until:
        while g.Gtk.events_pending():g.Gtk.main_iteration_do(False)
        time.sleep(.01)
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/binary","/attachment"):
            self.send_response(200)
            if self.path=="/attachment":
                self.send_header("Content-Disposition",'attachment; filename="sample.txt"')
                self.send_header("Content-Type","text/plain")
            else:
                self.send_header("Content-Type","application/octet-stream")
            self.end_headers()
            self.wfile.write(b"Glowy download test")
            return
        if self.path=='/redirect':
            self.send_response(302)
            self.send_header('Location',f'http://localhost:{self.server.server_port}/blocked')
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type","text/html")
        self.end_headers()
        self.wfile.write(f'<title>TEST OK</title>Nice<iframe src="about:blank"></iframe><img src="http://localhost:{self.server.server_port}/image">'.encode())
        seen.append(self.path)
seen=[]
s=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=s.serve_forever,daemon=True).start()
def update(disabled=False):
    (g.policy.ROOT/'glowy-room-1.json').write_text(json.dumps({'until':time.monotonic()+11,'policy':dict(disabled=disabled,domains=['localhost'])}))
update()
a=g.Surfer()
wait(1)
assert a.ready
t=a.book.get_nth_page(0)
url='http://127.0.0.1:'+str(s.server_port)
t.open(url)
for i in range(30):
    wait(.25)
    if t.caption.get_text()=="TEST OK": break
wait(.5)
print('title',t.caption.get_text(),seen)
assert t.caption.get_text()=='TEST OK' and '/image' not in seen
t.open(url+'/redirect')
wait(1)
print(t.caption.get_text(),seen)
assert '/blocked' not in seen
update(True)
wait(1)
assert not a.ready
(g.policy.ROOT/'glowy-room-1.json').unlink()
a.check()
t=a.book.get_nth_page(0)
for endpoint in ("attachment","binary"):
    dest=g.policy.ROOT/endpoint
    a.choose_file=lambda name:str(dest)
    t.open(url+"/"+endpoint)
    for _ in range(40):
        wait(.15)
        if dest.exists() and not a.transfers: break
    assert dest.read_bytes()==b"Glowy download test"
    assert not a.transfers
    print(endpoint, "OK")
choices=[]
a.choose_file=lambda name:choices.append(name)
(g.policy.ROOT/'settings.json').write_text(json.dumps({"mode":"open","glowy":{"block_downloads":True}}))
a.check()
a.book.get_nth_page(0).open(url+"/attachment")
wait(1)
assert not choices and not a.transfers
a.destroy()
print('WEB OK')
