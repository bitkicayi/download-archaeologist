"""Finds that are the same file twice: byte for byte, whatever they're called.
Only files of the same size are read at all, and most of those part ways in the first few kb."""
from __future__ import annotations

import hashlib
import os
import re
from collections import defaultdict

from .quiet import open_quietly
from .strata import Find

_HEAD = 64 * 1024
# what browsers and file managers call the second one: "a (1).pdf", "a - Copy.pdf", "a (kopya).pdf"
_COPY_NAME = re.compile(r"(\(\d+\)|\bcopy( \d+)?\)?|\bkopya(sı)?( \d+)?\)?)$", re.I)


def _digest(path: str, limit: int | None = None) -> str:
    h = hashlib.sha256()
    with open_quietly(path) as f:
        if limit:
            h.update(f.read(limit))
        else:
            while chunk := f.read(1024 * 1024):
                h.update(chunk)
    return h.hexdigest()


def _split(group: list[Find], key) -> list[list[Find]]:
    """The parts of the group that agree on key, two or more to a part. Unreadable files are nobody's twin."""
    parts = defaultdict(list)
    for f in group:
        try:
            parts[key(f)].append(f)
        except OSError:
            continue
    return [p for p in parts.values() if len(p) > 1]


def _originality(f: Find):
    """Sorts the original first: no "(1)" in its name, then the shorter name."""
    stem = os.path.splitext(f.name)[0].strip()
    return bool(_COPY_NAME.search(stem)), len(f.name), f.name


def mark(finds: list[Find]) -> list[Find]:
    """Sets copy_of on every find that repeats another one, and returns those."""
    copies = []
    for same_size in _split([f for f in finds if f.size], lambda f: f.size):
        for same_start in _split(same_size, lambda f: _digest(f.path, _HEAD)):
            groups = [same_start] if same_start[0].size <= _HEAD else _split(same_start, lambda f: _digest(f.path))
            for twins in groups:
                original, *rest = sorted(twins, key=_originality)
                for f in rest:
                    f.copy_of = original.name
                copies += rest
    return copies
