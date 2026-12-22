import os
import shutil
import subprocess
import tempfile
import unittest

from tests.helpers import ROOT, home_with, put


@unittest.skipUnless(shutil.which("make"), "needs make")
class Install(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name
        self.prefix = f"{self.home}/.local"
        self.make("install")

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, target):
        subprocess.run(["make", "-s", target, f"PREFIX={self.prefix}"], cwd=ROOT, check=True, capture_output=True)

    def test_a_downloaded_json_py_is_not_ours(self):
        dl = home_with(self.home)["DOWNLOAD"]
        for name in ("json.py", "download_archaeologist.py"):
            put(f"{dl}/{name}", b'raise SystemExit("planted")')
        r = subprocess.run([f"{self.prefix}/bin/archaeologist", "dig", "--lang", "en"], cwd=dl, text=True,
                           capture_output=True, env=dict(os.environ, HOME=self.home, PYTHONPATH=dl))
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertIn("2 finds", r.stdout)

    def test_uninstall_leaves_nothing_behind(self):
        self.make("uninstall")
        self.assertEqual([f for _d, _dirs, files in os.walk(self.prefix) for f in files], [])
