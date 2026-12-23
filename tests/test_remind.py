import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from download_archaeologist import remind
from tests.helpers import home_with, put, run_cli


class Remind(unittest.TestCase):
    """systemctl, notify-send and the installed program are stand-ins that write down how they were called:
    the real systemctl would talk to the real user's session, whatever HOME says."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name
        self.dl = home_with(self.home)["DOWNLOAD"]
        self.bin, self.log = f"{self.home}/my bin", f"{self.home}/calls"
        for name in ("systemctl", "notify-send", "download-archaeologist"):
            self.stand_in(name)
        patch = mock.patch.dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}")
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(self.tmp.cleanup)
        self.units = [f"{self.home}/.config/systemd/user/{remind.NAME}.{x}" for x in ("service", "timer")]

    def stand_in(self, name, rc=0):
        os.chmod(put(f"{self.bin}/{name}", f'#!/bin/sh\necho "{name} $*" >> "{self.log}"\nexit {rc}\n'.encode()), 0o755)

    def calls(self):
        try:
            with open(self.log) as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def cli(self, *args, **kw):
        return run_cli("remind", *args, home=self.home, **kw)

    def test_counts_and_moves_nothing(self):
        put(f"{self.dl}/a.pdf", b"x" * 2048, age=400)
        put(f"{self.dl}/b.pdf", age=100)
        self.assertIn("1 finds (2.0 kb) nobody touched for 365+ days", self.cli().stdout)
        self.assertIn("2 finds", self.cli("--older-than", "50").stdout)
        self.assertEqual(sorted(os.listdir(self.dl)), ["a.pdf", "b.pdf"])

    def test_notifies_only_when_there_is_news(self):
        self.assertEqual(self.cli("--notify").stdout + self.calls(), "")
        put(f"{self.dl}/a.pdf", age=400)
        self.assertEqual(self.cli("--notify").stdout, "")
        self.assertIn("1 finds", self.calls())
        self.stand_in("notify-send", rc=1)                          # no desktop: said out loud instead
        self.assertIn("1 finds", self.cli("--notify").stdout)

    def test_weekly_and_stop(self):
        r = self.cli("--weekly", "--older-than", "90", lang="tr")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"systemctl --user enable --now {remind.NAME}.timer", self.calls())
        with open(self.units[0]) as f:
            self.assertIn(f'ExecStart="{self.bin}/download-archaeologist" "remind" "--notify" "--lang" "tr" '
                          '"--older-than" "90"\n', f.read())
        self.assertIn("the timer is gone", self.cli("--stop").stdout)
        self.assertIn(f"systemctl --user disable --now {remind.NAME}.timer", self.calls())
        self.assertFalse(any(map(os.path.exists, self.units)))
        self.assertIn("no reminder to stop", self.cli("--stop").stdout)

    @unittest.skipUnless(shutil.which("systemd-analyze"), "needs systemd")
    def test_systemd_understands_the_units(self):
        self.cli("--weekly")
        r = subprocess.run(["systemd-analyze", "verify", "--user", *self.units], capture_output=True, text=True)
        self.assertEqual([x for x in r.stderr.splitlines() if remind.NAME in x], [])

    def test_no_systemd_leaves_nothing_behind(self):
        self.stand_in("systemctl", rc=1)
        r = self.cli("--weekly")
        self.assertEqual(r.returncode, 1)
        self.assertIn("cron", r.stderr)
        self.assertFalse(any(map(os.path.exists, self.units)))

    def test_only_an_installed_program_gets_a_timer(self):
        with mock.patch.object(remind.shutil, "which", return_value=None), self.assertRaises(remind.NoTimer) as e:
            remind.turn_on(self.home, "en", 365)
        self.assertEqual(str(e.exception), "remind_not_installed")

    def test_the_demo_sets_no_timer(self):
        self.assertIn("no timer", self.cli("--weekly", "--demo").stdout)
        self.assertEqual(self.calls(), "")
