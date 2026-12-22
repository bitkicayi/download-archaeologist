"""The site's own rules: ~/.config/download-archaeologist/rules says where a name goes, before its kind does.

    # one per line, the first that matches wins
    *fatura*  ->  ~/Belgeler/faturalar
    *.ino     ->  ~/Arduino
    *.iso     ->  stay
"""
from __future__ import annotations

import fnmatch
import os
import unicodedata
from dataclasses import dataclass

STAY = "stay"


class BadRule(Exception):
    def __init__(self, line: int, text: str):
        super().__init__(f"{line}: {text}")
        self.line, self.text = line, text


@dataclass(frozen=True)
class Rule:
    pattern: str
    to: str | None              # the directory; None: stays where it is


def rules_path(home: str) -> str:
    return os.path.join(home, ".config/download-archaeologist/rules")


def _fold(s: str) -> str:
    """FATURA, Fatura and fatura are the same word, and so are İ, I, ı and i: nobody remembers which one
    the bank used."""
    s = unicodedata.normalize("NFC", s).replace("İ", "i").replace("ı", "i")
    return s.casefold()


def load(home: str) -> list[Rule]:
    """No file, no rules. A line that makes no sense raises BadRule: better than guessing where files go."""
    try:
        with open(rules_path(home), encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return []
    out = []
    for n, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        pattern, arrow, to = (x.strip() for x in line.rpartition("->"))
        if to == "~" or to.startswith("~/"):
            to = home + to[1:]
        if not arrow or not pattern or "/" in pattern or not (to == STAY or os.path.isabs(to)):
            raise BadRule(n, line)
        out.append(Rule(pattern, None if to == STAY else os.path.normpath(to)))
    return out


def match(name: str, rules: list[Rule]) -> Rule | None:
    name = _fold(name)
    return next((r for r in rules if fnmatch.fnmatchcase(name, _fold(r.pattern))), None)
