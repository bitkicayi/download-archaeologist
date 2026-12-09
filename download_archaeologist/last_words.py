"""A file's last words: the first thing it would say if you opened it, without opening it for real.
Title or first line of text, a pdf's /Title, an office file's title or first paragraph, a zip's contents.
Every reader is bounded (a few hundred kb at most) and never raises."""
from __future__ import annotations

import os
import re
import zipfile

from .strata import PHOTO_EXT, ext_of

_MAX = 256 * 1024
_SPACE = re.compile(r"\s+")


def _clip(s: str, n: int = 90) -> str:
    s = _SPACE.sub(" ", s).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _read(path: str, n: int = _MAX, tail: bool = False) -> bytes:
    try:
        # O_NOATIME: reading its last words must not count as you opening it
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOATIME", 0))
    except PermissionError:
        fd = os.open(path, os.O_RDONLY)
    with os.fdopen(fd, "rb") as f:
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


def _office(path: str) -> str | None:
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if "docProps/core.xml" in names:
                core = z.read("docProps/core.xml")[:_MAX].decode("utf-8", errors="replace")
                m = re.search(r"<dc:title>([^<]+)</dc:title>", core)
                if m and _says_more_than(m.group(1), path):
                    return _clip(m.group(1))
            if "word/document.xml" in names:
                with z.open("word/document.xml") as f:
                    doc = f.read(_MAX).decode("utf-8", errors="replace")
                for para in re.findall(r"<w:p[ >].*?</w:p>", doc, re.S):
                    words = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", para)).strip()
                    if words:
                        return _clip(words)
            if "xl/workbook.xml" in names:
                wb = z.read("xl/workbook.xml")[:_MAX].decode("utf-8", errors="replace")
                sheets = re.findall(r'<sheet [^>]*name="([^"]+)"', wb)
                if sheets:
                    return _clip("sheets: " + ", ".join(sheets[:4]) + (" …" if len(sheets) > 4 else ""))
    except (OSError, zipfile.BadZipFile, KeyError, ValueError):
        return None
    return None


def _zip(path: str) -> str | None:
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if not n.endswith("/") and "__MACOSX" not in n]
    except (OSError, zipfile.BadZipFile, ValueError):
        return None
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


def of(path: str) -> str | None:
    e = ext_of(os.path.basename(path))
    try:
        if e in ("txt", "md", "csv", "py", "ino", "c", "cpp", "h", "js", "ts", "sh", "yaml", "yml", "toml", "ini"):
            return _text(path)
        if e == "pdf":
            return _pdf(path)
        if e in ("docx", "xlsx", "pptx"):
            return _office(path)
        if e == "zip":
            return _zip(path)
        if e == "png":
            return _png(path)
    except (OSError, ValueError):
        return None
    return None
