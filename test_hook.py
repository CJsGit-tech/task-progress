import subprocess
import sys
import unittest
import json
from pathlib import Path


class Hook(unittest.TestCase):
    def submit(self, **values):
        script = Path(__file__).parent / "plugins/task-progress/hook.py"
        return subprocess.run(
            [sys.executable, "-B", str(script)],
            input=json.dumps(values),
            text=True,
            capture_output=True,
            check=True,
            timeout=5,
        ).stdout

    def test_only_scoped_context(self):
        line = self.submit(session_id="chat-1", prompt="private fixture")
        context = json.loads(line)["hookSpecificOutput"]
        self.assertEqual(context["hookEventName"], "UserPromptSubmit")
        self.assertIn("chat-1", context["additionalContext"])
        self.assertNotIn("private fixture", line)

    def test_ignore_unbound_and_subagent(self):
        for event in (
            {},
            {"session_id": "chat\nnew"},
            {"session_id": "chat", "agent_id": "child"},
        ):
            self.assertEqual(self.submit(**event), "")
