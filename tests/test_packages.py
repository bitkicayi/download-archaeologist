import contextlib
import io
import os
import shutil
import tempfile
import unittest
from unittest import mock

from download_archaeologist import cli, demo, packages
from tests.helpers import home_with, put


@unittest.skipUnless(shutil.which("dpkg-query"), "needs dpkg")
class Installed(unittest.TestCase):
    """Against the real dpkg database: dpkg itself is surely in it."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name
        self.have = packages.installed_version("dpkg")

    def tearDown(self):
        self.tmp.cleanup()

    def verdict(self, name, version):
        deb = put(f"{self.home}/x.deb", demo._deb(f"Package: {name}\nVersion: {version}\n"))
        return packages.verdict(deb)

    def test_verdicts(self):
        self.assertTrue(self.have)
        self.assertEqual(self.verdict("dpkg", self.have), ("same", self.have))
        self.assertEqual(self.verdict("dpkg", "0.1"), ("newer", self.have))
        self.assertEqual(self.verdict("dpkg", "9999:1"), ("older", self.have))
        self.assertIsNone(self.verdict("surely-nobody-has-this", "1"))

    def test_the_interview_mentions_it(self):
        dl = home_with(self.home)["DOWNLOAD"]
        put(f"{dl}/dpkg.deb", demo._deb("Package: dpkg\nVersion: 0.1\n"), age=400)
        out = io.StringIO()
        with mock.patch.dict(os.environ, HOME=self.home), mock.patch("builtins.input", return_value="s"), \
                contextlib.redirect_stdout(out):
            cli.main(["interview", "--lang", "en"])
        self.assertIn(f"a newer one is installed ({self.have})", out.getvalue())


class NoDpkg(unittest.TestCase):
    def test_other_machines_have_no_opinion(self):
        with mock.patch.object(packages.subprocess, "run", side_effect=FileNotFoundError):
            self.assertIsNone(packages.installed_version("dpkg"))
