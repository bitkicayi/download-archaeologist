import argparse
import os
import re
import unittest

from download_archaeologist import cli
from tests.helpers import ROOT


class Completion(unittest.TestCase):
    """Three shells, one parser: none of them may forget an option, or remember one that's gone."""
    def test_every_shell_knows_every_word(self):
        ap = cli.build_parser()
        sub = next(a for a in ap._actions if isinstance(a, argparse._SubParsersAction))
        options = {o for p in (ap, *sub.choices.values()) for a in p._actions for o in a.option_strings if o[:2] == "--"}
        for name, option in (("download-archaeologist.bash", r"--[a-z][a-z-]+"), ("_download-archaeologist", r"--[a-z][a-z-]+"),
                             ("download-archaeologist.fish", r"-l ([a-z][a-z-]+)")):
            with self.subTest(name), open(os.path.join(ROOT, "completion", name)) as f:
                text = "\n".join(x for x in f.read().splitlines() if not x.startswith("#"))
                self.assertEqual({"--" + o.removeprefix("--") for o in re.findall(option, text)}, options)
                for word in (*sub.choices, *cli.KIND_ORDER):
                    self.assertRegex(text, rf"\b{word}\b")
