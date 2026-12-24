import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay/usr/local/lib/beryllium"))
import tmibo


class TmiboTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "tmibo/settings.json"
        self.enterContext(patch.object(tmibo, "CONFIG", self.path))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_first_session_is_open(self):
        self.assertEqual(tmibo.main(["--is-guided"]), 1)
        self.assertEqual(tmibo.main(["--status"]), 0)
        self.assertFalse(self.path.exists())

    def test_mode_change_and_reset(self):
        with patch.object(tmibo, "authenticate") as auth:
            tmibo.main(["--mode", "guided"])
            self.assertEqual(tmibo.main(["--is-guided"]), 0)
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
            tmibo.main(["--reset"])
            self.assertFalse(self.path.exists())
            self.assertEqual(auth.call_count, 2)

    def test_cancel_preserves_config(self):
        tmibo.main(["--add", "웹", "falkon"])
        original = self.path.read_bytes()
        with patch.object(tmibo, "authenticate", side_effect=ValueError("cancel")):
            for args in (["--reset"], ["--mode", "guided"]):
                with self.assertRaises(ValueError):
                    tmibo.main(args)
        self.assertEqual(original, self.path.read_bytes())

    def test_alias_does_not_start_shell(self):
        tmibo.main(["--add", "웹", "falkon", "space here"])
        payload = "; touch unwanted"
        with patch.object(tmibo, "authenticate") as auth, patch("subprocess.call", return_value=37) as launch:
            self.assertEqual(tmibo.main(["@웹", payload]), 37)
            auth.assert_called_once()
            launch.assert_called_once_with(["falkon", "space here", payload])
        tmibo.main(["--remove", "웹"])
        with self.assertRaises(ValueError):
            tmibo.main(["@웹"])

    def test_ordinary_program_does_not_run_as_root(self):
        with patch.object(tmibo, "authenticate") as auth, patch("subprocess.call", return_value=0) as launch:
            tmibo.main(["falkon"])
            auth.assert_called_once()
            launch.assert_called_once_with(["falkon"])

    def enroll(self, a="orbit-test", b="orbit-test"):
        with patch("sys.stdin.isatty",return_value=True), patch.object(tmibo, "secret", side_effect=[a,b]):
            tmibo.main(["--passwd"])

    def test_rejected_auth_never_launches(self):
        self.enroll()
        with patch("sys.stdin.isatty", return_value=True), patch.object(tmibo, "secret", return_value="beryllium"), patch("subprocess.call") as launch:
            for args in (["falkon"], ["sudo", "id"]):
                with self.assertRaises(ValueError):
                    tmibo.main(args)
            launch.assert_not_called()

    def test_independent_password(self):
        self.enroll()
        path = tmibo.password_path()
        self.assertNotIn(b"orbit-test",path.read_bytes())
        self.assertEqual(path.stat().st_mode & 0o777,0o600)
        with patch("sys.stdin.isatty",return_value=True), patch.object(tmibo, "secret", side_effect=["orbit-test","second-test","second-test","second-test","orbit-test"]):
            tmibo.main(["--passwd"])
            tmibo.main(["--reset"])
            self.assertTrue(path.is_file())
            with self.assertRaises(ValueError):
                tmibo.authenticate()

    def test_password_validation(self):
        for a,b in [("tiny","tiny"), ("beryllium","beryllium"), ("orbit-test","mismatch")]:
            with self.assertRaises(ValueError):
                self.enroll(a,b)
            self.assertFalse(tmibo.password_path().exists())

    def test_enrollment_at_first_use(self):
        with patch("sys.stdin.isatty",return_value=True), patch.object(tmibo, "secret", side_effect=["first-use","first-use"]), patch("subprocess.call",return_value=0) as call:
            tmibo.main(["id"])
            call.assert_called_once_with(["id"])
            self.assertTrue(tmibo.password_path().is_file())

    def test_explicit_admin_action_uses_system_sudo(self):
        with patch.object(tmibo, "authenticate") as auth, patch("sys.stdin.isatty", return_value=True), patch("subprocess.call", return_value=0) as launch:
            tmibo.main(["sudo", "apt", "update"])
            auth.assert_called_once()
            launch.assert_called_once_with(["/usr/bin/sudo", "-k", "--", "apt", "update"])

    def test_invalid_inputs(self):
        for args in (["--mode", "root"], ["--add", "x", "sudo"], ["--add", "*", "true"],
                     ["--add", "x", "tmibo"], ["sudo", "-i"], ["--remove", "missing"]):
            with self.assertRaises(ValueError):
                tmibo.main(args)

    def test_broken_file_reset(self):
        self.path.parent.mkdir()
        self.path.write_text("bad json")
        with self.assertRaises(ValueError):
            tmibo.read_config()
        with patch.object(tmibo, "authenticate"):
            tmibo.main(["--reset"])
        self.assertEqual(tmibo.read_config()["mode"], "open")

    def test_guided_prompt(self):
        tmibo.write_config(dict(mode="guided", commands={}))
        with patch("builtins.input", side_effect=["falkon", "tmibo echo '한 글'", "exit"]), \
             patch.object(tmibo, "execute", return_value=0) as launch:
            tmibo.guided()
            launch.assert_called_once_with(["echo", "한 글"])


if __name__ == "__main__":
    unittest.main()
