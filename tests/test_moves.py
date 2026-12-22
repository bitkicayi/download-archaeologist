import errno
import json
import os
import tempfile
import unittest
import urllib.parse
from unittest import mock

from download_archaeologist import moves
from tests.helpers import put


def journal(home, what, *entries):
    with moves.Journal(home, what) as j:
        for e in entries:
            j.write(e)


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
        journal(self.home, "interview", e1, e2)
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
        journal(self.home, "sort", e1, e2)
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

    def test_a_move_is_written_down_before_the_next_one_starts(self):
        a, b = put(f"{self.dl}/a.pdf", b"a"), put(f"{self.dl}/b.pdf", b"b")
        with moves.Journal(self.home, "sort") as j:
            j.move(a, f"{self.home}/Docs")
            self.assertEqual(len(moves.sessions(self.home)[0]["entries"]), 1)      # as if killed right here
            j.trash(b)
        (s,) = moves.sessions(self.home)                     # two lines, one run
        self.assertEqual([e["how"] for e in s["entries"]], ["move", "trash"])
        self.assertEqual(len(moves.undo_last(self.home)[0]), 2)
        self.assertTrue(os.path.exists(a) and os.path.exists(b))

    def test_a_broken_line_hides_only_itself(self):
        put(f"{self.home}/Docs/a.pdf")
        journal(self.home, "sort", moves.Entry(f"{self.dl}/a.pdf", f"{self.home}/Docs/a.pdf", "move"))
        with open(moves.journal_path(self.home), "a") as f:
            f.write('{"time": 1, "wh')                       # the power went out mid-line
        journal(self.home, "interview", moves.Entry(f"{self.dl}/b.pdf", f"{self.home}/Docs/b.pdf", "move"))
        self.assertEqual([s["what"] for s in moves.sessions(self.home)], ["sort", "interview"])
        moves.undo_last(self.home)
        self.assertEqual(len(moves.undo_last(self.home)[0]), 1)
        with open(moves.journal_path(self.home)) as f:
            self.assertEqual(f.read(), '{"time": 1, "wh\n')  # not ours to throw away

    def test_the_first_versions_journal_still_reads(self):
        os.makedirs(os.path.dirname(moves.journal_path(self.home)))
        old = [{"time": t, "what": "sort", "entries": [{"src": "/a", "dst": "/b", "how": "move"}] * 2} for t in (1, 2)]
        with open(moves.journal_path(self.home), "w") as f:
            f.writelines(json.dumps(s) + "\n" for s in old)
        self.assertEqual([(s["time"], len(s["entries"])) for s in moves.sessions(self.home)], [(1, 2), (2, 2)])

    def test_a_move_that_cannot_be_written_down_is_taken_back(self):
        a = put(f"{self.dl}/a.pdf", b"a")
        with moves.Journal(self.home, "sort") as j, mock.patch.object(j, "write", side_effect=OSError(28, "full")):
            with self.assertRaises(OSError):
                j.trash(a)
        self.assertTrue(os.path.exists(a))
        self.assertEqual(os.listdir(f"{self.home}/.local/share/Trash/info"), [])

    def test_a_line_that_fails_to_land_is_not_left_in_the_journal(self):
        with moves.Journal(self.home, "sort") as j:
            with mock.patch.object(moves.os, "fsync", side_effect=OSError(5, "io")), self.assertRaises(OSError):
                j.write(moves.Entry("/a", "/b", "move"))
            j.write(moves.Entry("/c", "/d", "move"))
        self.assertEqual([e["src"] for e in moves.sessions(self.home)[0]["entries"]], ["/c"])

    def test_a_name_that_is_not_utf8_survives_the_journal(self):
        a = put(os.fsdecode(os.fsencode(self.dl) + b"/\xfe.pdf"))
        with moves.Journal(self.home, "sort") as j:
            j.move(a, f"{self.home}/Docs")
        self.assertEqual(len(moves.undo_last(self.home)[0]), 1)
        self.assertTrue(os.path.exists(a))

    def test_an_interrupted_undo_forgets_only_what_came_back(self):
        a, b = put(f"{self.dl}/a.pdf"), put(f"{self.dl}/b.pdf")
        with moves.Journal(self.home, "sort") as j:
            j.move(a, f"{self.home}/Docs")
            j.move(b, f"{self.home}/Docs")
        real, calls = moves._put_back, []

        def once(e, home):
            if calls:
                raise KeyboardInterrupt
            calls.append(e)
            real(e, home)
        with mock.patch.object(moves, "_put_back", once), self.assertRaises(KeyboardInterrupt):
            moves.undo_last(self.home)
        self.assertEqual([e["src"] for e in moves.sessions(self.home)[0]["entries"]], [a])

    def test_an_interrupted_copy_to_another_disk_leaves_nothing_half_there(self):
        a = put(f"{self.dl}/a.pdf", b"a", age=50)
        mtime = os.stat(a).st_mtime
        real = os.rename

        def rename(src, dst):
            if src == a:
                raise OSError(errno.EXDEV, "another disk")
            real(src, dst)

        def half_copy(_src, dst):
            put(dst, b"half")
            raise KeyboardInterrupt
        with mock.patch.object(os, "rename", rename):
            with mock.patch.object(moves.shutil, "copy2", half_copy), self.assertRaises(KeyboardInterrupt):
                moves.move(a, f"{self.home}/Docs")
            self.assertEqual((os.listdir(f"{self.home}/Docs"), os.path.exists(a)), ([], True))
            dst = moves.move(a, f"{self.home}/Docs")
        self.assertEqual((os.path.exists(a), os.stat(dst).st_mtime), (False, mtime))

    def test_journal_is_one_json_per_line(self):
        journal(self.home, "sort", moves.Entry("/a", "/b", "move"))
        journal(self.home, "sort")                       # a run that moved nothing leaves no trace
        lines = open(moves.journal_path(self.home)).read().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["entries"][0]["how"], "move")
