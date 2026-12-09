import os
import sys

from .cli import main

rc = main()
try:
    sys.stdout.flush()
except BrokenPipeError:                      # `download-archaeologist | head` stopped reading; fine
    os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
sys.exit(rc)
