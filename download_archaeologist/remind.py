"""The weekly reminder: a systemd user timer that counts the old finds and says so. It moves nothing."""
from __future__ import annotations

import os
import shutil
import subprocess

NAME = "download-archaeologist-remind"


class NoTimer(Exception):
    """A key of i18n.MSG saying why there can't be one."""


def _units(home: str) -> tuple[str, str]:
    base = os.path.join(home, ".config/systemd/user", NAME)
    return base + ".service", base + ".timer"


def _quote(arg: str) -> str:
    """One word of an ExecStart line: % and $ mean something to systemd."""
    return '"' + arg.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$") + '"'


def _systemctl(*args: str):
    try:
        r = subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        raise NoTimer("no_systemd") from e
    if r.returncode:
        raise NoTimer("no_systemd")


def is_on(home: str) -> bool:
    return os.path.exists(_units(home)[1])


def turn_on(home: str, lang: str, older_than: int):
    program = shutil.which("download-archaeologist")
    if not program:
        raise NoTimer("remind_not_installed")       # a clone can be moved or deleted; the timer needs an address
    if not shutil.which("systemctl"):
        raise NoTimer("no_systemd")
    program = os.path.abspath(program)
    service, timer = _units(home)
    os.makedirs(os.path.dirname(service), exist_ok=True)
    command = " ".join(_quote(x) for x in (program, "remind", "--notify", "--lang", lang, "--older-than", str(older_than)))
    with open(service, "w", encoding="utf-8") as f:
        f.write("[Unit]\nDescription=Count the old finds in the downloads folder\n"
                f"ConditionFileIsExecutable={program.replace('%', '%%')}\n\n"      # uninstalled: quietly do nothing
                f"[Service]\nType=oneshot\nExecStart={command}\n")
    with open(timer, "w", encoding="utf-8") as f:
        f.write("[Unit]\nDescription=Once a week, count the old finds in the downloads folder\n\n"
                "[Timer]\nOnCalendar=Mon 10:00\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n")
    try:
        _systemctl("daemon-reload")
        _systemctl("enable", "--now", NAME + ".timer")
    except NoTimer:
        _remove(home)
        raise


def turn_off(home: str) -> bool:
    """False if it wasn't on."""
    if not is_on(home):
        return False
    try:
        _systemctl("disable", "--now", NAME + ".timer")
    finally:
        _remove(home)
    _systemctl("daemon-reload")
    return True


def _remove(home: str):
    service, timer = _units(home)
    enabled = os.path.join(os.path.dirname(timer), "timers.target.wants", os.path.basename(timer))
    for unit in (service, timer, enabled):              # the link too, in case systemctl couldn't
        try:
            os.unlink(unit)
        except FileNotFoundError:
            pass


def notify(title: str, body: str) -> bool:
    try:
        return subprocess.run(["notify-send", "--app-name=download-archaeologist", "--icon=folder-download",
                               title, body], capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
