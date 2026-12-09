import json
import os
import tempfile
import unittest
import urllib.parse

from download_archaeologist import moves
from tests.helpers import put


class Moves(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name
        self.dl = f"{self.home}/Downloads"

    def tearDown(self):
        self.tmp.cleanup()

    def test_free_name(self):
        put(f"{self.home}/d/a.pdf")
        put(f"{self.home}/d/a (2).pdf")
        self.assertEqual(moves.free_name(f"{self.home}/d", "a.pdf"), f"{self.home}/d/a (3).pdf")
        self.assertEqual(moves.free_name(f"{self.home}/d", "b.pdf"), f"{self.home}/d/b.pdf")
        put(f"{self.home}/d/README")
        self.assertEqual(moves.free_name(f"{self.home}/d", "README"), f"{self.home}/d/README (2)")

    def test_move_never_overwrites_and_keeps_time(self):
        src = put(f"{self.dl}/a.pdf", b"new", age=50)
        put(f"{self.home}/Docs/a.pdf", b"old")
        mtime = os.stat(src).st_mtime
        dst = moves.move(src, f"{self.home}/Docs")
        self.assertEqual(dst, f"{self.home}/Docs/a (2).pdf")
        self.assertEqual(open(f"{self.home}/Docs/a.pdf", "rb").read(), b"old")
        self.assertEqual(os.stat(dst).st_mtime, mtime)
        self.assertFalse(os.path.exists(src))

    def test_trash_the_freedesktop_way(self):
        a = put(f"{self.dl}/şartname 2024.pdf", b"1")
        b = put(f"{self.home}/other/şartname 2024.pdf", b"2")
        d1 = moves.trash(a, self.home)
        d2 = moves.trash(b, self.home)
        self.assertNotEqual(d1, d2)
        self.assertEqual(open(d1, "rb").read(), b"1")
        info = open(f"{self.home}/.local/share/Trash/info/{os.path.basename(d1)}.trashinfo").read()
        self.assertIn("[Trash Info]", info)
        self.assertIn("Path=" + urllib.parse.quote(a), info)
        self.assertIn("DeletionDate=", info)

    def test_journal_and_undo(self):
        a = put(f"{self.dl}/a.pdf", b"a")
        b = put(f"{self.dl}/b.pdf", b"b")
        e1 = moves.Entry(a, moves.move(a, f"{self.home}/Docs"), "move")
        e2 = moves.Entry(b, moves.trash(b, self.home), "trash")
        moves.write_session(self.home, [e1, e2], "interview")
        self.assertEqual(len(moves.sessions(self.home)), 1)
        restored, skipped, s = moves.undo_last(self.home)
        self.assertEqual((len(restored), skipped, s["what"]), (2, [], "interview"))
        self.assertEqual(open(a, "rb").read(), b"a")
        self.assertEqual(open(b, "rb").read(), b"b")
        self.assertEqual(os.listdir(f"{self.home}/.local/share/Trash/info"), [])
        self.assertEqual(moves.sessions(self.home), [])
        self.assertEqual(moves.undo_last(self.home), ([], [], None))

    def test_undo_waits_when_the_spot_is_taken_and_forgets_what_is_gone(self):
        a = put(f"{self.dl}/a.pdf", b"a")
        b = put(f"{self.dl}/b.pdf", b"b")
        e1 = moves.Entry(a, moves.move(a, f"{self.home}/Docs"), "move")
        e2 = moves.Entry(b, moves.move(b, f"{self.home}/Docs"), "move")
        moves.write_session(self.home, [e1, e2], "sort")
        put(a, b"someone new")              # a's old spot is taken
        os.unlink(e2.dst)                   # b was deleted by hand
        restored, skipped, _s = moves.undo_last(self.home)
        self.assertEqual(restored, [])
        self.assertEqual(sorted(why for _e, why in skipped), ["gone", "taken"])
        left = moves.sessions(self.home)
        self.assertEqual([e["src"] for e in left[0]["entries"]], [a])   # only the one that can still come back
        os.unlink(a)
        restored, skipped, _s = moves.undo_last(self.home)
        self.assertEqual((len(restored), skipped), (1, []))
        self.assertEqual(open(a, "rb").read(), b"a")

    def test_journal_is_one_json_per_line(self):
        moves.write_session(self.home, [moves.Entry("/a", "/b", "move")], "sort")
        moves.write_session(self.home, [], "sort")                       # empty sessions aren't written
        lines = open(moves.journal_path(self.home)).read().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["entries"][0]["how"], "move")
