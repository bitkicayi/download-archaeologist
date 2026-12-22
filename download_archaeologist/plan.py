"""Where each find belongs. Documents to the documents folder, photos to pictures, and so on;
cad files get a shelf of their own inside documents. Code, archives, installers and the
unknown stay where they are: those are better judged one by one (`interview`).
The user's own rules (rules.py) go first."""
from __future__ import annotations

import os
from dataclasses import dataclass

from .rules import Rule, match
from .strata import Find

HOME_OF = {"document": ("DOCUMENTS", ""), "image": ("PICTURES", ""), "audio": ("MUSIC", ""),
           "video": ("VIDEOS", ""), "cad": ("DOCUMENTS", "cad")}


@dataclass
class Step:
    find: Find
    to: str           # the directory


def _elsewhere(to: str | None, dirs: dict[str, str]) -> str | None:
    """to, unless that is the downloads folder itself: then there's nowhere to go."""
    return None if not to or os.path.realpath(to) == os.path.realpath(dirs["DOWNLOAD"]) else to


def destination(find: Find, dirs: dict[str, str], rules: list[Rule] = ()) -> str | None:
    rule = match(find.name, rules)
    if rule:
        return _elsewhere(rule.to, dirs)
    if find.kind not in HOME_OF:
        return None
    key, sub = HOME_OF[find.kind]
    base = _elsewhere(dirs.get(key), dirs)
    return os.path.join(base, sub) if base and sub else base


def make(finds: list[Find], dirs: dict[str, str], settle: int = 1,
         rules: list[Rule] = ()) -> tuple[list[Step], list[Find]]:
    """(steps, finds that stay). Anything touched in the last `settle` days stays: it's still in use."""
    steps, stay = [], []
    for f in finds:
        to = destination(f, dirs, rules)
        if to is None or f.days < settle:
            stay.append(f)
        else:
            steps.append(Step(f, to))
    return steps, stay
