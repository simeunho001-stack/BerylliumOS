from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import runpy
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "overlay/usr/local/bin"
sys.path.insert(0, str(ROOT / "overlay/usr/local/lib/beryllium"))
import tmibo


class Updates(unittest.TestCase):
    def simulate(self, args=(), answer="", failure=None, interactive=True):
        calls = []
        def fake(command, check):
            calls.append(command)
            if len(calls) == failure:
                raise subprocess.CalledProcessError(100, command)
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()), \
             patch("sys.argv", ["beryllium-update", *args]), \
             patch("sys.stdin.isatty", return_value=interactive), \
             patch("sys.stdout.isatty", return_value=interactive), \
             patch("builtins.input", return_value=answer) as prompt, \
             patch("subprocess.run", side_effect=fake):
            try:
                runpy.run_path(str(BIN / "beryllium-update"))
                self.assertIsNone(failure)
            except SystemExit as exc:
                self.assertIsNotNone(failure)
                self.assertEqual(exc.code, 100)
        return calls, prompt.call_count

    def test_last_only(self):
        for reply in ("y","예","gdfix"):
            calls, count = self.simulate(answer=reply)
            self.assertEqual(count, 1)
            self.assertEqual([x[2] for x in calls[:-1]], ["update", "upgrade"])
            self.assertEqual(calls[-1], ["/usr/local/bin/gdfix"])

    def test_skip(self):
        self.assertEqual(len(self.simulate()[0]), 2)
        self.assertEqual(len(self.simulate(answer="n")[0]), 2)
        self.assertEqual(self.simulate(interactive=False)[1], 0)
        self.assertEqual(self.simulate(["--no-gdfix"])[1], 0)
        self.assertEqual(len(self.simulate(["--gdfix"])[0]), 3)
        self.assertEqual(self.simulate(["--preview", "--gdfix"])[0], [])

    def test_failures(self):
        for i in (1,2,3):
            calls, count = self.simulate(answer="y", failure=i)
            self.assertEqual(len(calls), i)
            self.assertEqual(count, int(i == 3))

    def test_tmibo(self):
        with patch.object(tmibo,"authenticate"), patch("sys.stdin.isatty",return_value=True), patch("sys.stdout.isatty",return_value=True):
            for argv, rc, count in [(["apt","update"],0,2),(["apt-get","upgrade"],0,2),
                                    (["apt","upgrade","-s"],0,1),(["apt","update"],1,1),
                                    (["id"],0,1)]:
                with patch("subprocess.call",return_value=rc) as call:
                    self.assertEqual(tmibo.execute(["sudo",*argv]),rc)
                    self.assertEqual(call.call_count,count)
                    if count==2:
                        call.assert_called_with(["/usr/local/bin/beryllium-update","--finish-only"])

    def test_gdfix(self):
        # Replace sudo with a shell function in memory, never invoke real APT.
        source = (BIN/"gdfix").read_text().replace("/usr/bin/sudo ", "stub ")
        for failure, n in [("none",2),("update",1),("install",2)]:
            stub = 'stub() { echo "CALL $*"; [[ "$2" != "' + failure + '" ]]; }\n'
            result = subprocess.run(["bash","-c",stub+source],capture_output=True,text=True)
            calls = [line for line in result.stdout.splitlines() if line.startswith("CALL ")]
            self.assertEqual(len(calls), n)
            self.assertEqual(result.returncode, int(failure!="none"))
            if n == 2:
                self.assertTrue(calls[1].endswith("linux-headers-" + __import__("os").uname().release))
