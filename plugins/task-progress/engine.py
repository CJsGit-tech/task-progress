"""Local, transactional Task Progress store. No command execution or network access."""

import json
import math
import re
import sqlite3
import time
from contextlib import closing

TTL = 14 * 86400
PLANNING_TTL = 180
STATES = {"running", "passed", "failed", "blocked", "skipped"}
OPEN = {"failed", "blocked", "skipped"}
AUTOMATED = {"unit", "integration", "e2e", "regression"}
KINDS = AUTOMATED | {"visual", "performance", "security", "manual", "review",
                     "validation", "research"}
MASK = "[REDACTED]"
_CREDENTIALS = re.compile(
    r"""(?ix)
    (?:\b(?:bearer|authorization[ \t]*:[ \t]*basic)[ \t]+[a-z0-9._~+/=-]+)
    |(?:\b(?:https?|postgres(?:ql)?|mysql)://[^/\s@]+@)
    |(?:\b(?:sk-|gh[pousr]_|github_pat_)[a-z0-9_-]{16,}\b)
    |(?:\b(?:[a-z0-9]+[_-])*(?:token|api[_-]?key|password|passwd|secret|access[_-]?key)
       ["']?[ \t]*[:=][ \t]*
       |--(?:[a-z0-9]+-)*(?:token|api-key|password|secret)[ \t]+)
      (?:"(?:\\.|[^"\\\n])*"|'[^'\n]*'|[^\s,;&]+)
    """
)


def redact(text):
    """Best effort for common inline credentials. Never log the source text."""
    return _CREDENTIALS.sub(MASK, text)


def require(valid, message):
    if not valid:
        raise ValueError(message)


def field(data, key, limit=1024):
    value = data.get(key)
    require(
        isinstance(value, str) and value.strip() and len(value) <= limit,
        f"{key} must be nonempty text up to {limit} characters",
    )
    value = value.strip()
    return redact(value) if key in ("title", "expected", "command", "evidence", "reference") else value


def find(items, key):
    for item in items:
        if item["id"] == key:
            return item
    raise ValueError(f"Unknown ID {key}")


def items(data, key, make):
    source = data.get(key, [])
    require(
        isinstance(source, list) and all(isinstance(x, dict) for x in source),
        f"Invalid {key}",
    )
    result = [make(x) for x in source]
    require(len({x["id"] for x in result}) == len(source), f"Duplicate IDs in {key}")
    return result


def normalize(data):
    """Accept both vocabularies at the boundary. Keep one on-disk representation."""
    data = dict(data)
    for new, old in (("checks", "tests"), ("check", "test")):
        if new in data:
            require(old not in data or data[old] == data[new], f"Conflicting {new} and {old}")
            data[old] = data.pop(new)
    return data


def public_state(state):
    """Expose new names while retaining legacy clients and stored histories."""
    for plan in state["plans"]:
        for step in plan["steps"]:
            step["checks"] = step["tests"]
            for check in step["checks"]:
                check.setdefault("mode", "automated")
    for request in state["requests"]:
        request["check"] = request["test"]
    return state


def make_test(data):
    kind = field(data, "kind").lower()
    require(kind in KINDS, "Unknown check kind")
    default = "human" if kind == "manual" else "automated" if kind in AUTOMATED else "evidence"
    mode = data.get("mode", default)
    require(mode in ("automated", "evidence", "human"), "Unknown verification mode")
    require((kind == "manual") == (mode == "human"), "Manual checks require human verification")
    require(kind not in AUTOMATED or mode == "automated", "Test kinds require automated output")
    require(type(data.get("safe", False)) is bool, "Expected a boolean safe flag")
    require(mode == "automated" or not data.get("safe"), "Only automated checks can auto-run")
    require(mode == "automated" or not data.get("command"), "Commands require automated mode")
    command = field(data, "command", 4096) if mode == "automated" else ""

    return dict(
        id=field(data, "id"),
        title=field(data, "title"),
        kind=kind,
        mode=mode,
        expected=field(data, "expected"),
        command=command,
        safe=data.get("safe") is True and MASK not in command,
        status="pending",
        evidence="",
        revision=1,
        history=[],
        at=0,
    )


def make_step(data):
    data = normalize(data)
    return dict(
        id=field(data, "id"),
        title=field(data, "title"),
        tests=items(data, "tests", make_test),
        status="pending",
        evidence="",
        at=0,
    )


def proves_pass(test, evidence):
    # Require a named positive result on the same line, never a process exit code.
    # Reject conflicting output for this check, including earlier passes followed by failure.
    names = [
        re.compile(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])")
        for n in (test["id"], test["title"])
    ]
    for line in evidence.splitlines():
        if any(n.search(line) for n in names) and re.search(
            r"\b(fail(ed|ures?)?|error|skip(ped)?|blocked|not ok|xfail|xpass)\b",
            line,
            re.I,
        ):
            return False
    for line in evidence.splitlines():
        if re.search(
            r"\b(?:fail(?:ed|ures?)?|errors?|not|skip(?:ped)?|xfail|xpass|pending|blocked|todo|0 passed)\b|[✗✕]",
            line,
            re.I,
        ):
            continue
        for name in (test["id"], test["title"]):
            match = re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", line)
            if match:
                rest = line[: match.start()] + " " + line[match.end() :]
                if re.search(
                    r"^\s*(?:PASS(?:ED)?\b|ok\b|[✓✔])|(?:\bPASS(?:ED)?|\bok|[✓✔])\s*(?:\[.*?\]|\(.*?\))?\s*$",
                    rest,
                    re.I,
                ):
                    return True
    return False


def revise(plan, step, data):
    # A changed test retains run history but needs a fresh result.
    previous = {t["id"]: t for t in step["tests"]}
    tests = items(data, "tests", make_test) if "tests" in data else step["tests"]
    affected = data.get("invalidate", [] if "tests" in data else list(previous))
    require(
        isinstance(affected, list) and all(isinstance(i, str) for i in affected),
        "invalidate must be a list of test IDs",
    )
    ids = {t["id"] for t in tests}
    require(set(affected) <= ids, "Unknown test to invalidate")
    require(
        not (previous.keys() - ids)
        or data.get("remove") == sorted(previous.keys() - ids),
        "Explicitly list removed test IDs in remove (sorted) to avoid discarding checks",
    )
    for i, test in enumerate(tests):
        old = previous.get(test["id"])
        if old is None:
            test["revision"] = plan["generation"]
        elif (
            test["id"] in affected
            # Two different credentials can produce identical masked commands.
            or ("tests" in data and MASK in test["command"])
            or test.get("mode", "automated") != old.get("mode", "automated")
            or any(
                test[k] != old[k]
                for k in ("title", "kind", "command", "expected", "safe")
            )
        ):
            test.pop("reference", None)
            test.pop("confirmed", None)
            test.update(
                history=old["history"],
                revision=plan["generation"],
                status="pending",
                evidence="",
                at=0,
            )
        else:
            tests[i] = old
    step.update(tests=tests, status="running", evidence="")
    if "title" in data:
        step["title"] = field(data, "title")
    retained = {t["id"] for t in tests if t["revision"] != plan["generation"]}
    plan["requests"] = [
        r for r in plan["requests"] if r["step"] != step["id"] or r["test"] in retained
    ]


def change(plan, action, data, stamp, *, human=False):
    sid = field(data, "step")
    if action == "revise" and not any(s["id"] == sid for s in plan["steps"]):
        require(len(plan["steps"]) < 7, "Split work into another plan")
        step = make_step(dict(data, id=sid))
        step["at"] = stamp
        plan["steps"].append(step)
        return True
    step = find(plan["steps"], sid)
    if action in ("step", "revise") and stamp < step["at"]:
        return False
    if action == "revise":
        plan["generation"] += 1
        revise(plan, step, data)
    elif action == "step":
        status = field(data, "status")
        require(status in STATES, "Invalid step status")
        if status == "passed":
            require(
                all(t["status"] == "passed" for t in step["tests"]),
                "Required checks remain open",
            )
            require(
                not any(r["step"] == sid for r in plan["requests"]), "Rerun outstanding"
            )
        step.update(
            status=status,
            evidence=(
                field(data, "evidence", 8192)
                if status == "passed" or data.get("evidence")
                else ""
            ),
        )
    else:
        require(action in ("result", "rerun"), "Unknown action")
        test = find(step["tests"], field(data, "test"))
        mode = test.get("mode", "automated")
        if human:
            require(mode == "human" and data.get("status") == "passed",
                    "Only manual checks can be confirmed")
        request = dict(plan=plan["id"], step=sid, test=test["id"])
        if action == "rerun":
            require(mode != "human", "Manual confirmation cannot be queued")
            if request in plan["requests"]:
                return False
            plan["requests"].append(request)
        else:
            run = field(data, "run")
            status = field(data, "status")
            require(status in STATES, "Invalid result status")
            require(
                type(data.get("revision")) is int,
                "Supply current integer test revision",
            )
            if data["revision"] != test["revision"] or stamp < test["at"]:
                return False
            if any(
                h["run"] == run and (h["status"] != "running" or status == "running")
                for h in test["history"]
            ):
                return False
            evidence = field(data, "evidence", 8192) if status != "running" else ""
            details = {}
            if mode == "evidence" and (status == "passed" or data.get("reference")):
                reference = field(data, "reference", 4096)
                require(reference != MASK and evidence != MASK, "Supply public evidence")
                details["reference"] = reference
            if status == "passed" and mode == "human":
                require(human, "Use the human confirmation channel")
                details["confirmed"] = True
            if status == "passed" and mode == "automated":
                require(
                    proves_pass(test, evidence) and proves_pass(test, data["evidence"]),
                    "Provide matching named test output",
                )
            test["history"].append(
                dict(
                    status=status,
                    evidence=evidence,
                    mode=mode,
                    **details,
                    run=run,
                    revision=test["revision"],
                    at=stamp,
                )
            )
            if test["status"] != "failed" or status not in ("blocked", "skipped"):
                test.pop("reference", None)
                test.pop("confirmed", None)
                test.update(status=status, evidence=evidence, **details)
            test["at"] = stamp
            if request in plan["requests"] and status != "running":
                plan["requests"].remove(request)
        step.update(status="running", evidence="")
    if any(t["status"] in OPEN for t in step["tests"]):
        step["status"] = (
            "failed"
            if any(t["status"] == "failed" for t in step["tests"])
            else "blocked"
        )
    step["at"] = max(stamp, step["at"])
    return True


def load_plan(body):
    """A legacy writer cannot certify a reference or human approval."""
    plan = json.loads(body)
    for step in plan["steps"]:
        for check in step["tests"]:
            mode = check.get("mode", "automated")
            if mode == "automated" or check["status"] != "passed":
                continue
            last = check["history"][-1] if check["history"] else {}
            proof = "confirmed" if mode == "human" else "reference"
            if (last.get("mode") != mode or last.get("revision") != check["revision"]
                    or last.get("status") != "passed" or not last.get(proof)):
                check.update(status="blocked", evidence="Missing current verification")
                check.pop(proof, None)
                step.update(status="blocked", evidence="")
                plan["completed"] = None
    return plan


def apply(db_path, chat, action, payload):
    return _apply(db_path, chat, action, payload)


def confirm(db_path, chat, payload):
    """Only for the dedicated user confirmation path, never expose as an MCP action."""
    return _apply(db_path, chat, "result", payload, human=True)


def _apply(db_path, chat, action, payload, *, human=False):
    """Serialize each transition with its snapshot. Only chat-bound data leaves the store."""
    require(
        isinstance(chat, str) and chat.strip() and isinstance(payload, dict),
        "Invalid chat or payload",
    )
    payload = normalize(payload)
    with closing(sqlite3.connect(db_path, timeout=10)) as db, db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            """CREATE TABLE IF NOT EXISTS progress(
            chat TEXT, id TEXT, position INTEGER, completed REAL, body TEXT, PRIMARY KEY(chat,id))"""
        )
        now = time.time()
        db.execute("DELETE FROM progress WHERE completed <= ?", (now - TTL,))
        # An intent is transient. It must never reopen an existing plan, invent
        # a checklist, or leak into the next chat if the agent is interrupted.
        db.execute(
            "CREATE TABLE IF NOT EXISTS planning(chat TEXT PRIMARY KEY, title TEXT, at REAL)"
        )
        db.execute("DELETE FROM planning WHERE at <= ?", (now - PLANNING_TTL,))
        if action == "planning":
            db.execute(
                "INSERT OR REPLACE INTO planning VALUES(?,?,?)",
                (chat, field(payload, "title", 200), now),
            )
        elif action == "cancel_planning":
            db.execute("DELETE FROM planning WHERE chat=?", (chat,))
        elif action != "state":
            pid = field(payload, "id" if action == "create" else "plan")
            row = db.execute(
                "SELECT body FROM progress WHERE chat=? AND id=?", (chat, pid)
            ).fetchone()
            stamp = payload.get("at", now)
            require(
                type(stamp) in (float, int)
                and math.isfinite(stamp)
                and 0 <= stamp <= now + 60,
                "Invalid epoch seconds",
            )
            event = field(payload, "event") if "event" in payload else None
            if row:
                plan = load_plan(row[0])
                updated = (
                    action != "create"
                    and event not in plan["events"]
                    and change(plan, action, payload, stamp, human=human)
                )
            else:
                require(action == "create", "Plan not found in this chat")
                steps = items(payload, "steps", make_step)
                require(3 <= len(steps) <= 7, "Expected 3 to 7 steps")
                plan = dict(
                    id=pid,
                    title=field(payload, "title"),
                    steps=steps,
                    generation=1,
                    events=[],
                    requests=[],
                )
                updated = True
            if updated:
                if action in ("create", "revise", "step"):
                    db.execute(
                        "DELETE FROM planning WHERE chat=? AND at<=?", (chat, stamp)
                    )
                plan.update(updatedAt=now, lastAction=action)
                if event:
                    plan["events"].append(event)
                completed = (
                    now if all(s["status"] == "passed" for s in plan["steps"]) else None
                )
                plan["completed"] = completed
                db.execute(
                    """INSERT OR REPLACE INTO progress SELECT ?,?,coalesce(max(position),0)+1,?,?
                              FROM progress WHERE chat=?""",
                    (chat, pid, completed, json.dumps(plan), chat),
                )
        plans = [
            load_plan(row[0])
            for row in db.execute(
                "SELECT body FROM progress WHERE chat=? ORDER BY position DESC", (chat,)
            )
        ]
        requests = []
        for plan in plans:
            requests.extend(plan.pop("requests"))
            del plan["events"], plan["generation"]
        intent = db.execute(
            "SELECT title, at FROM planning WHERE chat=?", (chat,)
        ).fetchone()
        return dict(
            plans=plans,
            requests=requests,
            planning=dict(title=intent[0], at=intent[1]) if intent else None,
        )
