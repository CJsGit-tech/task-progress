"""Exercise the real stdio service, isolated from the user's Codex installation."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SERVER = Path(__file__).resolve().parent / "plugins/task-progress/server.py"


def request(identifier, method, **params):
    return dict(jsonrpc="2.0", id=identifier, method=method, params=params)


def progress(identifier, action, **arguments):
    return request(
        identifier,
        "tools/call",
        name="progress",
        arguments=dict(action=action, **arguments),
    )


class Protocol(unittest.TestCase):
    def exchange(self, *messages):
        payload = b"".join(
            (msg if isinstance(msg, bytes) else json.dumps(msg).encode()) + b"\n"
            for msg in messages
        )
        with tempfile.TemporaryDirectory() as home:
            run = subprocess.run(
                [sys.executable, "-B", str(SERVER)],
                cwd=home,
                env=dict(os.environ, CODEX_HOME=home, CODEX_THREAD_ID="thread-a"),
                input=payload,
                capture_output=True,
                timeout=10,
                check=True,
            )
            self.assertEqual(run.stderr, b"")
            return [json.loads(line) for line in run.stdout.splitlines()]

    def test_initialize_create_and_read(self):
        plan = dict(
            id="work",
            title="配送",
            steps=[dict(id=k, title=k) for k in ("Inspect", "Fix", "Verify")],
        )
        hello, tools, created, state = self.exchange(
            request(0, "initialize", protocolVersion="2025-06-18"),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            request(1, "tools/list"),
            progress("new", "create", payload=plan),
            progress(3, "state", chat="thread-a"),
        )
        self.assertEqual(hello["result"]["serverInfo"]["name"], "task-progress")
        self.assertIn("progress", [t["name"] for t in tools["result"]["tools"]])
        self.assertEqual(created["id"], "new")
        saved = json.loads(created["result"]["content"][0]["text"])
        self.assertTrue(saved.pop("showProgress")["view"])
        url = saved.pop("url")
        self.assertIn(saved.pop("tabPath"), url)
        self.assertEqual(saved.pop("tabAction"), "update")
        self.assertIsNone(saved.pop("openInCodex"))
        self.assertFalse(saved.pop("recentRender"))
        self.assertIn("open_in_codex", saved.pop("next"))
        self.assertEqual(saved, json.loads(state["result"]["content"][0]["text"]))
        data = json.loads(state["result"]["content"][0]["text"])
        self.assertEqual(data["plans"][0]["title"], plan["title"])

    def test_unavailable_browser_does_not_spawn_native_duplicate(self):
        from unittest.mock import patch
        with patch.object(sys, "path", [str(SERVER.parent), *sys.path]):
            import server
        with patch.object(server, "dispatch", return_value={}), patch.object(
            server, "open_view", side_effect=OSError
        ):
            res = server.rpc("tools/call", progress(1, "panel")["params"])
        data = json.loads(res["content"][0]["text"])
        self.assertNotIn("openInCodex", data)
        self.assertNotIn("show_progress", data["next"])
        self.assertIn("chat", data["next"])

    def test_reuse_after_restart_and_isolation(self):
        def resolve(tabs):
            reply, = self.exchange(progress(1, "panel", payload={"tabs": tabs}))
            return json.loads(reply["result"]["content"][0]["text"])
        first = resolve([])
        self.assertEqual(first["tabAction"], "open")
        self.assertEqual(first["openInCodex"], {
            "placement": "right", "target": {"type": "browser", "url": first["url"]}
        })
        tab = {"providerTabId": "existing", "url": first["url"]}
        second = resolve([tab])
        self.assertEqual(first["tabPath"], second["tabPath"])
        self.assertNotEqual(first["url"], second["url"])
        self.assertEqual(second["tabAction"], "reconnect")
        self.assertEqual(second["openInCodex"]["target"],
                         dict(type="browser", tabId="existing", url=second["url"]))
        self.assertIsNone(resolve([{"url": first["url"]}])["openInCodex"])
        for address in (first["url"].replace(first["tabPath"], "/task-progress/other/"),
                        first["url"].replace("127.0.0.1", "example.com"),
                        first["url"] + "state"):
            self.assertEqual(resolve([dict(tab, url=address)])["tabAction"], "open")

    def test_panel_survives_plugin_upgrade(self):
        import shutil
        from urllib.request import urlopen
        with tempfile.TemporaryDirectory() as home:
            copy = Path(home) / "plugin"
            shutil.copytree(SERVER.parent, copy)
            with subprocess.Popen(
                [sys.executable, "-B", str(copy / "server.py")],
                env=dict(os.environ, CODEX_HOME=home, CODEX_THREAD_ID="thread-a"),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
            ) as proc:
                print(json.dumps(progress(1, "panel")), file=proc.stdin, flush=True)
                reply = json.loads(proc.stdout.readline())
                url = json.loads(reply["result"]["content"][0]["text"])["url"]
                (copy / "panel.html").unlink()
                with urlopen(url, timeout=3) as response:
                    self.assertEqual(response.read(), (SERVER.parent / "panel.html").read_bytes())

    def test_session_mismatch_stays_a_tool_error(self):
        rejected, valid = self.exchange(
            progress(1, "state", chat="thread-b"), progress(2, "state")
        )
        self.assertTrue(rejected["result"]["isError"])
        self.assertIn("Session mismatch", rejected["result"]["content"][0]["text"])
        self.assertEqual(json.loads(valid["result"]["content"][0]["text"])["plans"], [])

    def test_bad_requests_do_not_end_session(self):
        replies = self.exchange(
            b"{",
            b"\xff",
            b"null",
            [],
            request(True, "ping"),
            dict(id=5, method="ping"),
            request(6, "unknown"),
            request(7, "tools/call", name="missing"),
            request(8, "tools/call", name="progress", arguments=[]),
            progress(9, "state", payload=[]),
            progress(10, "unknown"),
            request(11, "resources/read", uri="ui://missing"),
            request(12, "ping"),
        )
        self.assertEqual(
            [(r["id"], r["error"]["code"]) for r in replies[:-1]],
            [(None, -32700)] * 2
            + [(None, -32600)] * 4
            + [(6, -32601)]
            + [(n, -32602) for n in range(7, 11)]
            + [(11, -32002)],
        )
        self.assertEqual(replies[-1], dict(jsonrpc="2.0", id=12, result={}))

    def test_sidebar_preflight(self):
        def check(action, **payload):
            return progress(1, action, payload=payload)
        replies = self.exchange(
            check("planning", title="Cleanup"),
            check("panel", tabs=[], pending=True),
            check("panel", tabs=[], nativePresent=True),
            check("panel", tabs=[]),
            check("planning", title="QA", background=True),
            check("planning", title="QA", background=True, userRequestedBackground=True),
            check("planning", title="Normal work"),
        )
        data = [json.loads(r["result"]["content"][0]["text"]) for r in replies]
        self.assertEqual([r.get("tabAction") for r in data],
                         ["inspect", "update", "update", "open", "confirm", "background", "inspect"])
        for i, response in enumerate(data):
            self.assertEqual(bool(response.get("openInCodex")), i == 3)
        for response in data[4:6]:
            self.assertNotIn("url", response)
