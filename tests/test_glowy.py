# SPDX-License-Identifier: MIT
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"overlay/usr/local/lib/beryllium"))
import glowy_policy as g
import room, tmibo


class GlowyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.enterContext(patch.object(tmibo,"CONFIG",self.path/"settings.json"))

    def test_unmanaged_default(self):
        initial=g.load(self.path)
        self.assertEqual(initial.mode,"open")
        self.assertFalse(initial.groups)
        self.assertTrue(initial.can_download("https://example.org/report.pdf"))
        self.assertFalse(initial.can_download("file:///tmp/test"))
        self.assertFalse(initial.can_download("javascript:void(0)"))

    def test_project_export(self):
        page="https://editor.example.org/edit"
        blob="blob:https://editor.example.org/project"
        ordinary=g.build({"mode":"open"})
        self.assertTrue(ordinary.reason(blob))  # never an address-bar URL
        self.assertTrue(ordinary.can_download(blob,page))
        for other in (None,"https://example.org","https://editor.example.org:8443",
                      "http://editor.example.org","file:///tmp/project"):
            self.assertFalse(ordinary.can_download(blob,other))
        for invalid in ("blob:null/project","blob:file:///tmp/test","blob:https://editor.example.org/"):
            self.assertFalse(ordinary.can_download(invalid,page))
        for cfg in ({"mode":"open","glowy":{"block_downloads":True}},
                    {"mode":"kids"},{"mode":"teen"}):
            self.assertFalse(g.build(cfg).can_download(blob,page))

    def test_download_restrictions(self):
        url="https://example.org/report.pdf"
        for mode in ("kids","teen","kids14","teen19"):
            self.assertFalse(g.build({"mode":mode}).can_download(url))
        for rule in ({"disabled":True},{"domains":["test.org"]}):
            self.assertFalse(g.build({"mode":"open"},rule).can_download(url))
        with patch.object(tmibo,"authenticate"):
            tmibo.main(["--glowy","0","0","0","1"])
            tmibo.main(["--glowy","1","0","0"])
        self.assertFalse(g.load(self.path).can_download(url))

    def test_station_lock(self):
        (self.path/"station.json").write_text(json.dumps({"until":time.monotonic()+10,"guided":True}))
        self.assertTrue(g.load(self.path).block_downloads)

    def test_kids(self):
        for mode in ("kids13","kids14","kids16"):
            p = g.build({"mode":mode})
            for host in ("WWW.Instagram.COM.", "m.dcinside.com", "cafe.naver.com",
                         "www.youtube-nocookie.com","youtu.be","chatgpt.com","gemini.google.com"):
                self.assertTrue(p.reason("https://"+host+":443/"))
            for url in ("https://example.org/x.com","https://examplex.com",
                        "https://instagram.com.example.org/","https://example.com/?q=reddit.com"):
                self.assertFalse(p.reason(url))

    def test_exceptions_are_independent(self):
        for yt in (False,True):
            for ai in (False,True):
                p = g.build({"mode":"kids13","glowy":{"kids_youtube":yt,"kids_ai":ai}})
                self.assertEqual(bool(p.reason("https://youtube.com")),not yt)
                self.assertEqual(bool(p.reason("https://chatgpt.com")),not ai)
                self.assertTrue(p.reason("https://tiktok.com"))
                self.assertTrue(p.reason("https://reddit.com"))

    def test_teen(self):
        for mode in ("teen18","teen19"):
            self.assertFalse(g.build({"mode":mode}).reason("https://claude.ai"))
            p = g.build({"mode":mode,"glowy":{"teen_block_ai":True}})
            self.assertTrue(p.reason("https://claude.ai"))
            self.assertFalse(p.reason("https://reddit.com"))

    def test_invalid_input(self):
        for url in ("file:///tmp/foo","javascript:void(0)","https://guest@example.com","https://[bogus","https://x.com:bogus/"):
            self.assertTrue(g.build({"mode":"open"}).reason(url))
        for bad in ("http://example.org","*.com","wrong/path","foo bar","a..b","-test.com"):
            with self.assertRaises(ValueError):
                g.station_policy(False,[bad])

    def test_blacklist_precedence_and_idna(self):
        p=g.build({"mode":"kids14","glowy":{"kids_ai":True}},
                  g.station_policy(False,["Claude.AI.","한글.kr"]))
        self.assertIn("Orbit",p.reason("https://claude.ai/"))
        self.assertIn("Orbit",p.reason("https://www."+g.domain("한글.kr")))
        self.assertFalse(p.reason("https://openai.com"))

    def test_change_requires_open_and_authentication(self):
        with patch.object(tmibo,"authenticate") as auth:
            tmibo.main(["--glowy","1","0","1"])
            auth.assert_called_once()
            self.assertTrue(tmibo.read_config()["glowy"]["teen_block_ai"])
            for mode in ("guided","kids16","teen19"):
                tmibo.write_config(dict(mode=mode,commands={}))
                with self.assertRaises(ValueError):
                    tmibo.main(["--glowy","1","1","0"])
            auth.assert_called_once()

    def test_station_targets_and_release(self):
        r=room.Room()
        a,b=[r.handle(dict(op="join",name=n,code=r.invite))["uid"] for n in ("a","b")]
        r.browser(a,True,["example.org"])
        self.assertFalse(r.handle(dict(uid=b))["browser"]["disabled"])
        response=r.handle(dict(uid=a,op="browser",browser={},admin=True))
        self.assertTrue(response["browser"]["disabled"])
        self.assertEqual(response["browser"]["domains"],["example.org"])
        r.request(a,"release")
        self.assertEqual(r.handle(dict(uid=a))["browser"],g.station_policy())

    def test_merge_and_expire(self):
        for i in (0,1):
            record={"until":time.monotonic()+10,"policy":g.station_policy(bool(i),["x%d.org"%i])}
            (self.path/f"glowy-room-{i}.json").write_text(json.dumps(record))
        self.assertTrue(g.load(self.path).disabled)
        with patch("time.monotonic",return_value=time.monotonic()+15):
            self.assertFalse(g.load(self.path).disabled)
        (self.path/"glowy-room-1.json").unlink()
        self.assertTrue(g.load(self.path).reason("https://x0.org"))
        self.assertFalse(g.load(self.path).reason("https://x1.org"))
