"""Opening a find without leaving footprints: its age is the last time *you* opened it, not us."""
from __future__ import annotations

import os
from typing import BinaryIO


def open_quietly(path: str) -> BinaryIO:
    """The file, for reading, with its access time left alone. Every read of a find goes through here;
    zipfile and friends take the open file, never the path."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOATIME", 0))
    except PermissionError:                     # somebody else's file: only its owner may read without a trace
        fd = os.open(path, os.O_RDONLY)
    return os.fdopen(fd, "rb")
