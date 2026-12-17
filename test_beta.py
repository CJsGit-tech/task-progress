"""Distribution and passive monitoring contracts, with disposable stores."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from test_engine import engine, fixture
from status import snapshot
import build


class Beta(unittest.TestCase):
    def test_versions_and_icon(self):
        read = lambda name: json.loads((build.ROOT / name).read_text())
        manifest = read(build.PLUGIN / ".codex-plugin/plugin.json")
        expected = read("package.json")["version"]
        self.assertEqual(manifest["version"], expected)
        self.assertEqual(read("package-lock.json")["packages"][""]["version"], expected)
        for name in ("server.py", "native.py"):
            self.assertIn(expected, (build.ROOT / build.PLUGIN / name).read_text())
        icon = build.ROOT / build.PLUGIN / manifest["interface"]["logo"]
        self.assertIn(icon.relative_to(build.ROOT), build.FILES)
        self.assertEqual(icon.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_three_chats_and_100_passive_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "plans.sqlite"
            chats = ["one", "two", "three"]
            def run(chat):
                engine.apply(db, chat, "create", dict(fixture(), title=chat))
                engine.apply(db, chat, "step", dict(plan="food", step="b",
                             status="passed", evidence=chat))
            with ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(run, chats))
            original = db.read_bytes()
            with patch("subprocess.Popen", side_effect=AssertionError), patch(
                    "socket.socket", side_effect=AssertionError):
                for _ in range(100):
                    states = snapshot(db, chats)["chats"]
                    for chat in chats:
                        self.assertEqual(states[chat]["latestPlan"]["title"], chat)
                        self.assertEqual(states[chat]["visible"], "unknown")
            self.assertEqual(original, db.read_bytes())

    def test_background_never_starts_panel(self):
        import server
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            server, BOUND="qa", DATA=Path(tmp), views={}
        ), patch.object(server, "open_view", side_effect=AssertionError):
            for action, payload in (("planning", {"title": "QA"}), ("create", fixture()),
                                    ("revise", dict(plan="food", step="b", title="Update"))):
                args = dict(action=action, payload=dict(payload, background=True))
                result = server.rpc("tools/call", dict(name="progress", arguments=args))
                data = json.loads(result["content"][0]["text"])
                self.assertNotIn("url", data)
                self.assertNotIn("showProgress", data)
                self.assertFalse(server.views)
