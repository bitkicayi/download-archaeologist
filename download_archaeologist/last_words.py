"""A file's last words: the first thing it would say if you opened it, without opening it for real.
Title or first line of text, a pdf's /Title, an office file's title or first paragraph, a zip's contents,
who sings an mp3, when a photo was taken, what a .deb installs.
Every reader is bounded (a few hundred kb at most) and never raises."""
from __future__ import annotations

import html
import os
import re
import zipfile

from . import packages
from .quiet import open_quietly
from .strata import PHOTO_EXT, ext_of

_MAX = 256 * 1024
_SPACE = re.compile(r"\s+")
_CONTROL = re.compile(r"[\x00-\x08\x0e-\x1f\x7f-\x9f]")      # last words don't get to drive the terminal


def _clip(s: str, n: int = 90) -> str:
    s = _SPACE.sub(" ", _CONTROL.sub("", s)).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _read(path: str, n: int = _MAX, tail: bool = False) -> bytes:
    with open_quietly(path) as f:
        if tail:
            size = os.fstat(f.fileno()).st_size
            f.seek(max(0, size - n))
        return f.read(n)


def _text(path: str) -> str | None:
    raw = _read(path, 16 * 1024)
    if b"\x00" in raw:
        return None                                         # binary wearing a .txt
    data = raw.decode("utf-8", errors="replace")
    if data.count("\ufffd") > 2:
        return None
    for line in data.splitlines():
        line = line.strip()
        if line.startswith("#!"):
            continue
        line = line.lstrip("#").strip()
        if line and not line.startswith(("{", "[", "<?xml", "import ", "from ")):
            return _clip(line)
    return None


_ESC = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}


def _pdf_unescape(raw: bytes) -> bytes:
    """A pdf literal string: \\n and friends, \\( \\) \\\\, and octal \\ddd (utf-16 titles are often all octal)."""
    out, i = bytearray(), 0
    while i < len(raw):
        c = raw[i]
        if c != 0x5C or i + 1 == len(raw):
            out.append(c)
            i += 1
            continue
        n = raw[i + 1]
        if 0x30 <= n <= 0x37:
            j = i + 1
            while j < len(raw) and j < i + 4 and 0x30 <= raw[j] <= 0x37:
                j += 1
            out.append(int(raw[i + 1:j], 8) & 0xFF)
            i = j
        elif n in (0x0A, 0x0D):                          # line continuation
            i += 2
        else:
            out.append(_ESC.get(n, n))
            i += 2
    return bytes(out)


def _balanced(chunk: bytes, i: int) -> bytes:
    """The inside of a pdf literal string starting at i: parentheses may nest if they balance."""
    depth, j = 1, i
    while j < len(chunk):
        c = chunk[j]
        if c == 0x5C:
            j += 2
            continue
        if c == 0x28:
            depth += 1
        elif c == 0x29:
            depth -= 1
            if depth == 0:
                return chunk[i:j]
        j += 1
    return chunk[i:j]


def _pdf_string(raw: bytes) -> str:
    if raw.startswith(b"\xfe\xff"):                       # utf-16be with bom
        return raw[2:].decode("utf-16-be", errors="replace")
    return raw.decode("latin-1")


def _says_more_than(title: str, path: str) -> bool:
    """A title that only repeats the file name ("deneme" in deneme.pdf) says nothing new."""
    norm = lambda s: re.sub(r"[\W_]+", "", s.lower())   # noqa: E731
    stem = os.path.splitext(os.path.basename(path))[0]
    t = norm(re.sub(r"\.(md|docx?|txt|tex|html?|pages)$", "", title.strip(), flags=re.I))
    return bool(t) and t != norm(stem) and not title.lower().startswith(("microsoft word", "untitled", "(anonymous)", "anonymous"))


def _pdf(path: str) -> str | None:
    for chunk in (_read(path, _MAX), _read(path, _MAX, tail=True)):
        t = None
        m = re.search(rb"/Title\s*\(", chunk)
        if m:
            t = _pdf_string(_pdf_unescape(_balanced(chunk, m.end())))
        else:
            m = re.search(rb"/Title\s*<([0-9A-Fa-f\s]+)>", chunk)
            if m:
                try:
                    t = _pdf_string(bytes.fromhex(m.group(1).decode().replace(" ", "")))
                except ValueError:
                    t = None
        if t:
            t = _clip(t.replace("\x00", ""))
            return t if _says_more_than(t, path) else None
    return None


def _member(z: zipfile.ZipFile, name: str) -> str:
    """The start of a file in a zip, as text. "" if it isn't there. Never unpacks more than _MAX."""
    try:
        with z.open(name) as f:
            return f.read(_MAX).decode("utf-8", errors="replace")
    except KeyError:
        return ""


def _plain(xml: str) -> str:
    """The words between the tags."""
    return _SPACE.sub(" ", html.unescape(re.sub(r"<[^>]*>", "", xml))).strip()


def _first(pattern: str, xml: str) -> str | None:
    """The first match that has any words in it. The pattern's last group is the xml around them."""
    for m in re.finditer(pattern, xml, re.S):
        words = _plain(m[m.re.groups])
        if words:
            return _clip(words)
    return None


def _sheets(names: list[str]) -> str | None:
    if not names:
        return None
    return _clip("sheets: " + ", ".join(html.unescape(n) for n in names[:4]) + (" …" if len(names) > 4 else ""))


def _office(path: str) -> str | None:
    """docx, xlsx, pptx and their opendocument cousins: the title, else the first words, else the sheets."""
    with open_quietly(path) as raw, zipfile.ZipFile(raw) as z:
        title = _first(r"<dc:title>([^<]+)</dc:title>", _member(z, "docProps/core.xml") or _member(z, "meta.xml"))
        if title and _says_more_than(title, path):
            return title
        content = _member(z, "content.xml")
        if "<office:spreadsheet" in content:
            return _sheets(re.findall(r'<table:table [^>]*table:name="([^"]+)"', content))
        # empty paragraphs and field codes (a table of contents, a page number) aren't words
        doc = re.sub(r"<w:p(?: [^>]*)?/>|<w:instrText.*?</w:instrText>", "", _member(z, "word/document.xml"), flags=re.S)
        return (_first(r"<w:p(?: [^>]*)?>(.*?)</w:p>", doc)
                or _first(r"<a:p>(.*?)</a:p>", _member(z, "ppt/slides/slide1.xml"))
                or _first(r"<text:(p|h)(?: [^>]*)?(?<!/)>(.*?)</text:\1>", content)
                or _sheets(re.findall(r'<sheet [^>]*name="([^"]+)"', _member(z, "xl/workbook.xml"))))


def _zip(path: str) -> str | None:
    with open_quietly(path) as raw, zipfile.ZipFile(raw) as z:
        names = [n for n in z.namelist() if not n.endswith("/") and "__MACOSX" not in n]
    if not names:
        return None
    photos = sum(1 for n in names if ext_of(n) in PHOTO_EXT)
    sample = ", ".join(os.path.basename(n) for n in names[:3]) + (" …" if len(names) > 3 else "")
    return _clip(f"{len(names)} files ({photos} photos): {sample}" if photos else f"{len(names)} files: {sample}")


def _png(path: str) -> str | None:
    head = _read(path, 32)
    if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) >= 24:
        return f"{int.from_bytes(head[16:20], 'big')}×{int.from_bytes(head[20:24], 'big')}"
    return None


def _epub(path: str) -> str | None:
    with open_quietly(path) as raw, zipfile.ZipFile(raw) as z:
        m = re.search(r'full-path="([^"]+)"', _member(z, "META-INF/container.xml"))
        opf = _member(z, html.unescape(m[1])) if m else ""
    title, author = (_first(rf"<dc:{tag}(?: [^>]*)?>([^<]+)</dc:{tag}>", opf) for tag in ("title", "creator"))
    return _clip(" · ".join(x for x in (title, author) if x)) or None


def _id3_text(raw: bytes) -> str:
    codec = {0: "latin-1", 1: "utf-16", 2: "utf-16-be", 3: "utf-8"}.get(raw[0] if raw else None)
    return raw[1:].decode(codec, errors="replace").lstrip("\0").split("\0")[0].strip() if codec else ""


def _synchsafe(b: bytes) -> int:
    n = 0
    for x in b:
        n = n << 7 | x & 0x7F
    return n


def _mp3(path: str) -> str | None:
    """Artist - title, from the id3v2 tag at the start or the old id3v1 one at the very end."""
    data = _read(path)
    found: dict[str, str] = {}
    if data[:3] == b"ID3" and len(data) > 10 and data[3] in (2, 3, 4):
        version, flags, end = data[3], data[5], 10 + _synchsafe(data[6:10])
        id_len, head = (3, 6) if version == 2 else (4, 10)
        i = 10
        if flags & 0x40 and version > 2:                    # an extended header, to step over
            i += _synchsafe(data[10:14]) if version == 4 else 4 + int.from_bytes(data[10:14], "big")
        while i + head < min(end, len(data)) and data[i]:
            size = data[i + id_len:i + 2 * id_len]
            n = _synchsafe(size) if version == 4 else int.from_bytes(size, "big")
            body = data[i + head:i + head + n]
            if flags & 0x80:                                # "unsynchronised": a 0 was slipped in after every ff
                body = body.replace(b"\xff\x00", b"\xff")
            key = {b"TP1": "artist", b"TPE1": "artist", b"TT2": "title", b"TIT2": "title"}.get(data[i:i + id_len])
            if key:
                found[key] = _id3_text(body)
            i += head + n
    if not found.get("title"):
        tail = _read(path, 128, tail=True)
        if tail[:3] == b"TAG":
            old = [tail[a:a + 30].split(b"\0")[0].decode("latin-1").strip() for a in (3, 33)]
            found = {"title": old[0], "artist": old[1]}
    title = found.get("title")
    return _clip(" - ".join(x for x in (found.get("artist"), title) if x)) if title else None


def _exif_date(tiff: bytes) -> str | None:
    """DateTimeOriginal ("2024:05:03 14:22:10") as 2024-05-03 14:22, or the plain DateTime."""
    order = {b"II": "little", b"MM": "big"}.get(tiff[:2])
    if not order:
        return None

    def num(at, n):
        return int.from_bytes(tiff[at:at + n], order)

    def tags(at):
        """{tag: where its 4-byte value is}"""
        return {num(e, 2): e + 8 for e in range(at + 2, min(at + 2 + 12 * num(at, 2), len(tiff)), 12)}
    ifd0 = tags(num(4, 4))
    exif = tags(num(ifd0[0x8769], 4)) if 0x8769 in ifd0 else {}
    for value in (exif.get(0x9003), ifd0.get(0x0132)):
        if value:
            at = num(value, 4)
            m = re.match(rb"([12]\d{3}):(\d\d):(\d\d) (\d\d:\d\d)", tiff[at:at + 20])
            if m:
                return "{}-{}-{} {}".format(*(x.decode() for x in m.groups()))
    return None


def _jpg(path: str) -> str | None:
    """Its size, and when it was taken if the camera wrote that down."""
    data = _read(path)
    if data[:2] != b"\xff\xd8":
        return None
    size = taken = None
    i = 2
    while i + 9 < len(data) and data[i] == 0xFF and data[i + 1] != 0xDA:        # until the picture itself starts
        marker, n = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
        if marker == 0xE1 and data[i + 4:i + 10] == b"Exif\0\0":
            taken = taken or _exif_date(data[i + 10:i + 2 + n])
        elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            size = f"{int.from_bytes(data[i + 7:i + 9], 'big')}×{int.from_bytes(data[i + 5:i + 7], 'big')}"
            break
        i += 2 + n
    return ", ".join(x for x in (size, taken) if x) or None


def _deb(path: str) -> str | None:
    p = packages.read(path)
    return _clip(f"{p.name} {p.version}" + (f": {p.about}" if p.about else "")) if p else None


def of(path: str) -> str | None:
    e = ext_of(os.path.basename(path))
    try:
        if e in ("txt", "md", "csv", "py", "ino", "c", "cpp", "h", "js", "ts", "sh", "yaml", "yml", "toml", "ini"):
            return _text(path)
        if e == "pdf":
            return _pdf(path)
        if e in ("docx", "xlsx", "pptx", "odt", "ods", "odp"):
            return _office(path)
        if e == "zip":
            return _zip(path)
        if e == "png":
            return _png(path)
        if e in ("jpg", "jpeg"):
            return _jpg(path)
        if e == "epub":
            return _epub(path)
        if e == "mp3":
            return _mp3(path)
        if e == "deb":
            return _deb(path)
    except Exception:       # a damaged file can make zipfile, tarfile and friends raise nearly anything
        return None
    return None
