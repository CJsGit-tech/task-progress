"""Passive Task Progress summaries for explicitly identified local chats."""
import argparse
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import time


def summarize(body):
    plan = json.loads(body)
    steps = plan["steps"]
    # This standalone reader cannot import the plugin. Mirror the legacy writer
    # guard in engine.load_plan without updating the underlying database.
    counts = Counter()
    for step in steps:
        for check in step.get("checks", step.get("tests", [])):
            mode = check.get("mode", "automated")
            status = check["status"]
            if mode != "automated" and status == "passed":
                last = check["history"][-1] if check["history"] else {}
                proof = "confirmed" if mode == "human" else "reference"
                if (last.get("mode") != mode or last.get("revision") != check["revision"]
                        or last.get("status") != "passed" or not last.get(proof)):
                    status = step["status"] = "blocked"
                    plan["completed"] = None
            counts[status] += 1
    return dict(
        title=plan["title"], updatedAt=plan["updatedAt"],
        completed=plan["completed"] is not None,
        steps=dict(Counter(step["status"] for step in steps)),
        total=len(steps),
        checks=counts, tests=counts,  # compatibility with 0.3.x callers
        queuedReruns=len(plan["requests"]),
    )


def snapshot(path, chats):
    if not chats or any(not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", c) for c in chats):
        raise ValueError("Use explicit local chat IDs")
    result = {c: dict(planning=None, latestPlan=None, panelConnection="unknown",
                      visible="unknown") for c in chats}
    if not path.is_file():
        return dict(store="missing", chats=result)
    # Do not call engine.apply: even 'state' writes retention changes.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro",
                                 uri=True, timeout=1)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        now = time.time()
        for chat, item in result.items():
            intent = db.execute(
                "SELECT title,at FROM planning WHERE chat=? AND at>?",
                (chat, now - 180),
            ).fetchone()
            if intent:
                item["planning"] = dict(title=intent[0], at=intent[1])
            row = db.execute(
                "SELECT body FROM progress WHERE chat=? AND "
                "(completed IS NULL OR completed>?) ORDER BY position DESC LIMIT 1",
                (chat, now - 14 * 86400),
            ).fetchone()
            if row:
                item["latestPlan"] = summarize(row[0])
    return dict(store="ok", chats=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chat", nargs="*", help="Known chat ID (default: current chat)")
    args = parser.parse_args()
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        data = snapshot(home / "task-progress/plans.sqlite",
                        args.chat or [os.environ.get("CODEX_THREAD_ID", "")])
    except (ValueError, sqlite3.Error, OSError, KeyError, TypeError):
        parser.error("Unable to read progress. Check chat ID and local store.")
    print(json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    main()
