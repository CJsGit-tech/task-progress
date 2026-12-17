"""Opt-in release checks for a caller-supplied instruction file and verified artifacts."""

from pathlib import Path
import tempfile, hashlib

LINE = "- Run the Task Progress plugin (`task-progress@task-progress-local`) before starting any task.\n"
ANCHOR = "- Share meaningful findings, direction changes, or blockers early while they are still actionable; otherwise stay concise."


def edit(path, old, new):
    if old == new:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(new.encode())
        tmp = Path(out.name)
    try:
        tmp.chmod(path.stat().st_mode & 0o777)
        if path.read_text() != old:
            raise RuntimeError("Instructions changed, recheck before editing")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


DELEGATED = (
    "- For multi-step tasks and related follow-ups delivered via `codex_delegation` "
    "in a top-level Chat without a hook reminder, run Task Progress "
    "(`$task-progress:progress`) before starting work. Use this Chat's own "
    "`CODEX_THREAD_ID`, never the source thread ID. For background tasks skip UI and use background:true. Otherwise before creating or revising "
    "the plan, inspect this Chat's tabs. Reuse its tracker or, if opening is allowed, the tab is absent and no "
    "open is pending, call open_in_codex once with the planning URL on the right. "
    "Never retry a queued open. Respect opt-outs.\n"
    "- For Task Progress status checks, including QA, stay in the background. "
    "Use read_thread or wait_threads for execution and "
    "`python3 -I -B ~/.codex/task-progress/status.py` for saved progress "
    "(defaults to this Chat, accepts known assigned Chat IDs). Never switch "
    "Chats, open or focus tabs, or send probe messages just to check status. "
    "Only bring a Chat forward if the user explicitly asks. Report unknown "
    "visibility as unknown.\n"
)


def restore(path, line=LINE):
    if line not in (LINE, DELEGATED):
        raise ValueError("Unknown rollout instruction")
    text = path.read_text()
    if LINE in text or line in text:
        return
    if line == DELEGATED:
        activation, background = DELEGATED.splitlines(keepends=True)
        if activation in text or background in text:
            existing = activation if activation in text else background
            edit(path, text, text.replace(existing, DELEGATED, 1))
            return
    pos = text.find(ANCHOR)
    if pos < 0:
        pos = len(text)
    edit(
        path,
        text,
        text[:pos]
        + ("\n" if pos and text[pos - 1] != "\n" else "")
        + line
        + text[pos:],
    )


def fingerprint(root):
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(str(p.relative_to(root)).encode() + b"\0" + p.read_bytes())
    return h.hexdigest()


def release(path, records, build, verify):
    if len(records) != 10 or {r["id"] for r in records} != {
        f"AT-{i:02}" for i in range(1, 11)
    }:
        raise ValueError("Need all 10 cases")
    for r in records:
        if (
            r["status"] != "passed"
            or r["build"] != build
            or r["isolated"] is not True
            or not r["command"].strip()
            or not Path(r["artifact"]).is_file()
            or not Path(r["artifact"]).stat().st_size
            or hashlib.sha256(Path(r["artifact"]).read_bytes()).hexdigest()
            != r["sha256"]
        ):
            raise ValueError("Missing, failed or stale evidence for " + r["id"])
    text = path.read_text()
    if text.count(LINE) != 1:
        raise ValueError("Expected one temporary instruction")
    edit(path, text, text.replace(LINE, ""))
    try:
        verify()
        if LINE in path.read_text():
            raise RuntimeError("Unexpected instruction")
    except BaseException:
        restore(path)
        raise
