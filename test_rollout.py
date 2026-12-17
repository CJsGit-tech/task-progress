import hashlib, tempfile, unittest
from pathlib import Path
import rollout as r


class Rollout(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name) / "AGENTS.md"
        self.path.write_text("User text\n" + r.LINE + r.ANCHOR)
        evidence = Path(d.name) / "test"
        evidence.write_text("fixture")
        self.cases = [
            dict(
                id=f"AT-{i:02}",
                status="passed",
                isolated=True,
                command="fixture",
                artifact=str(evidence),
                sha256=hashlib.sha256(evidence.read_bytes()).hexdigest(),
                build="fixture",
            )
            for i in range(1, 11)
        ]

    def test_incomplete(self):
        self.cases[0]["status"] = "skipped"
        with self.assertRaises(ValueError):
            r.release(self.path, self.cases, "fixture", lambda: None)
        self.assertIn(r.LINE, self.path.read_text())

    def test_rollback(self):
        def fail():
            self.path.write_text(self.path.read_text() + "\nOther change")
            raise RuntimeError()

        with self.assertRaises(RuntimeError):
            r.release(self.path, self.cases, "fixture", fail)
        r.restore(self.path)
        self.assertEqual(
            self.path.read_text(), "User text\n" + r.LINE + r.ANCHOR + "\nOther change"
        )

    def test_delegated_fallback_is_scoped_and_idempotent(self):
        original = "User text\n" + r.ANCHOR
        self.path.write_text(original)
        for _ in range(2):
            r.restore(self.path, r.DELEGATED)
        self.assertEqual(self.path.read_text(), "User text\n" + r.DELEGATED + r.ANCHOR)
        self.assertIn("codex_delegation", r.DELEGATED)
        self.assertIn("CODEX_THREAD_ID", r.DELEGATED)
        self.assertIn("open_in_codex once", r.DELEGATED)
        self.assertIn("Never retry a queued open", r.DELEGATED)
        self.assertIn("status.py", r.DELEGATED)
        self.assertIn("Never switch Chats", r.DELEGATED)
        self.assertNotIn(r.LINE, self.path.read_text())

    def test_upgrade_keeps_one_activation_rule(self):
        first = r.DELEGATED.splitlines(keepends=True)[0]
        self.path.write_text(first + r.ANCHOR)
        r.restore(self.path, r.DELEGATED)
        self.assertEqual(self.path.read_text(), r.DELEGATED + r.ANCHOR)

    def test_remove(self):
        r.release(self.path, self.cases, "fixture", lambda: None)
        self.assertEqual(self.path.read_text(), "User text\n" + r.ANCHOR)
