import io
import os
import tempfile
import time
import unittest
import zipfile

from download_archaeologist import plan, strata, xdg
from tests.helpers import home_with, put


def photo_zip(n_photos, n_other=0):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for i in range(n_photos):
            z.writestr(f"album/IMG_{i}.JPG", b"\xff\xd8")
        for i in range(n_other):
            z.writestr(f"notes{i}.txt", b"hi")
        z.writestr("__MACOSX/._IMG_0.JPG", b"junk")
    return buf.getvalue()


class Kinds(unittest.TestCase):
    def test_kinds(self):
        k = strata.kind_of
        self.assertEqual([k("a.PDF"), k("b.jpeg"), k("c.m4a"), k("d.MP4"), k("e.SLDPRT"), k("f.step"),
                          k("g.py"), k("h.tar.gz"), k("i.AppImage"), k("j"), k(".bashrc")],
                         ["document", "image", "audio", "video", "cad", "cad", "code", "archive", "installer",
                          "other", "other"])

    def test_layers(self):
        self.assertEqual([strata.layer_of(d) for d in (0, 6, 7, 30, 31, 364, 365, 900)],
                         ["week", "week", "month", "month", "year", "year", "older", "older"])

    def test_zip_photos(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(strata.zip_photos(put(f"{t}/a.zip", photo_zip(9, 1))), 9)
            self.assertEqual(strata.zip_photos(put(f"{t}/b.zip", photo_zip(2, 5))), 0)   # mostly not photos
            self.assertEqual(strata.zip_photos(put(f"{t}/c.zip", b"not a zip")), 0)
            damaged = photo_zip(1).replace(b"PK\x01\x02\x14\x03\x14", b"PK\x01\x02\x14\x03\xf9")     # "version 24.9"
            self.assertEqual(strata.zip_photos(put(f"{t}/d.zip", damaged)), 0)


class Dig(unittest.TestCase):
    def test_dig(self):
        with tempfile.TemporaryDirectory() as t:
            put(f"{t}/old.pdf", age=400)
            put(f"{t}/new.pdf", age=0)
            put(f"{t}/fw.bin.crdownload")
            put(f"{t}/firefox.part")
            put(f"{t}/.hidden")
            put(f"{t}/album.zip", photo_zip(5))
            os.makedirs(f"{t}/extracted")
            os.symlink(f"{t}/old.pdf", f"{t}/link.pdf")
            finds, folders, partial = strata.dig(t)
        self.assertEqual([f.name for f in finds], ["old.pdf", "album.zip", "new.pdf"])
        self.assertEqual((folders, partial), (1, 2))
        self.assertEqual(finds[0].layer, "older")
        self.assertEqual(finds[1].photos, 5)

    def test_reading_counts_not_modifying(self):
        with tempfile.TemporaryDirectory() as t:
            p = put(f"{t}/x.pdf", age=400)
            os.utime(p, (time.time() - 3 * 86400, os.stat(p).st_mtime))   # opened three days ago
            self.assertEqual(strata.dig(t)[0][0].days, 3)

    def test_digging_twice_finds_the_same_ages(self):
        with tempfile.TemporaryDirectory() as t:
            put(f"{t}/album.zip", photo_zip(5), age=500)
            self.assertEqual([strata.dig(t)[0][0].days for _ in range(2)], [500, 500])

    def test_missing_folder(self):
        self.assertEqual(strata.dig("/nonexistent"), ([], 0, 0))


class Xdg(unittest.TestCase):
    def test_user_dirs(self):
        with tempfile.TemporaryDirectory() as t:
            dirs = home_with(t, turkish=True)
            self.assertEqual(xdg.user_dirs(t)["DOCUMENTS"], dirs["DOCUMENTS"])
            with open(f"{t}/.config/user-dirs.dirs", "a") as f:
                f.write('XDG_MUSIC_DIR="$HOME/"\n')      # "$HOME" means unset
            self.assertIsNone(xdg.user_dirs(t)["MUSIC"])
            put(f"{dirs['DOWNLOAD']}/song.mp3", age=10)
            steps, stay = plan.make(strata.dig(dirs["DOWNLOAD"])[0], xdg.user_dirs(t))
            self.assertEqual((steps, [f.name for f in stay]), ([], ["song.mp3"]))
        self.assertEqual(xdg.user_dirs("/nope")["DOWNLOAD"], "/nope/Downloads")
        self.assertEqual(xdg.tilde("/home/x/Belgeler", "/home/x"), "~/Belgeler")


class Plan(unittest.TestCase):
    def test_homes_and_settling(self):
        with tempfile.TemporaryDirectory() as t:
            dirs = home_with(t, turkish=True)
            dl = dirs["DOWNLOAD"]
            for name, age in (("a.pdf", 10), ("b.png", 10), ("c.stl", 10), ("d.py", 10), ("e.zip", 10),
                              ("fresh.pdf", 0)):
                put(f"{dl}/{name}", age=age)
            finds = strata.dig(dl)[0]
            steps, stay = plan.make(finds, xdg.user_dirs(t))
        to = {s.find.name: s.to for s in steps}
        self.assertEqual(to, {"a.pdf": dirs["DOCUMENTS"], "b.png": dirs["PICTURES"],
                              "c.stl": os.path.join(dirs["DOCUMENTS"], "cad")})
        self.assertEqual(sorted(f.name for f in stay), ["d.py", "e.zip", "fresh.pdf"])

    def test_documents_is_downloads(self):
        with tempfile.TemporaryDirectory() as t:
            home_with(t)
            with open(f"{t}/.config/user-dirs.dirs", "a") as f:
                f.write('XDG_DOCUMENTS_DIR="$HOME/Downloads"\n')
            put(f"{t}/Downloads/a.pdf", age=10)
            steps, stay = plan.make(strata.dig(f"{t}/Downloads")[0], xdg.user_dirs(t))
        self.assertEqual(steps, [])
