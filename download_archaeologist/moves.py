"""Moving finds without breaking anything: never overwrite, trash the freedesktop way (so the
file manager's trash can restore it), and write every move down so `undo` can put it back."""
from __future__ import annotations

import datetime
import json
import os
import shutil
import time
import urllib.parse
from dataclasses import asdict, dataclass

from . import xdg


class Refused(Exception):
    """A move that would lose something: the destination exists, the source is gone, …"""


def free_name(directory: str, name: str) -> str:
    """name, or "name (2).ext", "name (3).ext", … whichever doesn't exist yet in directory."""
    if not os.path.lexists(os.path.join(directory, name)):
        return os.path.join(directory, name)
    stem, dot, ext = name.rpartition(".")
    if not dot or not stem:
        stem, ext, dot = name, "", ""
    for i in range(2, 10000):
        cand = os.path.join(directory, f"{stem} ({i}){dot}{ext}")
        if not os.path.lexists(cand):
            return cand
    raise Refused(name)


def _move(src: str, dst: str):
    if os.path.lexists(dst):
        raise Refused(dst)
    if not os.path.lexists(src):
        raise Refused(src)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.rename(src, dst)                     # same filesystem: atomic, keeps every timestamp
    except OSError:
        shutil.move(src, dst)                   # another disk: copy2 keeps mtime, then removes the source


def move(src: str, directory: str) -> str:
    dst = free_name(directory, os.path.basename(src))
    _move(src, dst)
    return dst


def trash(path: str, home: str) -> str:
    """Into ~/.local/share/Trash, with the .trashinfo the file manager needs to restore it.
    Returns where it went. Only for files on the same disk as home; anything else is refused."""
    root = xdg.trash_dir(home)
    files, info = os.path.join(root, "files"), os.path.join(root, "info")
    os.makedirs(files, exist_ok=True)
    os.makedirs(info, exist_ok=True)
    if os.stat(path).st_dev != os.stat(files).st_dev:
        raise Refused(path)
    name = os.path.basename(path)
    for i in range(1, 10000):
        cand = name if i == 1 else f"{os.path.splitext(name)[0]}.{i}{os.path.splitext(name)[1]}"
        try:   # claim the info file first, exclusively: two trashings never pick the same name
            fd = os.open(os.path.join(info, cand + ".trashinfo"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            continue
        with os.fdopen(fd, "w") as f:
            f.write("[Trash Info]\nPath=" + urllib.parse.quote(os.path.abspath(path)) +
                    "\nDeletionDate=" + datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S") + "\n")
        dst = os.path.join(files, cand)
        try:
            _move(path, dst)
        except Exception:
            os.unlink(os.path.join(info, cand + ".trashinfo"))
            raise
        return dst
    raise Refused(path)


# ---------------------------------------------------------------- the field journal

@dataclass
class Entry:
    src: str
    dst: str
    how: str            # "move" or "trash"


def journal_path(home: str) -> str:
    return os.path.join(xdg.state_dir(home), "journal.jsonl")


def write_session(home: str, entries: list[Entry], what: str):
    if not entries:
        return
    os.makedirs(xdg.state_dir(home), exist_ok=True)
    with open(journal_path(home), "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": int(time.time()), "what": what, "entries": [asdict(e) for e in entries]},
                           ensure_ascii=False) + "\n")


def sessions(home: str) -> list[dict]:
    try:
        with open(journal_path(home), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except (OSError, json.JSONDecodeError):
        return []


def undo_last(home: str) -> tuple[list[Entry], list[tuple[Entry, str]], dict | None]:
    """Puts the last session's finds back where they were found, newest move first.
    Returns (restored, skipped with a reason, the session). The session leaves the journal
    only when everything in it came back."""
    all_ = sessions(home)
    if not all_:
        return [], [], None
    last = all_[-1]
    restored, skipped = [], []
    for raw in reversed(last["entries"]):
        e = Entry(**raw)
        if not os.path.lexists(e.dst):
            skipped.append((e, "gone"))
            continue
        if os.path.lexists(e.src):
            skipped.append((e, "taken"))
            continue
        _move(e.dst, e.src)
        if e.how == "trash":
            info = os.path.join(xdg.trash_dir(home), "info", os.path.basename(e.dst) + ".trashinfo")
            try:
                os.unlink(info)
            except OSError:
                pass
        restored.append(e)
    # "taken" stays in the journal: free the spot and undo again. "gone" can never come back (the trash
    # was emptied, or it was moved by hand), so it leaves, and the next undo reaches the session before.
    waiting = [asdict(e) for e, why in reversed(skipped) if why == "taken"]
    rest = all_[:-1] + ([dict(last, entries=waiting)] if waiting else [])
    tmp = journal_path(home) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for s in rest:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    os.replace(tmp, journal_path(home))
    return restored, skipped, last
