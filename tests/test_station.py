import sys
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "overlay/usr/local/lib/beryllium"))
import room
import tmibo


class RoomTest(unittest.TestCase):
    def setUp(self):
        self.r = room.Room()
        self.uid = self.r.handle(dict(op="join", code=self.r.invite, name="team1"))["uid"]

    def client(self, **data):
        return self.r.handle(dict(data, uid=self.uid))

    def test_project_rights(self):
        self.client(op="post", kind="프로젝트", title="초안")
        self.r.request(self.uid, "posting")
        with self.assertRaises(ValueError):
            self.client(op="post", kind="프로젝트", title="권한 없음")
        self.r.request(self.uid, "release")
        self.assertFalse(self.client()["readonly"])
        with self.assertRaises(ValueError):
            self.client(op="post", kind="퀴즈", title="no", admin=True)
        self.assertNotIn("members", self.client(admin=True))

    def test_quiz_poll(self):
        for i,kind in enumerate(("퀴즈", "설문")):
            self.r.handle(dict(op="post",kind=kind,title="질문",options=["가","나"],key=1),admin=True)
            self.assertNotIn("key", self.client()["cards"][i])
            self.client(op="vote", index=i, choice=1)
            card = self.client(op="vote",index=i,choice=0)["cards"][i]
            self.assertEqual(card["mine"],1)
            self.assertNotIn("votes",card)
            self.assertEqual(self.r.handle({},admin=True)["cards"][i]["counts"],[0,1])
            if i==0:
                self.assertTrue(card["correct"])
            else:
                self.assertNotIn("correct",card)

    def test_consent_and_release(self):
        for k in ("guided","limited"):
            self.r.request(self.uid,k)
            ticket = self.client()["pending"][1]
            self.assertNotIn(k,self.client()["flags"])
            self.client(op="reply",ticket=ticket,ok=True)
            self.assertIn(k,self.client()["flags"])
            with self.assertRaises(ValueError):
                self.client(op="reply",ticket=ticket,ok=True)
        self.r.request(self.uid,"release")
        self.assertEqual(self.client()["flags"],[])
        self.r.request(self.uid,"guided")
        self.client(op="reply",ticket=self.client()["pending"][1],ok=False)
        self.assertFalse(self.client()["flags"])

    def test_no_shell_and_expiry(self):
        with self.assertRaises(ValueError):
            self.r.request(self.uid,"shell")
        self.r.members[self.uid]["seen"] -= 13
        with self.assertRaises(KeyError):
            self.client()

    def test_tls(self):
        srv = room.Server("127.0.0.1",0)
        self.addCleanup(srv.close)
        def call(code,**data):
            return room.call("127.0.0.1",code,data,srv.server_address[1])
        for code in ("0"*32+"-"+srv.room.invite,srv.code.split("-")[0]+"-bad"):
            with self.assertRaises(ValueError):
                call(code,op="join",name="팀원")
        one = call(srv.code,op="join",name="팀원")["uid"]
        two = call(srv.code,op="join",name="팀장")["uid"]
        call(srv.code,uid=one,op="post",kind="프로젝트",title="첫 번째 카드")
        self.assertEqual(call(srv.code,uid=two)["cards"][0]["title"],"첫 번째 카드")
        with self.assertRaises(ValueError):
            room.local("8.8.8.8")


class ModeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"settings.json"
        self.enterContext(patch.object(tmibo,"CONFIG",self.path))

    def test_profiles(self):
        for name in ("kids13","kids14","kids16","teen18","teen19"):
            tmibo.write_config(dict(mode=name,commands={}))
            self.assertEqual(tmibo.main(["--is-guided"]),0)
            with self.assertRaisesRegex(ValueError,"일반 모드"):
                tmibo.main(["--passwd"])
            with self.assertRaisesRegex(ValueError,"프로필"):
                tmibo.main(["sudo","id"])

    def test_lease(self):
        p = self.path.with_name("station.json")
        p.write_text(json.dumps(dict(until=time.monotonic()+11,guided=True,limited=True)))
        self.assertTrue(tmibo.no_sudo())
        for args in (["--reset"],["--mode","open"],["--passwd"]):
            with self.assertRaisesRegex(ValueError,"고정"):
                tmibo.main(args)
        p.write_text(json.dumps(dict(until=time.monotonic()-1,guided=True,limited=True)))
        self.assertFalse(tmibo.no_sudo())
        self.assertEqual(tmibo.main(["--is-guided"]),1)
        self.assertFalse(self.path.exists())
