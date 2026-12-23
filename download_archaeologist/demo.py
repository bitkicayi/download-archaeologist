"""A made-up home in a temporary folder, with a downloads folder that has seen things.
The real code digs through it; --apply really moves and trashes, but only in there.
Everything is deleted when the command ends."""
from __future__ import annotations

import io
import os
import shutil
import tarfile
import tempfile
import time
import zipfile

DAY = 86400


def _pdf(title: str) -> bytes:
    return (b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n"
            b"2 0 obj << /Title (" + title.encode("latin-1", "replace") + b") >> endobj\n"
            b"trailer << /Root 1 0 R /Info 2 0 R >>\n%%EOF\n" + b"%" + b"x" * 40000 + b"\n")


def _docx(first: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f"<w:document><w:body><w:p><w:r><w:t>{first}</w:t></w:r></w:p>"
                                        "</w:body></w:document>")
    return buf.getvalue() + b"\0" * 20000


def _png(w=64, h=64) -> bytes:
    return (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + w.to_bytes(4, "big") + h.to_bytes(4, "big")
            + b"\x08\x02\x00\x00\x00" + b"\0" * 3000)


def _deb(control: str) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        info = tarfile.TarInfo("./control")
        info.size = len(control.encode())
        tar.addfile(info, io.BytesIO(control.encode()))
    out = b"!<arch>\n"
    for name, data in (("debian-binary", b"2.0\n"), ("control.tar.gz", buf.getvalue()), ("data.tar.gz", b"")):
        out += f"{name:<16}{0:<12}{0:<6}{0:<6}{100644:<8}{len(data):<10}`\n".encode() + data + b"\n" * (len(data) % 2)
    return out


def _photo_zip(n: int) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for i in range(1, n + 1):
            z.writestr(f"IMG_{4020 + i}.jpg", b"\xff\xd8\xff" + os.urandom(2000))
    return buf.getvalue()


# sizes the files pretend to have: sparse, so a 4.7 gb iso costs nothing on disk.
# zips and office files keep their real size (zip readers look for their directory at the very end).
SIZES = {'syllabus-fall-2024.pdf': 1258291, 'ubuntu-22.04.4-desktop-amd64.iso': 5046586572, 'Screenshot from 2025-03-02 22-14-51.png': 943718, 'motor_mount_v3.stl': 14680064, 'discord-0.0.71.deb': 100663296, 'ALES-2026-cikmis-sorular.pdf': 39845888, 'wedding-invitation.pdf': 2202009, 'voice-note-2026-11-02.m4a': 3565158, 'robot_arm_assembly.step': 23068672, 'lab-report-final.pdf': 3460300, 'lab-report-final (1).pdf': 3460300, 'bootcamp-certificate.pdf': 419430}

# (name, age in days, content)
FILES = [
    ("syllabus-fall-2024.pdf", 466, lambda: _pdf("CENG 213 Data Structures - Fall 2024 Syllabus")),
    ("ubuntu-22.04.4-desktop-amd64.iso", 512, lambda: b"\0" * 90000),
    ("internship-application.docx", 401, lambda: _docx("Dear Hiring Committee, I am writing to apply for")),
    ("lecture-photos.zip", 390, lambda: _photo_zip(23)),
    ("Screenshot from 2025-03-02 22-14-51.png", 390, lambda: _png(1920, 1080)),
    ("motor_mount_v3.stl", 380, lambda: b"solid motor_mount\n" + b"\0" * 60000),
    ("discord-0.0.71.deb", 370, lambda: _deb(
        "Package: discord\nVersion: 0.0.71\nDescription: Chat for Communities and Friends\n")),
    ("notes.txt", 200, lambda: "TODO: ask about the robot arm's gear ratio before friday\n".encode()),
    ("ALES-2026-cikmis-sorular.pdf", 41, lambda: _pdf("ALES 2026 Cikmis Sorular ve Cozumler")),
    ("wedding-invitation.pdf", 33, lambda: _pdf("You are invited")),
    ("voice-note-2026-11-02.m4a", 38, lambda: os.urandom(30000)),
    ("SG6010C_load_table.xlsx", 12, lambda: _docx("load table")),
    ("robot_arm_assembly.step", 9, lambda: b"ISO-10303-21;\n" + b"\0" * 50000),
    ("sim.py", 5, lambda: b'"""a tiny plant and an rl environment. no camera, just math."""\n'),
    ("lab-report-final.pdf", 2, lambda: _pdf("Lab 4: PID Tuning of a Ball Balancer")),
    ("lab-report-final (1).pdf", 2, lambda: _pdf("Lab 4: PID Tuning of a Ball Balancer")),
    ("bootcamp-certificate.pdf", 0, lambda: _pdf("Certificate of Completion")),
    ("firmware-v2.1.bin.crdownload", 0, lambda: b"\0" * 1000),
]
FOLDERS = ["ihale", "Homework2"]


class Site:
    def __init__(self):
        self.home = tempfile.mkdtemp(prefix="dig-site-")
        os.makedirs(os.path.join(self.home, ".config"))
        with open(os.path.join(self.home, ".config/user-dirs.dirs"), "w") as f:
            for key, name in (("DOWNLOAD", "Downloads"), ("DOCUMENTS", "Documents"), ("PICTURES", "Pictures"),
                              ("MUSIC", "Music"), ("VIDEOS", "Videos")):
                f.write(f'XDG_{key}_DIR="$HOME/{name}"\n')
        dl = os.path.join(self.home, "Downloads")
        os.makedirs(dl)
        now = time.time()
        for name, age, content in FILES:
            p = os.path.join(dl, name)
            with open(p, "wb") as f:
                f.write(content())
                if SIZES.get(name, 0) > f.tell():
                    f.truncate(SIZES[name])
            t = now - age * DAY - 3600
            os.utime(p, (t, t))
        for d in FOLDERS:
            os.makedirs(os.path.join(dl, d))

    def close(self):
        shutil.rmtree(self.home, ignore_errors=True)
