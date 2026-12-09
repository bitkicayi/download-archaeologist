import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cli(*args, stdin=None, lang="en", home=None):
    env = dict(os.environ, PYTHONPATH=ROOT, NO_COLOR="1", DA_LANG=lang)
    if home:
        env["HOME"] = home
    return subprocess.run([sys.executable, "-m", "download_archaeologist", *args], input=stdin,
                          capture_output=True, text=True, cwd=ROOT, env=env, timeout=60)


def put(path, data=b"x", age=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    t = time.time() - age * 86400 - 60
    os.utime(path, (t, t))
    return path


def home_with(tmp, turkish=False):
    """A home with user-dirs.dirs. Turkish folder names, if asked, the way this machine has them."""
    names = (("DOWNLOAD", "İndirilenler"), ("DOCUMENTS", "Belgeler"), ("PICTURES", "Resimler"),
             ("MUSIC", "Müzik"), ("VIDEOS", "Videolar")) if turkish else (
             ("DOWNLOAD", "Downloads"), ("DOCUMENTS", "Documents"), ("PICTURES", "Pictures"),
             ("MUSIC", "Music"), ("VIDEOS", "Videos"))
    os.makedirs(os.path.join(tmp, ".config"), exist_ok=True)
    with open(os.path.join(tmp, ".config/user-dirs.dirs"), "w") as f:
        for k, v in names:
            f.write(f'XDG_{k}_DIR="$HOME/{v}"\n')
    os.makedirs(os.path.join(tmp, dict(names)["DOWNLOAD"]), exist_ok=True)
    return {k: os.path.join(tmp, v) for k, v in names}
