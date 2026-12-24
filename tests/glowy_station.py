# SPDX-License-Identifier: MIT
import glowy, station, tmibo, tempfile,time
from pathlib import Path
from gi.repository import Gtk
tmp=tempfile.TemporaryDirectory()
glowy.policy.ROOT=Path(tmp.name)
tmibo.CONFIG=Path(tmp.name)/'settings.json'
def wait(n=.5):
    until=time.monotonic()+n
    while time.monotonic()<until:
        while Gtk.events_pending():Gtk.main_iteration_do(False)
        time.sleep(.01)
a=station.Station()
a.open_room('127.0.0.1')
wait()
b=station.Station()
b.join(a.addr,a.server.code,'기기 1')
wait()
assert b.uid
c=glowy.Surfer()
wait()
assert c.ready
a.server.room.browser(b.uid,False,['example.org'])
b.poll()
wait(1.2)
assert c.ready and c.current.reason("https://m.example.org")
a.server.room.browser(b.uid,True,['example.org'])
b.poll()
wait(1.2)
assert not c.ready and c.current.disabled
a.server.room.request(b.uid,'release')
b.poll()
wait(1.2)
assert c.ready and not c.current.reason("https://m.example.org")
c.destroy()
b.destroy()
wait()
a.destroy()
print('BROWSER + STATION OK')
