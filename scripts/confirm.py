"""Personally confirm one pending Manual check in a trusted local terminal."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/task-progress"))
import engine


def lookup(path, plan, step, check, revision, chat=None):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for owner, body in db.execute("SELECT chat,body FROM progress WHERE id=?", (plan,)):
            if chat is not None and owner != chat:
                continue
            saved = engine.load_plan(body)
            for item in saved["steps"]:
                if item["id"] != step:
                    continue
                for row in item["tests"]:
                    if (row["id"] == check and row["revision"] == revision
                            and row.get("mode") == "human" and row["status"] != "passed"):
                        yield owner, saved["title"], item["title"], row


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        usage="%(prog)s [--find | CHAT] PLAN STEP CHECK REVISION")
    parser.add_argument("--find", action="store_true", help="List matching chat IDs without changing anything")
    parser.add_argument("chat", nargs="?")
    parser.add_argument("plan")
    parser.add_argument("step")
    parser.add_argument("check")
    parser.add_argument("revision", type=int)
    args = parser.parse_args()
    if args.find == bool(args.chat):
        parser.error("Specify either --find or a chat ID")
    db = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex").expanduser() / "task-progress/plans.sqlite"
    matches = list(lookup(db, args.plan, args.step, args.check, args.revision, args.chat))
    if not matches:
        parser.error("No matching outstanding Manual check at that revision")
    for owner, plan, step, row in matches:
        # Escape untrusted terminal control sequences from plan text.
        print("Chat", repr(owner), "Plan", repr(plan), "Step", repr(step))
        print("Check", repr(row["title"]), "Revision", args.revision)
        print("Expected", repr(row["expected"]))
    if args.find:
        return
    if os.environ.get("CODEX_THREAD_ID") or not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.error("Confirm personally in a separate interactive terminal")
    observation = input("What did you verify? Do not include secrets. ").strip()
    if not observation or input("Type CONFIRM to approve this check: ") != "CONFIRM":
        parser.error("Cancelled without confirming")
    run = uuid4().hex
    result = engine.confirm(db, args.chat, dict(plan=args.plan, step=args.step, check=args.check,
        revision=args.revision, run=run, status="passed", evidence=observation))
    if not any(h["run"] == run and h.get("confirmed") for plan in result["plans"]
               for step in plan["steps"] for check in step["tests"] for h in check["history"]):
        parser.error("Check changed. Review the latest revision.")
    print("Confirmed. Codex can verify this step on its next update.")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt, ValueError, sqlite3.Error, OSError) as exc:
        sys.exit(f"Confirmation stopped. {exc}")
