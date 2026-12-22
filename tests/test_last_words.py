import io
import os
import tempfile
import time
import unittest
import zipfile

from download_archaeologist import last_words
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

    def test_broken_files_say_nothing_and_never_raise(self):
        for name in ("a.pdf", "b.docx", "c.zip", "d.png", "e.txt", "f.bin", "g.odt"):
            self.assertIsNone(self.of(name, b"\x00\xff" * 3))
        self.assertIsNone(last_words.of(os.path.join(self.d, "missing.pdf")))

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
