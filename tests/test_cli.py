import contextlib
import io
import json
import os
import re
import tempfile
import unittest
from unittest import mock

from download_archaeologist import cli, moves
from tests.helpers import home_with, put, run_cli


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name
        self.dirs = home_with(self.home, turkish=True)
        dl = self.dl = self.dirs["DOWNLOAD"]
        put(f"{dl}/syllabus.pdf", b"<< /Title (CENG 213 Syllabus) >>", age=500)
        put(f"{dl}/setup.deb", b"!<arch>", age=400)
        put(f"{dl}/photo.png", b"\x89PNG", age=20)
        put(f"{dl}/today.pdf", b"x", age=0)

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args, **kw):
        return run_cli(*args, home=self.home, **kw)

    def test_dig(self):
        r = self.cli()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("excavation report: ~/İndirilenler", r.stdout)
        self.assertIn("→ ~/Belgeler", r.stdout)
        self.assertIn("the deepest find: syllabus.pdf, untouched for 500 days", r.stdout)
        self.assertIn("CENG 213 Syllabus", r.stdout)

    def test_dig_json(self):
        d = json.loads(self.cli("dig", "--json").stdout)
        self.assertEqual([f["name"] for f in d["finds"]][0], "syllabus.pdf")

    def test_sort_moves_nothing_without_apply(self):
        r = self.cli("sort")
        self.assertIn("2 finds in ~/İndirilenler have a home", r.stdout)
        self.assertIn("nothing moved", r.stdout)
        self.assertTrue(os.path.exists(f"{self.dl}/syllabus.pdf"))

    def test_sort_apply_then_undo(self):
        r = self.cli("sort", "--apply")                        # no terminal, no --yes: refuses
        self.assertIn("--yes", r.stderr)
        self.assertTrue(os.path.exists(f"{self.dl}/syllabus.pdf"))
        r = self.cli("sort", "--apply", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(f"{self.dirs['DOCUMENTS']}/syllabus.pdf"))
        self.assertTrue(os.path.exists(f"{self.dirs['PICTURES']}/photo.png"))
        self.assertTrue(os.path.exists(f"{self.dl}/today.pdf"))         # too fresh
        self.assertTrue(os.path.exists(f"{self.dl}/setup.deb"))         # no home
        r = self.cli("undo", "--yes")
        self.assertIn("2 finds are back", r.stdout)
        self.assertTrue(os.path.exists(f"{self.dl}/syllabus.pdf"))
        self.assertIn("journal is empty", self.cli("undo", "--yes").stdout)

    def test_sort_stopped_halfway_can_be_undone(self):
        real, calls = moves.move, []

        def second_one_is_interrupted(src, to):
            if calls:
                raise KeyboardInterrupt
            calls.append(src)
            return real(src, to)
        out = io.StringIO()
        with mock.patch.object(moves, "move", second_one_is_interrupted), mock.patch.dict(os.environ, HOME=self.home), \
                contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["sort", "--apply", "--yes", "--lang", "en"]), 130)
        self.assertIn("1 of 2 finds had already gone home", out.getvalue())
        self.assertFalse(os.path.exists(calls[0]))
        self.assertIn("1 finds are back", self.cli("undo", "--yes").stdout)
        self.assertTrue(os.path.exists(calls[0]))

    def test_no_journal_no_dig(self):
        put(f"{self.home}/.local/state/download-archaeologist", b"a file where the folder should be")
        r = self.cli("sort", "--apply", "--yes")
        self.assertEqual(r.returncode, 1)
        self.assertIn("nothing moved", r.stderr)
        self.assertTrue(os.path.exists(f"{self.dl}/syllabus.pdf"))

    def test_interview(self):
        r = self.cli("interview", stdin="k\nt\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("its last words: “CENG 213 Syllabus”", r.stdout)
        self.assertIn("1 kept, 1 buried, 0 skipped", r.stdout)
        self.assertTrue(os.path.exists(f"{self.dirs['DOCUMENTS']}/syllabus.pdf"))
        self.assertTrue(os.path.exists(f"{self.home}/.local/share/Trash/files/setup.deb"))
        self.assertIn("2 finds are back", self.cli("undo", "-y").stdout)
        self.assertTrue(os.path.exists(f"{self.dl}/setup.deb"))

    def test_interview_quits_on_eof(self):
        r = self.cli("interview", stdin="s\n")
        self.assertIn("0 kept, 0 buried, 1 skipped", r.stdout)
        self.assertNotIn("field journal", r.stdout)

    def test_interview_nobody_old(self):
        r = self.cli("interview", "--older-than", "9999")
        self.assertIn("untouched for 9999 days", r.stdout)
        self.assertIn("500 days down", r.stdout)

    def test_interview_by_kind_and_size(self):
        put(f"{self.dl}/big.iso", b"x" * 3000, age=400)
        put(f"{self.dl}/bigger.zip", b"x" * 5000, age=400)
        asked = lambda *a: re.findall(r"\] (\S+)", self.cli("interview", *a, stdin="s\n" * 9).stdout)  # noqa: E731
        self.assertEqual(asked("--kind", "installer"), ["big.iso", "setup.deb"])
        self.assertEqual(asked("--larger-than", "2kb"), ["bigger.zip", "big.iso"])
        self.assertEqual(asked("--kind", "installer", "--kind", "document", "--larger-than", "1"),
                         ["big.iso", "syllabus.pdf", "setup.deb"])
        self.assertIn("nothing like that", self.cli("interview", "--kind", "video").stdout)
        r = self.cli("interview", "--larger-than", "huge", lang="tr")
        self.assertEqual(r.returncode, 2)
        self.assertIn("geçersiz değer: 'huge'", r.stderr)

    def test_sizes(self):
        self.assertEqual([cli.size(s) for s in ("700", "2k", "1.5 KB", "1,5g", "100MiB")],
                         [700, 2048, 1536, 1610612736, 104857600])

    def test_turkish(self):
        r = self.cli(lang="tr")
        self.assertIn("kazı raporu", r.stdout)
        self.assertIn("kullanım", self.cli("nope", lang="tr").stderr)


class Demo(unittest.TestCase):
    def test_demo_digs_and_cleans_up(self):
        r = run_cli("--demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("17 finds, 4.9 gb", r.stdout)
        site = r.stderr.split(" in ")[1].split(".")[0]
        self.assertFalse(os.path.exists(site))

    def test_demo_interview_and_sort(self):
        r = run_cli("interview", "--demo", stdin="t\nk\n")
        self.assertIn("ubuntu-22.04.4-desktop-amd64.iso", r.stdout)
        self.assertIn("1 kept, 1 buried", r.stdout)
        self.assertIn("12 finds sent home", run_cli("sort", "--apply", "--yes", "--demo").stdout)

    def test_help_and_version(self):
        self.assertIn("examples", run_cli("--help").stdout)
        self.assertIn("download-archaeologist 0.", run_cli("--version").stdout)
