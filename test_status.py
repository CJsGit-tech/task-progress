import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from test_engine import engine, fixture
from status import snapshot


class PassiveStatus(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.db = self.home / "task-progress/plans.sqlite"

    def test_missing_no_side_effects(self):
        self.assertEqual(snapshot(self.db, ["a"])["store"], "missing")
        self.assertFalse(self.db.parent.exists())
        for chats in ([], [""], ["*"], ["../a"]):
            with self.assertRaises(ValueError):
                snapshot(self.db, chats)

    def test_read_only_isolated_cli(self):
        self.db.parent.mkdir()
        engine.apply(self.db, "a", "create", fixture())
        engine.apply(self.db, "b", "planning", {"title": "private task"})
        engine.apply(self.db, "a", "step", dict(plan="food", step="b",
                     status="passed", evidence="secret evidence"))
        before = self.db.read_bytes()
        output = subprocess.check_output(
            [sys.executable, "-I", "-B", str(Path(__file__).with_name("status.py"))],
            env=dict(os.environ, CODEX_HOME=str(self.home), CODEX_THREAD_ID="a"),
        ).decode()
        self.assertEqual(set(json.loads(output)["chats"]), {"a"})
        for secret in ("private task", "secret evidence", "pytest", "http://"):
            self.assertNotIn(secret, output)
        pair = snapshot(self.db, ["a", "b"])["chats"]
        self.assertEqual(pair["a"]["latestPlan"]["steps"]["passed"], 1)
        self.assertEqual(pair["b"]["planning"]["title"], "private task")
        self.assertIsNone(pair["b"]["latestPlan"])
        self.assertEqual(pair["a"]["visible"], "unknown")
        self.assertEqual(self.db.read_bytes(), before)

    def test_expiry_filters_without_pruning(self):
        self.db.parent.mkdir()
        engine.apply(self.db, "a", "create", fixture())
        engine.apply(self.db, "a", "planning", {"title": "old"})
        db = sqlite3.connect(self.db)
        with db:
            db.execute("UPDATE progress SET completed=1")
            db.execute("UPDATE planning SET at=1")
        db.close()
        before = self.db.read_bytes()
        a = snapshot(self.db, ["a"])["chats"]["a"]
        self.assertIsNone(a["planning"])
        self.assertIsNone(a["latestPlan"])
        self.assertEqual(self.db.read_bytes(), before)
