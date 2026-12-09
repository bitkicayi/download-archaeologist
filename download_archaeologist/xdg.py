"""Where things live: ~/.config/user-dirs.dirs knows that Downloads is İndirilenler here."""
from __future__ import annotations

import os
import re

DEFAULTS = {"DOWNLOAD": "Downloads", "DOCUMENTS": "Documents", "PICTURES": "Pictures",
            "MUSIC": "Music", "VIDEOS": "Videos"}


def user_dirs(home: str) -> dict[str, str | None]:
    """None: the folder is switched off (user-dirs says "$HOME/"), so nothing is sent there."""
    out = {k: os.path.join(home, v) for k, v in DEFAULTS.items()}
    try:
        with open(os.path.join(home, ".config/user-dirs.dirs"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return out
    for key, val in re.findall(r'^XDG_([A-Z]+)_DIR="(.*)"', text, re.M):
        if key in out:
            val = val.replace("$HOME", home)
            off = val.rstrip("/") == home                          # "$HOME/" means switched off
            # downloads switched off still has to be somewhere to dig; never "" (that would be the cwd)
            out[key] = os.path.join(home, DEFAULTS[key]) if off and key == "DOWNLOAD" else (None if off else val)
    return out


def state_dir(home: str) -> str:
    return os.path.join(home, ".local/state/download-archaeologist")


def trash_dir(home: str) -> str:
    return os.path.join(home, ".local/share/Trash")


def tilde(path: str, home: str) -> str:
    return "~" + path[len(home):] if path == home or path.startswith(home + "/") else path
