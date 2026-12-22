"""The dig itself: what each file is, how deep it lies (how long nobody touched it), and
whether a zip is really a pile of photos that would rather be a pdf."""
from __future__ import annotations

import os
import time
import zipfile
from dataclasses import asdict, dataclass

from .quiet import open_quietly

KINDS: dict[str, set[str]] = {
    "document": {"pdf", "doc", "docx", "odt", "rtf", "txt", "md", "xls", "xlsx", "ods", "csv", "ppt", "pptx",
                 "odp", "epub", "tex", "djvu"},
    "image": {"png", "jpg", "jpeg", "gif", "webp", "heic", "heif", "bmp", "tif", "tiff", "svg"},
    "audio": {"mp3", "m4a", "wav", "ogg", "flac", "opus", "aac"},
    "video": {"mp4", "mkv", "mov", "webm", "avi", "m4v"},
    "cad": {"stl", "step", "stp", "sldprt", "sldasm", "slddrw", "iges", "igs", "3mf", "obj", "f3d", "dxf",
            "fcstd", "scad", "gcode"},
    "code": {"py", "ipynb", "ino", "c", "cpp", "h", "hpp", "js", "ts", "json", "yaml", "yml", "xml", "sh",
             "html", "css", "toml", "ini"},
    "archive": {"zip", "rar", "7z", "tar", "gz", "tgz", "xz", "bz2", "zst"},
    "installer": {"deb", "rpm", "appimage", "flatpak", "flatpakref", "snap", "iso", "img", "exe", "msi", "run",
                  "dmg"},
}
PARTIAL = {"part", "crdownload", "download", "partial", "opdownload"}
PHOTO_EXT = {"png", "jpg", "jpeg", "webp", "heic", "heif", "bmp", "tif", "tiff"}

LAYERS = [("week", 7), ("month", 31), ("year", 365), ("older", None)]


def ext_of(name: str) -> str:
    base = name.lower()
    for double in (".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst"):
        if base.endswith(double):
            return "tar"
    return base.rsplit(".", 1)[1] if "." in base.strip(".") else ""


def kind_of(name: str) -> str:
    e = ext_of(name)
    for k, exts in KINDS.items():
        if e in exts:
            return k
    return "other"


def layer_of(days: int) -> str:
    for name, limit in LAYERS:
        if limit is None or days < limit:
            return name
    return "older"


def zip_photos(path: str) -> int:
    """How many photos a zip holds, if it is mostly photos (paper-exorcist food). 0 otherwise."""
    try:
        with open_quietly(path) as f, zipfile.ZipFile(f) as z:
            names = [n for n in z.namelist() if not n.endswith("/") and "__MACOSX" not in n
                     and not os.path.basename(n).startswith(".")]
    except Exception:            # a damaged zip can raise nearly anything, and one must not stop the dig
        return 0
    photos = [n for n in names if ext_of(n) in PHOTO_EXT]
    return len(photos) if photos and len(photos) >= 0.8 * len(names) else 0


@dataclass
class Find:
    path: str
    name: str
    kind: str
    size: int
    days: int            # since anyone opened or changed it
    layer: str
    photos: int = 0      # zips only: photos inside, when it's mostly photos
    copy_of: str = ""    # the name of the find this one repeats, byte for byte (twins.mark)

    def as_json(self):
        return asdict(self)


def dig(downloads: str, now: float | None = None) -> tuple[list[Find], int, int]:
    """Top-level files of the downloads folder, oldest layer first.
    Returns (finds, folders left alone, downloads still in progress)."""
    now = time.time() if now is None else now
    finds, folders, partial = [], 0, 0
    try:
        entries = list(os.scandir(downloads))
    except OSError:
        return [], 0, 0
    for e in entries:
        try:
            if e.is_dir(follow_symlinks=False):
                folders += 1
                continue
            if not e.is_file(follow_symlinks=False) or e.name.startswith("."):
                continue
            st = e.stat(follow_symlinks=False)
        except OSError:
            continue
        if ext_of(e.name) in PARTIAL:
            partial += 1
            continue
        days = max(0, int((now - max(st.st_atime, st.st_mtime)) // 86400))
        k = kind_of(e.name)
        f = Find(e.path, e.name, k, st.st_size, days, layer_of(days))
        if k == "archive" and ext_of(e.name) == "zip":
            f.photos = zip_photos(e.path)
        finds.append(f)
    finds.sort(key=lambda f: (-f.days, f.name.lower()))
    return finds, folders, partial
