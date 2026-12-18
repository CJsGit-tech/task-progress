"""Checks compatibility, proof, revision and recovery contracts on disposable SQLite."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from test_engine import engine, fixture


def spec(kind, **fields):
    check = dict(id=kind, title=kind + " check", expected="verified", kind=kind)
    if kind in ("unit", "integration", "e2e", "regression"):
        check.update(command="python3 -B -m unittest", safe=True)
    check.update(fields)
    return check


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "data.sqlite"

    def call(self, action="state", chat="one", **data):
        state = engine.apply(self.db, chat, action, dict(plan="food", step="a", **data))
        return engine.public_state(state)

    def create(self, *checks, chat="one"):
        plan = fixture()
        plan["steps"][0] = dict(id="a", title="Check", checks=list(checks))
        self.call("create", chat=chat, **plan)

    def checks(self, chat="one"):
        return self.call(chat=chat)["plans"][0]["steps"][0]["checks"]

    def result(self, check, **fields):
        args = dict(check=check, revision=1, run="one", status="passed",
                    evidence="Observed total 42")
        args.update(fields)
        return self.call("result", **args)

    def finish(self):
        self.call("step", status="passed", evidence="Verified")

    def test_ck01_subtypes(self):
        kinds = "unit integration e2e regression visual performance security manual review validation research".split()
        self.create(*(spec(k) for k in kinds))
        checks = self.checks()
        self.assertEqual([c["kind"] for c in checks], kinds)
        self.assertEqual([c["mode"] for c in checks],
                         ["automated"] * 4 + ["evidence"] * 3 + ["human"] + ["evidence"] * 3)

    def test_ck02_invalid_inputs(self):
        for check in [spec("unknown"), spec("manual", mode="automated", command="cmd"),
                      spec("review", mode="invalid"), spec("unit", command=""),
                      spec("visual", safe=True), spec("e2e", mode="evidence", command="", safe=False),
                      spec("visual", mode="automated"), spec("unit", safe="yes")]:
            with self.subTest(check=check), self.assertRaises(ValueError):
                self.create(check)
        with self.assertRaises(ValueError):
            self.create(spec("review"), spec("review"))
        plan = fixture()
        plan["steps"][0]["checks"] = []
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            self.call("create", **plan)
        self.assertEqual(self.call()["plans"], [])

    def test_ck03_zero_checks_still_requires_summary(self):
        self.create()
        with self.assertRaises(ValueError):
            self.call("step", status="passed")
        self.finish()
        self.assertEqual(self.call()["plans"][0]["steps"][0]["status"], "passed")

    def test_ck04_legacy_storage(self):
        self.call("create", **fixture())
        self.result("pickup-1", evidence="PASS pickup-1")
        with closing(sqlite3.connect(self.db)) as db, db:
            plan = json.loads(db.execute("SELECT body FROM progress").fetchone()[0])
            for check in plan["steps"][0]["tests"]:
                check.pop("mode")
                for run in check["history"]:
                    run.pop("mode")
            db.execute("UPDATE progress SET body=?", (json.dumps(plan),))
        old = self.db.read_bytes()
        step = self.call()["plans"][0]["steps"][0]
        self.assertEqual(step["checks"], step["tests"])
        self.assertEqual(step["checks"][0]["mode"], "automated")
        self.assertEqual(self.db.read_bytes(), old)
        self.call("revise", checks=fixture()["steps"][0]["tests"])
        self.assertEqual(self.checks()[0]["history"], plan["steps"][0]["tests"][0]["history"])
        self.assertEqual(self.checks()[0]["status"], "passed")
        self.assertEqual(self.checks()[0]["revision"], 1)

    def test_ck11_evidence_and_reference(self):
        self.create(spec("research"))
        for fields in ({}, {"reference": ""}, {"evidence": "", "reference": "paper"},
                       {"reference": "password=secret"}):
            with self.assertRaises(ValueError):
                self.result("research", **fields)
        self.result("research", reference="report page 8 token=secret")
        check = self.checks()[0]
        self.assertEqual(check["reference"], "report page 8 [REDACTED]")
        self.assertEqual(check["history"][0]["reference"], check["reference"])
        self.assertNotIn(b"secret", self.db.read_bytes())
        self.finish()

    def test_ck12_automated_failure(self):
        self.create(spec("visual", mode="automated", command="snapshot-test"))
        self.result("visual", status="failed", evidence="4 changed pixels")
        with self.assertRaises(ValueError):
            self.result("visual", run="fake", evidence="exit 0", reference="photo")
        with self.assertRaises(ValueError):
            self.finish()
        self.result("visual", run="fixed", evidence="PASS visual")
        self.finish()
        self.assertEqual([x["status"] for x in self.checks()[0]["history"]], ["failed", "passed"])

    def test_ck13_manual_confirmation(self):
        self.create(spec("manual"))
        payload = dict(plan="food", step="a", check="manual", status="passed",
                       revision=1, run="approved", evidence="User verified on device")
        for action in ("result", "confirm", "rerun"):
            with self.assertRaises(ValueError):
                engine.apply(self.db, "one", action, dict(payload, confirmed=True, human=True))
        with self.assertRaises(ValueError):
            self.finish()
        engine.confirm(self.db, "one", payload)
        self.finish()
        self.assertTrue(self.checks()[0]["history"][0]["confirmed"])
        self.call("revise", invalidate=["manual"])
        engine.confirm(self.db, "one", dict(payload, run="old"))
        self.assertNotIn("confirmed", self.checks()[0])
        with self.assertRaises(ValueError):
            self.finish()

    def test_ck13_legacy_writer_cannot_certify_manual(self):
        self.create(spec("manual"))
        with closing(sqlite3.connect(self.db)) as db, db:
            plan = json.loads(db.execute("SELECT body FROM progress").fetchone()[0])
            check = plan["steps"][0]["tests"][0]
            check.update(status="passed", evidence="PASS manual")
            check["history"].append(dict(status="passed", revision=1, run="fake"))
            db.execute("UPDATE progress SET body=?", (json.dumps(plan),))
        self.assertEqual(self.checks()[0]["status"], "blocked")
        from status import snapshot
        summary = snapshot(self.db, ["one"])["chats"]["one"]["latestPlan"]
        self.assertEqual(summary["checks"], {"blocked": 1})
        self.assertEqual(summary["tests"], summary["checks"])
        self.assertFalse(summary["completed"])
        with self.assertRaises(ValueError):
            self.finish()

    def test_ck14_stale_evidence(self):
        self.create(spec("review"))
        self.result("review", reference="draft 1")
        self.call("revise", checks=[spec("review", expected="draft 2")])
        self.result("review", run="late", reference="draft 1")
        check = self.checks()[0]
        self.assertEqual(check["status"], "pending")
        self.assertNotIn("reference", check)
        self.assertEqual(check["history"][0]["reference"], "draft 1")
        with self.assertRaises(ValueError):
            self.finish()

    def test_ck15_skipped_required_check(self):
        self.create(spec("security"))
        self.result("security", status="skipped", evidence="Permission unavailable")
        self.assertEqual(self.call()["plans"][0]["steps"][0]["status"], "blocked")
        with self.assertRaises(ValueError):
            self.finish()

    def test_ck20_only_affected_checks_reopen(self):
        self.create(spec("visual"), spec("review"))
        self.result("visual", reference="screen.png")
        self.result("review", reference="spec.md")
        untouched = self.checks()[1]
        self.call("rerun", check="visual")
        request = self.call()["requests"][0]
        self.assertEqual(request["check"], request["test"])
        self.call("revise", checks=[spec("visual", mode="automated", command="screenshots"),
                                    spec("review")])
        self.assertEqual(self.call()["requests"], [])
        self.assertEqual(self.checks()[0]["status"], "pending")
        self.assertEqual(self.checks()[1], untouched)

    def test_ck21_replay_after_disconnect(self):
        self.create(spec("validation"))
        self.call("rerun", check="validation")
        queued = self.call()["requests"]
        offline = self.db.with_suffix(".offline")
        update = dict(event="offline1", at=100, reference="data.csv row 4")
        self.db.rename(offline)
        self.db.mkdir()  # Temporarily make the service database unavailable.
        try:
            with self.assertRaises(sqlite3.OperationalError):
                self.result("validation", **update)
        finally:
            self.db.rmdir()
            offline.rename(self.db)
        self.assertEqual(self.call()["requests"], queued)
        for _ in range(2):
            self.result("validation", **update)
        self.assertEqual(len(self.checks()[0]["history"]), 1)
        self.assertEqual(self.call()["requests"], [])
        self.finish()

    def test_ck22_concurrent_checks(self):
        def update(chat):
            self.create(spec("validation"), chat=chat)
            self.result("validation", chat=chat, reference=chat)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(update, "abc"))
        for chat in "abc":
            self.assertEqual(self.checks(chat)[0]["history"][0]["reference"], chat)
