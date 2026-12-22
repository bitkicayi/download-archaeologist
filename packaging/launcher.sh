#!/bin/sh
# -I: `python3 -m` would look for modules in the current directory first, and people run this from
# their downloads folder. a json.py somebody sent them must not become part of the archaeologist.
# -B: python leaves no __pycache__ in the install dir, so uninstall has nothing unexpected to find.
exec python3 -IB -c 'import runpy, sys
sys.path.insert(0, "@LIB@")
runpy.run_module("download_archaeologist", run_name="__main__")' "$@"
