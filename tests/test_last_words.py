import io
import os
import shutil
import subprocess
import tempfile
import time
import unittest
import zipfile

from download_archaeologist import demo, last_words
from tests.helpers import put


def office(core_title=None, first=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        if core_title is not None:
            z.writestr("docProps/core.xml", f"<cp:coreProperties><dc:title>{core_title}</dc:title></cp:coreProperties>")
        if first is not None:
            z.writestr("word/document.xml", '<w:document><w:body><w:p><w:pPr/></w:p><w:p><w:r><w:t xml:space="p">'
                                            f'{first[:5]}</w:t></w:r><w:r><w:t>{first[5:]}</w:t></w:r></w:p></w:body></w:document>')
    return buf.getvalue()


def zipped(**members):
    """zipped(content_xml="…"): a zip with content.xml in it. __ is a slash."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in members.items():
            z.writestr(name.replace("__", "/").replace("_xml", ".xml"), text)
    return buf.getvalue()


class Words(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def of(self, name, data):
        return last_words.of(put(os.path.join(self.d, name), data))

    def test_pdf_titles(self):
        self.assertEqual(self.of("a.pdf", b"%PDF-1.4\n<< /Title (Lab 4: PID \\(Tuning\\)) >>"), "Lab 4: PID (Tuning)")
        utf16 = "Sınav Giriş".encode("utf-16-be")
        octal = "".join(f"\\{b:03o}" for b in b"\xfe\xff" + utf16).encode()
        self.assertEqual(self.of("b.pdf", b"<< /Title (" + octal + b") >>"), "Sınav Giriş")
        self.assertEqual(self.of("c.pdf", b"<< /Title <FEFF0041004C00450053> >>"), "ALES")

    def test_pdf_title_that_only_repeats_the_name_says_nothing(self):
        self.assertIsNone(self.of("deneme.pdf", b"<< /Title (deneme) >>"))
        self.assertIsNone(self.of("RAPOR_SORU2.pdf", b"<< /Title (RAPOR_SORU2.md) >>"))
        self.assertIsNone(self.of("x.pdf", b"<< /Title (Microsoft Word - x.docx) >>"))
        self.assertIsNone(self.of("y.pdf", b"<< /Title ((anonymous)) >>"))

    def test_office(self):
        self.assertEqual(self.of("a.docx", office("PondEyes Radar Report")), "PondEyes Radar Report")
        self.assertEqual(self.of("b.docx", office(first="Dear committee,")), "Dear committee,")
        self.assertEqual(self.of("c.docx", office("c", first="the real words")), "the real words")

    def test_word_paragraphs_with_attributes_and_field_codes(self):
        doc = ('<w:p w:rsidR="00A1"/><w:p w:rsidR="00A2"><w:instrText xml:space="preserve"> TOC \\o </w:instrText></w:p>'
               '<w:p w:rsidR="00A3"><w:t>Q&amp;A</w:t></w:p>')
        self.assertEqual(self.of("a.docx", zipped(word__document_xml=doc)), "Q&A")

    def test_opendocument(self):
        body = '<text:p text:style-name="P1"/><text:h>Methods <text:span>&amp; tools</text:span></text:h><text:p>x</text:p>'
        meta = "<office:meta><dc:title>Thesis draft</dc:title></office:meta>"
        self.assertEqual(self.of("a.odt", zipped(meta_xml=meta, content_xml=body)), "Thesis draft")
        self.assertEqual(self.of("b.odt", zipped(meta_xml="<office:meta/>", content_xml=body)), "Methods & tools")
        table = ('<office:spreadsheet><table:table table:name="Budget"><text:p>42</text:p></table:table>'
                 '<table:table table:name="2026"/></office:spreadsheet>')
        self.assertEqual(self.of("c.ods", zipped(content_xml=table)), "sheets: Budget, 2026")

    def test_slides(self):
        slide = "<a:p><a:endParaRPr/></a:p><a:p><a:r><a:t>Ball </a:t></a:r><a:r><a:t>Balancer</a:t></a:r></a:p>"
        self.assertEqual(self.of("a.pptx", zipped(ppt__slides__slide1_xml=slide)), "Ball Balancer")

    def test_text_skips_noise(self):
        self.assertEqual(self.of("a.md", b"\n# Weekly report\nmore"), "Weekly report")
        self.assertEqual(self.of("b.py", b'#!/usr/bin/env python3\nimport os\n"""a tiny sim"""\n'), '"""a tiny sim"""')

    def test_zip_and_png(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("IMG_1.jpg", b"x")
            z.writestr("notes.txt", b"x")
        self.assertEqual(self.of("a.zip", buf.getvalue()), "2 files (1 photos): IMG_1.jpg, notes.txt")
        png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + (1920).to_bytes(4, "big") + (1080).to_bytes(4, "big")
        self.assertEqual(self.of("s.png", png), "1920×1080")

    def test_epub(self):
        box = '<rootfile full-path="OEBPS/book.opf" media-type="x"/>'
        opf = '<dc:title id="t">Kürk Mantolu Madonna</dc:title><dc:creator opf:role="aut">Sabahattin Ali</dc:creator>'
        self.assertEqual(self.of("a.epub", zipped(**{"META-INF__container_xml": box, "OEBPS__book.opf": opf})),
                         "Kürk Mantolu Madonna · Sabahattin Ali")
        self.assertIsNone(self.of("b.epub", zipped(**{"META-INF__container_xml": box})))

    def test_mp3(self):
        def tag(version, *frames):
            body = b""
            for key, text in frames:
                n = len(text)
                body += key + (n.to_bytes(3, "big") if version == 2 else n.to_bytes(4, "big") + b"\0\0") + text
            n = len(body)
            return b"ID3" + bytes([version, 0, 0, 0, 0, n >> 7, n & 127]) + body + b"\0" * 20 + b"\xff\xfb"
        words = b"\x01" + "Köründe".encode("utf-16")
        self.assertEqual(self.of("a.mp3", tag(3, (b"TIT2", words), (b"TPE1", b"\x00Baris"))), "Baris - Köründe")
        self.assertEqual(self.of("b.mp3", tag(4, (b"TIT2", b"\x03" + "Dönence\0x".encode()))), "Dönence")
        self.assertEqual(self.of("c.mp3", tag(2, (b"TP1", b"\x00A"), (b"TT2", b"\x00B"))), "A - B")
        old = b"\xff\xfb" * 100 + b"TAG" + b"Song".ljust(30, b"\0") + b"Singer".ljust(30) + b"\0" * 65
        self.assertEqual(self.of("d.mp3", old), "Singer - Song")
        self.assertIsNone(self.of("e.mp3", b"\xff\xfb" * 100))

    def test_jpg(self):
        def exif(order, sign):
            n = lambda v, k: v.to_bytes(k, order)  # noqa: E731
            ifd0 = n(1, 2) + n(0x8769, 2) + n(4, 2) + n(1, 4) + n(26, 4) + n(0, 4)
            sub = n(1, 2) + n(0x9003, 2) + n(2, 2) + n(20, 4) + n(44, 4) + n(0, 4)
            tiff = sign + n(42, 2) + n(8, 4) + ifd0 + sub + b"2024:05:03 14:22:10\0"
            return b"\xff\xe1" + (len(tiff) + 8).to_bytes(2, "big") + b"Exif\0\0" + tiff
        frame = b"\xff\xc0\x00\x11\x08" + (3024).to_bytes(2, "big") + (4032).to_bytes(2, "big") + b"\0" * 20
        for order, sign in (("little", b"II"), ("big", b"MM")):
            self.assertEqual(self.of("a.jpg", b"\xff\xd8" + exif(order, sign) + frame), "4032×3024, 2024-05-03 14:22")
        self.assertEqual(self.of("b.jpeg", b"\xff\xd8" + frame), "4032×3024")
        self.assertIsNone(self.of("c.jpg", b"\xff\xd8" + exif("little", b"II")[:30]))

    def test_deb(self):
        good = demo._deb("Package: toy\nVersion: 1.2-3\nDescription: a toy, really\n long part\n")
        self.assertEqual(self.of("a.deb", good), "toy 1.2-3: a toy, really")
        self.assertIsNone(self.of("b.deb", good[:150]))
        self.assertIsNone(self.of("c.deb", demo._deb("Package: --purge\nVersion: 1\n")))    # not a name, an option

    @unittest.skipUnless(shutil.which("dpkg-deb"), "needs dpkg-deb")
    def test_real_debs_whatever_they_are_packed_with(self):
        put(f"{self.d}/t/DEBIAN/control", b"Package: toy\nVersion: 1.2-3\nArchitecture: all\nMaintainer: x <x@y>\n"
                                          b"Description: a toy\n")
        os.chmod(f"{self.d}/t/DEBIAN", 0o755)
        for z in ("gzip", "xz", "zstd", "none"):
            deb = f"{self.d}/{z}.deb"
            if subprocess.run(["dpkg-deb", f"-Z{z}", "--build", f"{self.d}/t", deb], capture_output=True).returncode:
                continue                                        # debian's own dpkg didn't always know zstd
            os.utime(deb, (time.time() - 400 * 86400,) * 2)
            before = os.stat(deb).st_atime
            self.assertEqual(last_words.of(deb), "toy 1.2-3: a toy", z)
            self.assertEqual(os.stat(deb).st_atime, before, z)

    def test_broken_files_say_nothing_and_never_raise(self):
        for name in ("a.pdf", "b.docx", "c.zip", "d.png", "e.txt", "f.bin", "g.odt", "h.mp3", "i.jpg", "j.epub", "k.deb"):
            for junk in (b"", b"\x00\xff" * 3,
                         b"ID3\x03\x00\x40\x7f\x7f\x7f\x7f\x00", b"\xff\xd8\xff\xe1\x00\x10Exif\0\0II*\0\xff"):
                self.assertIsNone(self.of(name, junk), (name, junk))
        self.assertIsNone(last_words.of(os.path.join(self.d, "missing.pdf")))

    def test_last_words_cannot_drive_the_terminal(self):
        self.assertEqual(self.of("a.txt", b"hello \x1b[2J\x07world"), "hello [2Jworld")

    def test_long_words_are_clipped(self):
        self.assertTrue(self.of("a.txt", b"word " * 100).endswith("…"))

    def test_listening_does_not_count_as_opening(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("IMG_1.jpg", b"x")
        for name, data in (("old.pdf", b"<< /Title (Old Syllabus) >>"), ("old.docx", office(first="Dear committee,")),
                           ("old.zip", buf.getvalue())):
            with self.subTest(name):
                p = put(os.path.join(self.d, name), data, age=400)
                before = os.stat(p).st_atime
                self.assertIsNotNone(last_words.of(p))
                self.assertEqual(os.stat(p).st_atime, before)
                self.assertLess(before, time.time() - 300 * 86400)
