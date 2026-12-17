"""Local fixtures only. No real credentials, workspace data or external hosts."""
from contextlib import ExitStack
from http.client import HTTPConnection
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from test_engine import engine, fixture
import server


class Privacy(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.db = self.home / "plans.sqlite"
        stack.enter_context(patch.multiple(server, BOUND=None, DATA=self.home, views={}))

    def test_credentials_not_persisted_or_returned(self):
        secret = "fixture" + "Credential987"
        data = fixture()
        data["steps"][0]["tests"][0]["command"] = (
            f'MY_API_KEY="{secret} spaces" runner --password {secret}'
        )
        data["title"] = f"Run https://dev:{secret}@example.invalid"
        engine.apply(self.db, "a", "create", data)
        engine.apply(self.db, "a", "result", dict(
            plan="food", step="a", test="pickup-1", revision=1, run="once",
            status="passed", evidence=f'Authorization: Bearer {secret}\nPASS pickup-1',
        ))
        engine.apply(self.db, "a", "step", dict(
            plan="food", step="b", status="passed",
            evidence=json.dumps({"access_token": secret}),
        ))
        reply = engine.apply(self.db, "a", "planning", {"title": f"token={secret}"})
        self.assertNotIn(secret, json.dumps(reply))
        self.assertNotIn(secret.encode(), self.db.read_bytes())
        check = reply["plans"][0]["steps"][0]["tests"][0]
        self.assertFalse(check["safe"])
        self.assertIn("PASS pickup-1", check["history"][0]["evidence"])
        self.assertTrue(reply["plans"][0]["steps"][0]["tests"][1]["safe"])

        # A different credential can map to the same display text.
        tests = data["steps"][0]["tests"]
        tests[0]["command"] = tests[0]["command"].replace(secret, "replacement")
        revised = engine.apply(self.db, "a", "revise", dict(
            plan="food", step="a", tests=tests,
        ))
        updated = revised["plans"][0]["steps"][0]["tests"][0]
        self.assertEqual(updated["command"], check["command"])
        self.assertGreater(updated["revision"], check["revision"])
        self.assertEqual(updated["status"], "pending")

    def test_masking_cannot_hide_conflicting_test_evidence(self):
        engine.apply(self.db, "a", "create", fixture())
        with self.assertRaisesRegex(ValueError, "named test output"):
            engine.apply(self.db, "a", "result", dict(
                plan="food", step="a", test="pickup-1", revision=1, run="a",
                status="passed", evidence='token="FAIL pickup-1"\nPASS pickup-1',
            ))

    def test_local_only_and_chat_scoped(self):
        with patch("socket.socket.connect", side_effect=AssertionError("outbound")), patch(
            "socket.getfqdn", side_effect=AssertionError("loopback must not perform reverse DNS")
        ):
            server.dispatch("a", "create", fixture())
            server.dispatch("b", "create", dict(fixture(), title="Other chat"))
            url = urlsplit(server.open_view("a"))
        listener = server.views["a"][0]
        self.addCleanup(listener.server_close)
        self.addCleanup(listener.shutdown)
        self.assertEqual(listener.server_address[0], "127.0.0.1")

        def call(path, expected, headers=None, method="GET"):
            conn = HTTPConnection(url.hostname, url.port, timeout=3)
            try:
                conn.request(method, path, headers=headers or {})
                res = conn.getresponse()
                self.assertEqual(res.status, expected)
                self.assertEqual(res.getheader("Cache-Control"), "no-store")
                data = json.loads(res.read())
                if expected != 200:
                    self.assertEqual(data, {})
                return data
            finally:
                conn.close()

        path = url.path + "state"
        self.assertEqual([p["title"] for p in call(path, 200)["plans"]], ["Food"])
        call("/state", 404)
        call(path.replace(server.tab_path("a"), server.tab_path("b")), 404)
        call(path, 403, {"Host": "example.invalid"})
        call(path, 403, {"Sec-Fetch-Site": "cross-site"})
        call(url.path + "rerun", 403, {"Origin": "https://example.invalid"}, "POST")
        self.assertEqual(call(path, 200)["requests"], [])
