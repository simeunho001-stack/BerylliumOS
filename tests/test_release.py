import sys, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"overlay/usr/local/lib/beryllium"))
import tmibo, glowy_policy


class Release(unittest.TestCase):
    def test_four_modes(self):
        self.assertEqual(set(tmibo.MODES.values()),{"non-tmibo","tmibo","tmibo-teen · 13~19","tmibo-kids · 16 이하"})
        for name, canonical in tmibo.ALIASES.items():
            with patch.object(tmibo,"read_config",return_value={"mode":"open","commands":{}}), patch.object(tmibo,"authenticate"), patch.object(tmibo,"write_config") as save, patch.object(tmibo,"lease",return_value={}):
                tmibo.main(["--mode",name])
                self.assertEqual(save.call_args.args[0]["mode"],canonical)

    def test_filters(self):
        for mode in tmibo.MODES:
            p=glowy_policy.build({"mode":mode})
            self.assertEqual(bool(p.reason("https://www.youtube.com")),mode=="kids")
