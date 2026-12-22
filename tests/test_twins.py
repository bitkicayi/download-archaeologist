import os
import tempfile
import unittest

from download_archaeologist import strata, twins
from tests.helpers import home_with, put, run_cli


class Twins(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name
        self.dirs = home_with(self.home)
        self.dl = self.dirs["DOWNLOAD"]

    def tearDown(self):
        self.tmp.cleanup()

    def marked(self):
        finds = strata.dig(self.dl)[0]
        twins.mark(finds)
        return {f.name: f.copy_of for f in finds if f.copy_of}

    def test_same_bytes_whatever_the_name(self):
        put(f"{self.dl}/report.pdf", b"lab 4")
        put(f"{self.dl}/report (1).pdf", b"lab 4")
        put(f"{self.dl}/x.pdf", b"lab 5")                      # same size, other words
        put(f"{self.dl}/x (1).pdf", b"something else")         # only the name says copy
        put(f"{self.dl}/empty.txt", b"")
        put(f"{self.dl}/empty (1).txt", b"")                   # nothing twice is still nothing
        self.assertEqual(self.marked(), {"report (1).pdf": "report.pdf"})

    def test_the_one_without_a_number_is_the_original(self):
        for name in ("a (1).pdf", "a rather long name.pdf", "a - Copy.pdf", "a (kopya).pdf"):
            put(f"{self.dl}/{name}", b"same")
        self.assertEqual(set(self.marked().values()), {"a rather long name.pdf"})

    def test_big_files_that_part_ways_late(self):
        same = b"\0" * 200_000
        put(f"{self.dl}/a.iso", same + b"1")
        put(f"{self.dl}/b.iso", same + b"2")
        put(f"{self.dl}/c.iso", same + b"2")
        self.assertEqual(self.marked(), {"c.iso": "b.iso"})

    def test_comparing_does_not_count_as_opening(self):
        put(f"{self.dl}/a.pdf", b"same", age=400)
        put(f"{self.dl}/b.pdf", b"same", age=400)
        self.marked()
        self.assertEqual([f.days for f in strata.dig(self.dl)[0]], [400, 400])

    def test_interview_copies(self):
        put(f"{self.dl}/a.pdf", b"same", age=2)
        put(f"{self.dl}/a (1).pdf", b"same", age=2)
        self.assertIn("(a (1).pdf)", run_cli(home=self.home).stdout)
        r = run_cli("interview", "--copies", stdin="t\n", home=self.home)
        self.assertIn("identical twin: ~/Downloads/a.pdf", r.stdout)
        self.assertEqual(os.listdir(self.dl), ["a.pdf"])
        self.assertIn("nothing here is a copy", run_cli("interview", "--copies", home=self.home).stdout)

    def test_a_buried_twin_is_no_reason_to_bury_the_other(self):
        put(f"{self.dl}/a.pdf", b"same", age=500)
        put(f"{self.dl}/a (1).pdf", b"same", age=400)
        put(f"{self.dl}/b.pdf", b"twins", age=300)
        put(f"{self.dl}/b (1).pdf", b"twins", age=200)
        r = run_cli("interview", "--older-than", "100", stdin="t\ns\nk\ns\n", home=self.home)
        a, a1, b, b1 = r.stdout.split("untouched for ")[1:]
        self.assertIn("twin: ~/Downloads/a (1).pdf", a)
        self.assertNotIn("twin", a1)
        self.assertIn("twin: ~/Downloads/b (1).pdf", b)
        self.assertIn("twin: ~/Documents/b.pdf", b1)           # kept: it moved, and the twin says where to
