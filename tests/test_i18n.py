import glob
import os
import re
import string
import unittest

from download_archaeologist import i18n
from tests.helpers import ROOT


class Catalog(unittest.TestCase):
    def test_every_used_key_exists(self):
        used = set()
        for f in glob.glob(os.path.join(ROOT, "download_archaeologist/*.py")):
            src = open(f).read()
            used |= set(re.findall(r'\b_\("([a-z_0-9]+)"', src))
            used |= set(re.findall(r'"((?:kind|layer|one|undo)_[a-z_]+)"', src))
        used |= {"c_dig", "c_sort", "c_interview", "c_undo", "c_remind", "remind_not_installed", "no_systemd", "undo_gone", "undo_taken", "undo_failed"}
        used |= {f"{p}_{k}" for p in ("kind", "one") for k in ("document", "image", "audio", "video", "cad", "code", "archive", "installer", "other")}
        used |= {f"layer_{k}" for k in ("week", "month", "year", "older")}
        used |= {f"installed_{k}" for k in ("same", "newer", "older")}
        used = {k for k in used if not k.endswith("_")}       # prefixes like "alias_" + reason
        self.assertEqual(sorted(used - set(i18n.MSG)), [])

    def test_both_languages_take_the_same_fields(self):
        f = string.Formatter()
        for k, (en, tr) in i18n.MSG.items():
            fields = lambda s: {x[1] for x in f.parse(s) if x[1]}  # noqa: E731
            self.assertEqual(fields(en), fields(tr), k)

    def test_detect(self):
        self.assertEqual(i18n.detect({"LANG": "tr_TR.UTF-8"}), "tr")
        self.assertEqual(i18n.detect({"DA_LANG": "en", "LANG": "tr_TR.UTF-8"}), "en")
        self.assertEqual(i18n.detect({}), "en")
