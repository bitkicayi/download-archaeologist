"""Moving finds without breaking anything: never overwrite, trash the freedesktop way (so the
file manager's trash can restore it), and write every move down so `undo` can put it back."""
from __future__ import annotations

import datetime
import errno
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
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
        _move_across(src, dst)


def _move_across(src: str, dst: str):
    """To another disk: copied under a temporary name first, so an interrupted copy never passes for the file."""
    half = f"{dst}.{os.getpid()}.part"
    try:
        shutil.copy2(src, half)                 # keeps the timestamps
        os.rename(half, dst)
    except BaseException:                       # ctrl+c too
        if os.path.lexists(half):
            os.unlink(half)
        raise
    os.unlink(src)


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
        except BaseException:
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


class Journal:
    """One run's page in the field journal. Every move is written down as it happens, one line each, so a
    run that is cut short (ctrl+c, a closed terminal, a power cut) can still be undone.
    Opened before anything moves: if the journal can't be written, nothing should."""
    def __init__(self, home: str, what: str):
        self.home, self.what, self.id = home, what, f"{time.time_ns()}-{os.getpid()}"
        self.time, self.count = int(time.time()), 0
        os.makedirs(xdg.state_dir(home), exist_ok=True)
        self._f = open(journal_path(home), "a+b", buffering=0)
        if self._f.seek(0, os.SEEK_END):
            self._f.seek(-1, os.SEEK_END)
            if self._f.read(1) != b"\n":         # the last run died mid-line: don't write onto its half
                self._f.write(b"\n")

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def close(self):
        self._f.close()

    def write(self, entry: Entry):
        line = {"id": self.id, "time": self.time, "what": self.what, "entries": [asdict(entry)]}
        raw = json.dumps(line, ensure_ascii=False).encode("utf-8", "surrogateescape") + b"\n"
        end = self._f.seek(0, os.SEEK_END)
        try:
            if self._f.write(raw) != len(raw):
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            os.fsync(self._f.fileno())
        except OSError:
            self._f.truncate(end)               # no half lines
            raise
        self.count += 1

    def _done(self, src: str, dst: str, how: str) -> str:
        try:
            self.write(Entry(src, dst, how))
        except OSError:                         # disk full: a move nobody wrote down didn't happen
            _put_back(Entry(src, dst, how), self.home)
            raise
        return dst

    def move(self, src: str, directory: str) -> str:
        return self._done(src, move(src, directory), "move")

    def trash(self, path: str) -> str:
        return self._done(path, trash(path, self.home), "trash")


def _read_journal(home: str) -> tuple[list[dict], list[str]]:
    """(sessions, oldest first; lines nobody can read). One bad line hides only itself."""
    by_id: dict[str, dict] = {}
    broken = []
    try:
        with open(journal_path(home), encoding="utf-8", errors="surrogateescape") as f:
            lines = [line.rstrip("\n") for line in f if line.strip()]
    except OSError:
        return [], []
    for n, line in enumerate(lines):
        try:
            s = json.loads(line)
            entries = [asdict(Entry(**e)) for e in s["entries"]]
            key = s.get("id") or f"line {n}"    # 0.1.0 wrote a whole run on one line, without an id
            page = by_id.setdefault(key, {"id": key, "time": s["time"], "what": s["what"], "entries": []})
        except (ValueError, KeyError, TypeError, AttributeError):
            broken.append(line)
            continue
        page["entries"] += entries
    return list(by_id.values()), broken


def sessions(home: str) -> list[dict]:
    return _read_journal(home)[0]


def _put_back(e: Entry, home: str):
    _move(e.dst, e.src)
    if e.how == "trash":
        try:
            os.unlink(os.path.join(xdg.trash_dir(home), "info", os.path.basename(e.dst) + ".trashinfo"))
        except OSError:
            pass


def undo_last(home: str) -> tuple[list[Entry], list[tuple[Entry, str]], dict | None]:
    """Puts the last session's finds back where they were found, newest move first.
    Returns (restored, skipped with a reason, the session). What came back leaves the journal, even
    if the undo itself is interrupted halfway."""
    all_, broken = _read_journal(home)
    if not all_:
        return [], [], None
    last = all_[-1]
    restored, skipped = [], []
    # "taken" and "failed" stay in the journal: fix it and undo again. "gone" can never come back (the trash
    # was emptied, or it was moved by hand), so it leaves, and the next undo reaches the session before.
    waiting = [Entry(**raw) for raw in last["entries"]]
    try:
        for e in reversed(list(waiting)):
            if not os.path.lexists(e.dst):
                skipped.append((e, "gone"))
                waiting.remove(e)
                continue
            if os.path.lexists(e.src):
                skipped.append((e, "taken"))
                continue
            try:
                _put_back(e, home)
            except (OSError, Refused):
                skipped.append((e, "failed"))
                continue
            waiting.remove(e)
            restored.append(e)
    finally:
        rest = all_[:-1] + ([dict(last, entries=[asdict(e) for e in waiting])] if waiting else [])
        tmp = journal_path(home) + ".tmp"
        with open(tmp, "w", encoding="utf-8", errors="surrogateescape") as f:
            for line in broken + [json.dumps(s, ensure_ascii=False) for s in rest]:
                f.write(line + "\n")
        os.replace(tmp, journal_path(home))
    return restored, skipped, last
