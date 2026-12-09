"""Where each find belongs. Documents to the documents folder, photos to pictures, and so on;
cad files get a shelf of their own inside documents. Code, archives, installers and the
unknown stay where they are: those are better judged one by one (`interview`)."""
from __future__ import annotations

import os
from dataclasses import dataclass

from .strata import Find

HOME_OF = {"document": ("DOCUMENTS", ""), "image": ("PICTURES", ""), "audio": ("MUSIC", ""),
           "video": ("VIDEOS", ""), "cad": ("DOCUMENTS", "cad")}


@dataclass
class Step:
    find: Find
    to: str           # the directory


def destination(find: Find, dirs: dict[str, str]) -> str | None:
    if find.kind not in HOME_OF:
        return None
    key, sub = HOME_OF[find.kind]
    base = dirs.get(key)
    if not base or os.path.realpath(base) == os.path.realpath(dirs["DOWNLOAD"]):
        return None                       # documents *is* the downloads folder here: nowhere to go
    return os.path.join(base, sub) if sub else base


def make(finds: list[Find], dirs: dict[str, str], settle: int = 1) -> tuple[list[Step], list[Find]]:
    """(steps, finds that stay). Anything touched in the last `settle` days stays: it's still in use."""
    steps, stay = [], []
    for f in finds:
        to = destination(f, dirs)
        if to is None or f.days < settle:
            stay.append(f)
        else:
            steps.append(Step(f, to))
    return steps, stay
