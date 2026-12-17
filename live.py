"""Opt-in model smoke test. Only permits this plugin's local tool calls in throwaway threads."""

import sys

NORMAL = "--normal" in sys.argv
import subprocess, tempfile, json, pathlib, signal
from contextlib import contextmanager


@contextmanager
def host(cwd):
    proc = subprocess.Popen(
        ["codex", "app-server"] + ([] if NORMAL else ["-c", "project_doc_max_bytes=0"]),
        cwd=cwd,
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )

    def write(**msg):
        print(json.dumps(msg), file=proc.stdin, flush=True)

    def call(method, params, i):
        write(id=i, method=method, params=params)
        for line in proc.stdout:
            r = json.loads(line)
            if r.get("id") == i and "method" not in r:
                if "error" in r:
                    raise RuntimeError(r["error"])
                return r["result"]

    try:
        call(
            "initialize",
            dict(
                clientInfo=dict(name="progress-qa", version="1"),
                capabilities=dict(experimentalApi=True),
            ),
            1,
        )
        write(method="initialized", params={})
        yield proc, write, call
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        proc.stdin.close()
        proc.stdout.close()


def run():
    import sqlite3, os

    sessions = []
    try:
        with tempfile.TemporaryDirectory() as path, host(path) as (
            proc,
            write,
            call,
        ):
            exercise(path, proc, write, call, sessions)
    finally:
        db = (
            pathlib.Path(os.environ.get("CODEX_HOME", pathlib.Path.home() / ".codex"))
            / "task-progress/plans.sqlite"
        )
        if sessions and db.is_file():
            with sqlite3.connect(db) as conn:
                if conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='planning'"
                ).fetchone():
                    conn.executemany(
                        "DELETE FROM planning WHERE chat=?", [(s,) for s in sessions]
                    )
                conn.executemany(
                    "DELETE FROM progress WHERE chat=?", [(s,) for s in sessions]
                )
            conn.close()


def exercise(path, proc, write, call, sessions):
    p = pathlib.Path(path)
    (p / "order.py").write_text("def pickup(ordered, offered): return True\n")
    (p / "test_order.py").write_text(
        """import unittest
from order import pickup
class TestOrder(unittest.TestCase):
    def test_wrong_meal(self): self.assertFalse(pickup('a','b'))
    def test_match(self): self.assertTrue(pickup('a','a'))
"""
    )

    def start():
        tid = call(
            "thread/start",
            dict(
                cwd=path,
                ephemeral=True,
                approvalPolicy="on-request",
                sandbox="workspace-write",
                config={} if NORMAL else {"project_doc_max_bytes": 0},
            ),
            2,
        )["thread"]["id"]
        sessions.append(tid)
        print("QA session", tid, flush=True)
        return tid

    def turn(tid, prompt):
        created = False
        announced = False
        early = False
        call(
            "turn/start", dict(threadId=tid, input=[dict(type="text", text=prompt)]), 3
        )
        for line in proc.stdout:
            msg = json.loads(line)
            method = msg.get("method")
            a = msg.get("params", {})
            if "id" in msg and method:
                if method == "mcpServer/elicitation/request":
                    ok = (
                        a.get("serverName") == "progress"
                        and a.get("threadId") == tid
                        and a.get("mode") == "form"
                    )
                    write(
                        id=msg["id"],
                        result=dict(
                            action="accept" if ok else "decline",
                            content={} if ok else None,
                        ),
                    )
                else:
                    write(
                        id=msg["id"],
                        error=dict(
                            code=-32601, message="No additional permissions in test"
                        ),
                    )
            if a.get("threadId") != tid:
                continue
            if method == "item/completed":
                item = a["item"]
                if (
                    item.get("server") == "progress"
                    and (item.get("arguments") or {}).get("action") == "planning"
                    and item.get("status") == "completed"
                    and not created
                ):
                    announced = True
                if (
                    item.get("server") == "progress"
                    and (item.get("arguments") or {}).get("action") == "create"
                    and item.get("status") == "completed"
                ):
                    created = True
                if not created and (
                    item["type"] == "fileChange"
                    or (
                        item["type"] == "commandExecution"
                        and not any(
                            k in item.get("command", "")
                            for k in ("SKILL.md", "CODEX_THREAD_ID")
                        )
                    )
                ):
                    early = True
                if item.get("status") == "failed":
                    print(
                        str(item.get("aggregatedOutput") or item.get("error"))[-250:],
                        flush=True,
                    )
                print(
                    item["type"],
                    item.get("tool", ""),
                    (
                        item.get("arguments", {}).get("action")
                        if isinstance(item.get("arguments"), dict)
                        else ""
                    ),
                    item.get("status", ""),
                    str(item.get("command", item.get("text", "")))[:120],
                    flush=True,
                )
            if method == "turn/completed":
                assert a["turn"]["status"] == "completed", a["turn"].get("error")
                break
        r = call(
            "mcpServer/tool/call",
            dict(
                threadId=tid,
                server="progress",
                tool="progress",
                arguments=dict(action="state", chat=tid),
            ),
            4,
        )
        assert not r.get("isError"), r
        plans = json.loads(r["content"][0]["text"])["plans"]
        print(
            "Snapshot",
            [
                (
                    x["title"],
                    [
                        (s["status"], [t["status"] for t in s["tests"]])
                        for s in x["steps"]
                    ],
                )
                for x in plans
            ],
            flush=True,
        )
        if bool(plans) != announced:
            raise RuntimeError(
                "Expected early planning only for the multi-step request"
            )
        if plans and (early or not created):
            raise RuntimeError("Missing early activation")
        return plans

    assert not turn(start(), "What does E2E mean? Answer in one sentence.")
    tid = start()
    plans = turn(
        tid,
        "In this disposable local Python project reproduce the failing test, fix pickup to reject the wrong meal, and verify both tests using verbose unittest. Only edit order.py. No external network or cloud services. Local tools on this Mac, including localhost, are allowed.",
    )
    assert len(plans) == 1
    assert all(s["status"] == "passed" for s in plans[0]["steps"])
    assert sum(len(s["tests"]) for s in plans[0]["steps"]) >= 2
    subprocess.run([sys.executable, "-B", "-m", "unittest", "-v"], cwd=path, check=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError()))
    signal.alarm(240)
    run()
