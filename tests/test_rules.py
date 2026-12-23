import os
import tempfile
import unittest

from download_archaeologist import rules
from tests.helpers import home_with, put, run_cli


class Rules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name
        self.dirs = home_with(self.home, turkish=True)
        self.dl = self.dirs["DOWNLOAD"]

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        put(rules.rules_path(self.home), text.encode())

    def cli(self, *args, **kw):
        return run_cli(*args, home=self.home, **kw)

    def test_load(self):
        self.assertEqual(rules.load(self.home), [])
        self.write("# mine\n\n*.ino -> ~/Arduino/\n  a -> b*.pdf  ->  /srv/x\n*.iso -> stay\n")
        self.assertEqual(rules.load(self.home), [rules.Rule("*.ino", f"{self.home}/Arduino"),
                                                 rules.Rule("a -> b*.pdf", "/srv/x"), rules.Rule("*.iso", None)])

    def test_nonsense_is_refused_with_its_line(self):
        for bad in ("*.pdf", "*.pdf -> Documents", "*.pdf ->", "-> ~/x", "sub/*.pdf -> ~/x", "*.pdf -> ~other/x"):
            with self.subTest(bad):
                self.write(f"# fine\n{bad}\n")
                with self.assertRaises(rules.BadRule) as e:
                    rules.load(self.home)
                self.assertEqual(e.exception.line, 2)

    def test_first_match_wins_and_turkish_letters_match_any_case(self):
        a, b = rules.Rule("*fatura*", "/a"), rules.Rule("*.pdf", "/b")
        self.assertEqual(rules.match("EKİM FATURASI.PDF", [a, b]), a)
        self.assertEqual(rules.match("makale.pdf", [a, b]), b)
        self.assertIsNone(rules.match("makale.txt", [a, b]))
        sinav = rules.Rule("*sınav*", "/s")
        for name in ("SINAV.pdf", "Sınav.pdf", "sinav.pdf", "SİNAV.pdf"):
            self.assertEqual(rules.match(name, [sinav]), sinav, name)

    def test_sort_and_dig_follow_the_rules(self):
        self.write("*fatura* -> ~/Belgeler/faturalar\n*.ino -> ~/Arduino\n*.png -> stay\n*.zip -> ~/İndirilenler\n")
        for name in ("Fatura-ekim.pdf", "ders.pdf", "blink.ino", "a.png", "b.zip"):
            put(f"{self.dl}/{name}", name.encode(), age=10)
        out = self.cli().stdout
        self.assertRegex(out, r"documents +1 .*→ ~/Belgeler\n")
        self.assertRegex(out, r"\*fatura\* +1 .*→ ~/Belgeler/faturalar\n")
        self.assertRegex(out, r"\*\.png +1 .*you said so")
        self.assertNotIn("images", out)
        self.assertEqual(self.cli("sort", "--apply", "--yes").returncode, 0)
        self.assertEqual(sorted(os.listdir(self.dl)), ["a.png", "b.zip"])
        self.assertTrue(os.path.exists(f"{self.home}/Belgeler/faturalar/Fatura-ekim.pdf"))
        self.assertTrue(os.path.exists(f"{self.home}/Belgeler/ders.pdf"))
        self.assertTrue(os.path.exists(f"{self.home}/Arduino/blink.ino"))

    def test_a_bad_rule_stops_everything_but_undo(self):
        put(f"{self.dl}/a.pdf", age=400)
        self.cli("sort", "--apply", "--yes")
        put(f"{self.dl}/b.pdf", age=400)
        self.write("*.pdf => ~/x\n")
        for args in ((), ("sort", "--apply", "--yes"), ("interview",)):
            r = self.cli(*args, stdin="t\n")
            self.assertEqual((r.returncode, r.stdout), (2, ""), args)
            self.assertIn("~/.config/download-archaeologist/rules, line 1: “*.pdf => ~/x”", r.stderr)
        self.assertTrue(os.path.exists(f"{self.dl}/b.pdf"))
        self.assertEqual(self.cli("undo", "--yes").returncode, 0)
