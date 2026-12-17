import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent / "plugins" / "task-progress"))
import engine


def fixture():
    tests = [
        dict(
            id=k,
            title="Collect " + k,
            expected="correct meal",
            kind="e2e",
            command="pytest -k " + k,
            safe=True,
        )
        for k in ("pickup-1", "pickup-2")
    ]
    return dict(
        id="food",
        title="Food",
        steps=[
            dict(id="a", title="Collect", tests=tests),
            dict(id="b", title="Deliver"),
            dict(id="c", title="Verify"),
        ],
    )


class Engine(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "progress.db"
        self.call("create", **fixture())

    def call(self, action="state", chat="one", **payload):
        args = {"plan": "food", "step": "a", "test": "pickup-1", **payload}
        return engine.apply(self.db, chat, action, args)

    def result(self, run, **data):
        return self.call(
            "result",
            **{
                "status": "passed",
                "run": run,
                "revision": 1,
                "evidence": "PASS pickup-1",
                **data,
            }
        )

    def first(self):
        return self.call()["plans"][0]["steps"][0]

    def finish(self):
        self.result("first")
        self.result("second", test="pickup-2", evidence="pickup-2 ... ok")
        for step in "abc":
            self.call("step", step=step, status="passed", evidence="Verified behavior")

    def test_planning_scoped_and_transient(self):
        before = self.call()["plans"]
        with patch("engine.time.time", return_value=100):
            activity = self.call("planning", title="Prepare the next plan")
        self.assertEqual(activity["plans"], before)
        self.assertEqual(activity["planning"]["title"], "Prepare the next plan")
        with patch("engine.time.time", return_value=101):
            self.assertIsNone(self.call(chat="other")["planning"])
            self.assertEqual(self.call()["planning"], activity["planning"])
        with patch("engine.time.time", return_value=100 + engine.PLANNING_TTL):
            self.assertIsNone(self.call()["planning"])

    def test_cancel_and_resume(self):
        self.call("planning", title="Follow-up")
        self.assertIsNone(self.call("cancel_planning")["planning"])
        self.call("planning", title="Edit")
        changed = self.call("revise", title="Verify order")
        self.assertIsNone(changed["planning"])
        self.assertEqual(changed["plans"][0]["lastAction"], "revise")
        self.assertGreater(changed["plans"][0]["updatedAt"], 0)

    def test_at03_at04_selective_revision(self):
        self.finish()
        old = self.call()["plans"][0]
        self.call("create", **dict(fixture(), id="other"))
        other = self.call()["plans"][0]
        self.call("revise", invalidate=["pickup-1"], event="r1")
        new, untouched = self.call()["plans"]
        self.assertEqual(other, untouched)
        self.assertEqual(old["steps"][1:], new["steps"][1:])
        self.assertEqual(old["steps"][0]["tests"][1], self.first()["tests"][1])
        self.assertEqual(self.first()["tests"][0]["status"], "pending")
        self.result("old")
        self.assertEqual(self.first()["tests"][0]["status"], "pending")
        self.result("current", revision=2)
        self.call("revise", invalidate=["pickup-1"], event="r1")
        self.assertEqual(self.first()["tests"][0]["status"], "passed")

    def test_at05_failed_then_skipped(self):
        self.result("a", status="failed", evidence="wrong item")
        self.result("b", status="skipped", evidence="fixture missing")
        self.assertEqual(self.first()["tests"][0]["status"], "failed")
        with self.assertRaises(ValueError):
            self.call("step", status="passed", evidence="Done")

    def test_at06_reject_false_pass(self):
        for evidence in (
            "exit 0",
            "PASS pickup-10",
            "pickup-1 not ok",
            "pickup-1 skipped",
            "pickup-1 0 passed",
            "PASS pickup-2",
            "pickup-1 failed",
            "PASS pickup-1\nFAIL pickup-1",
        ):
            with self.assertRaises(ValueError, msg=evidence):
                self.result("a", evidence=evidence)
        self.result("a")
        with self.assertRaises(ValueError):
            self.call("step", status="passed", evidence="done")
        with self.assertRaises(ValueError):
            self.call("step", step="b", status="passed")

    def test_at07_expiry(self):
        self.finish()
        t = self.call()["plans"][0]["completed"]
        self.call("create", **dict(fixture(), id="open"))
        with patch("engine.time.time", return_value=t + engine.TTL - 1):
            self.assertEqual(len(self.call()["plans"]), 2)
        with patch("engine.time.time", return_value=t + engine.TTL):
            self.assertEqual([p["id"] for p in self.call()["plans"]], ["open"])

    def test_reopened_does_not_expire(self):
        self.finish()
        t = self.call()["plans"][0]["completed"]
        self.call("revise", title="Changed")
        with patch("engine.time.time", return_value=t + engine.TTL):
            self.assertEqual(self.first()["title"], "Changed")

    def test_at08_concurrent_chats(self):
        def update(k):
            self.call("create", chat=k, **fixture())
            self.result(k, chat=k)

        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(update, "abcd"))
        for k in "abcd":
            self.assertEqual(
                self.call(chat=k)["plans"][0]["steps"][0]["tests"][0]["history"][0][
                    "run"
                ],
                k,
            )
        self.assertEqual(self.first()["tests"][0]["history"], [])

    def test_at10_out_of_order_and_queue(self):
        self.result("new", status="failed", evidence="wrong", at=100)
        self.result("stale", at=99)
        self.result("new", at=101)
        self.assertEqual(self.first()["status"], "failed")
        self.assertEqual(len(self.first()["tests"][0]["history"]), 1)
        self.call("rerun")
        self.call("rerun")
        self.assertEqual(len(self.call()["requests"]), 1)
        self.result("good")
        self.assertEqual(self.call()["requests"], [])
        self.assertEqual(self.first()["tests"][0]["status"], "passed")


if __name__ == "__main__":
    unittest.main()
