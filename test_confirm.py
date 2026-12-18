"""Manual verification boundary tests. Never use the real store."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_engine import engine, fixture
from scripts import confirm


class Confirmation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.env = dict(os.environ, CODEX_HOME=tmp.name)
        self.path = Path(tmp.name)/"task-progress/plans.sqlite"
        self.path.parent.mkdir()
        plan = fixture()
        plan["steps"][0] = dict(id="a", title="Device", checks=[
            dict(id="m", title="Device prompt", expected="Visible on device", kind="manual")])
        engine.apply(self.path, "qa", "create", plan)

    def test_find_and_reject_piped_approval(self):
        def cli(*args):
            return subprocess.run([sys.executable, "-I", "-B", str(confirm.__file__),
                *args, "food", "a", "m", "1"], input="fixture\nCONFIRM\n",
                capture_output=True, text=True, env=self.env)
        before = self.path.read_bytes()
        self.assertIn("Chat 'qa'", cli("--find").stdout)
        self.assertNotEqual(cli("wrong").returncode, 0)
        self.assertIn("interactive terminal", cli("qa").stderr)
        self.assertEqual(before, self.path.read_bytes())

    def test_fixture_confirmation(self):
        # Exercise only a synthetic in-memory user interface and disposable DB.
        with patch.dict(os.environ, dict(self.env, CODEX_THREAD_ID="")), \
             patch.object(sys, "argv", ["confirm", "qa", "food", "a", "m", "1"]), \
             redirect_stdout(io.StringIO()), patch.object(sys.stdout, "isatty", return_value=True), \
             patch.object(sys.stdin, "isatty", return_value=True), \
             patch("builtins.input", side_effect=["fixture observation", "CONFIRM"]):
            confirm.main()
        self.assertEqual(list(confirm.lookup(self.path, "food", "a", "m", 1)), [])
        state = engine.apply(self.path, "qa", "state", {})
        self.assertTrue(state["plans"][0]["steps"][0]["tests"][0]["confirmed"])
