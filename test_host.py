"""Deterministic installed-plugin integration. No LLM, trust changes, or user config."""

import json, os, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from live import host
from test_engine import fixture


class Installed(unittest.TestCase):
    def test_local_codex_transport(self):
        root = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as home, patch.dict(
            os.environ, {"CODEX_HOME": home}
        ):
            for args in (
                ["marketplace", "add", str(root)],
                ["add", "task-progress@task-progress-local"],
            ):
                subprocess.run(
                    ["codex", "plugin", *args],
                    cwd=home,
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )
            with host(home) as (_, __, send):

                def start():
                    return send(
                        "thread/start",
                        dict(
                            cwd=home,
                            ephemeral=True,
                            sandbox="read-only",
                            approvalPolicy="never",
                        ),
                        2,
                    )["thread"]["id"]

                a, b = start(), start()

                keys = {}

                def call(chat, action="state", **payload):
                    result = send(
                        "mcpServer/tool/call",
                        dict(
                            threadId=chat,
                            server="progress",
                            tool="progress",
                            arguments=dict(action=action, chat=chat, payload=payload),
                        ),
                        3,
                    )
                    if result.get("isError"):
                        raise ValueError(result["content"][0]["text"])
                    snapshot = json.loads(result["content"][0]["text"])
                    if "showProgress" in snapshot:
                        keys[chat] = snapshot["showProgress"]
                    return snapshot["plans"]

                def show(chat, arguments):
                    return send("mcpServer/tool/call", dict(
                        threadId=chat, server="progress", tool="show_progress",
                        arguments=arguments), 5)

                self.assertEqual(call(a), [])
                call(a, "create", **fixture())
                call(a, "create", **dict(fixture(), id="second"))
                call(b, "create", **dict(fixture(), title="Another chat"))
                other = call(b)
                old = call(a)
                key = dict(plan="food", step="a", test="pickup-1")
                failure = dict(
                    **key,
                    run="x",
                    status="failed",
                    revision=1,
                    evidence="pickup-1 ... FAIL"
                )
                call(a, "result", **failure)
                call(
                    a,
                    "result",
                    **dict(failure, status="skipped", run="skip", evidence="skipped")
                )
                with self.assertRaises(ValueError):
                    call(
                        a,
                        "step",
                        plan="food",
                        step="a",
                        status="passed",
                        evidence="exit code 0",
                    )
                passed = dict(
                    **key,
                    run="y",
                    status="passed",
                    revision=1,
                    evidence="pickup-1 ... ok"
                )
                call(a, "result", **passed)
                call(a, "result", **passed)
                new = call(a)
                self.assertEqual(new[1], old[0])
                self.assertEqual(new[0]["steps"][1:], old[1]["steps"][1:])
                self.assertEqual(len(new[0]["steps"][0]["tests"][0]["history"]), 3)
                self.assertEqual(call(b), other)
                self.assertNotEqual(keys[a], keys[b])
                self.assertTrue(show(a, {"view": "unknown"}).get("isError"))
                for chat, expected in [(a, new), (b, other), (a, new)]:
                    response = show(chat, keys[chat])
                    self.assertFalse(response.get("isError"))
                    self.assertEqual(response["structuredContent"]["plans"], expected)
                call(a, "revise", plan="food", step="a", invalidate=["pickup-1"])
                self.assertEqual(
                    call(a, "result", **passed)[0]["steps"][0]["tests"][0]["status"],
                    "pending",
                )
                self.assertEqual(call(b), other)
        self.assertFalse(Path(home).exists())
