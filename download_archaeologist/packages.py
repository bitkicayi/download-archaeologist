"""What a .deb says it is: the name, version and description in its control file.
Read with the standard library, except zstd ones (ubuntu's own), which dpkg-deb has to open."""
from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import tarfile
from dataclasses import dataclass

from .quiet import open_quietly

_MAX = 4 * 1024 * 1024
_NAME = re.compile(r"[a-z0-9][a-z0-9+.-]*")


@dataclass
class Package:
    name: str
    version: str
    about: str = ""


def _fields(control: str) -> Package | None:
    f = dict(re.findall(r"^([A-Za-z-]+):[ \t]*(.*)$", control, re.M))
    name, version = f.get("Package", "").strip(), f.get("Version", "").strip()
    # the name goes on a command line later, and the file came from the internet
    return Package(name, version, f.get("Description", "").strip()) if version and _NAME.fullmatch(name) else None


def _control_member(f) -> tuple[str, bytes] | None:
    """(name, bytes) of control.tar.* in the ar archive a .deb is."""
    if f.read(8) != b"!<arch>\n":
        return None
    for _i in range(4):                         # debian-binary, control.tar.*, data.tar.*
        head = f.read(60)
        if len(head) < 60 or head[58:] != b"`\n":
            return None
        name, n = head[:16].decode("ascii", "replace").strip().rstrip("/"), int(head[48:58])
        if name.startswith("control.tar"):
            return (name, f.read(n)) if n <= _MAX else None
        f.seek(n + n % 2, io.SEEK_CUR)
    return None


def read(path: str) -> Package | None:
    try:
        with open_quietly(path) as f:
            member = _control_member(f)
            if not member:
                return None
            name, data = member
            if name.endswith(".zst"):
                if not shutil.which("dpkg-deb"):
                    return None
                os.lseek(f.fileno(), 0, os.SEEK_SET)        # dpkg-deb gets the descriptor, not python's buffer
                r = subprocess.run(["dpkg-deb", "-f", "-", "Package", "Version", "Description"], stdin=f,
                                   capture_output=True, timeout=10)
                return _fields(r.stdout.decode("utf-8", "replace"))
        with tarfile.open(fileobj=io.BytesIO(data), mode="r|*") as tar:
            for m in tar:
                if m.name in ("./control", "control") and m.isfile():
                    return _fields(tar.extractfile(m).read(64 * 1024).decode("utf-8", "replace"))
    except Exception:            # a damaged archive can make tarfile raise nearly anything
        return None
    return None


def installed_version(name: str) -> str | None:
    """The version of the package this machine has, or None: not installed, or not a dpkg machine."""
    try:
        r = subprocess.run(["dpkg-query", "-W", "-f", "${db:Status-Status} ${Version}\n", name],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    for line in r.stdout.splitlines():          # one line per architecture
        status, _space, version = line.partition(" ")
        if status == "installed":
            return version
    return None


def is_older(a: str, b: str) -> bool:
    """Whether version a comes before b, the way dpkg counts (1.9 before 1.10, 2.0~rc1 before 2.0)."""
    return subprocess.run(["dpkg", "--compare-versions", a, "lt", b], capture_output=True, timeout=10).returncode == 0


def verdict(path: str) -> tuple[str, str] | None:
    """("same" | "newer" | "older", installed version): what this machine has, next to what the .deb brings."""
    p = read(path)
    have = installed_version(p.name) if p else None
    if not have:
        return None
    if have == p.version:
        return "same", have
    return ("older" if is_older(have, p.version) else "newer"), have
