"""Manage one dedicated local marketplace. Never trust a hook automatically."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve()
DATA = HOME / "task-progress"
RULES = HOME / "AGENTS.md"
HELPER = DATA / "status.py"
MARKET = "task-progress-local"
PLUGIN = "task-progress@" + MARKET
BACKUP = DATA / "AGENTS.before-enhanced.md"
MANAGED = DATA / "enhanced-block.txt"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def read(path):
    return path.read_bytes() if path.exists() else b""


def atomic(path, content):
    require(not path.is_symlink(), f"Refusing symbolic link {path}")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        out.write(content)
    try:
        if path.is_file():
            tmp.chmod(path.stat().st_mode & 0o777)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def edit_rules(enable, preview=False):
    original = read(RULES)
    managed = read(MANAGED)
    if not enable:
        if not managed:
            return
        require(managed.startswith(b"<!-- Task Progress") and
                original.count(managed) == 1, "Enhanced block changed. Review AGENTS.md manually.")
        updated = original.replace(managed, b"", 1)
        if updated == read(BACKUP) + b"\n" and not read(BACKUP).endswith(b"\n"):
            updated = read(BACKUP)
        if managed.startswith(b"<!-- Task Progress new file") and not updated:
            RULES.unlink()
        else:
            atomic(RULES, updated)
        MANAGED.unlink()
        return
    sys.path.insert(0, str(ROOT))
    import rollout
    rules = rollout.DELEGATED.replace("~/.codex/task-progress/status.py",
                                      '"${CODEX_HOME:-$HOME/.codex}/task-progress/status.py"')
    marker = "new file" if (not RULES.exists() or
            managed.startswith(b"<!-- Task Progress new file")) else "enhanced"
    block = (f"<!-- Task Progress {marker} -->\n" + rules +
             "<!-- End Task Progress -->\n").encode()
    if managed:
        require(managed == block and original.count(block) == 1,
                "Edited Enhanced rules. Review and remove the old block first.")
        return
    require(b"<!-- Task Progress" not in original and
            b"$task-progress:progress" not in original and
            b"task-progress@task-progress-local" not in original,
            "Existing Task Progress instructions found. Keep Standard or review them manually.")
    if preview:
        print("Append to", RULES)
        print(block.decode())
        return
    if BACKUP.exists() and read(BACKUP) != original:
        require(not BACKUP.is_symlink(), "Review backup symlink.")
        with tempfile.NamedTemporaryFile(dir=DATA, prefix="AGENTS.previous.", delete=False) as old:
            old.write(read(BACKUP))
    atomic(BACKUP, original)
    separator = b"\n" if original and not original.endswith(b"\n") else b""
    require(read(RULES) == original, "AGENTS.md changed. Retry.")
    atomic(MANAGED, block)
    try:
        atomic(RULES, original + separator + block)
    except OSError:
        MANAGED.unlink(missing_ok=True)
        raise


def plugin(*args, capture=False):
    return subprocess.run(["codex", "plugin", *args], check=True, timeout=90,
                          stdout=subprocess.PIPE if capture else None, text=True).stdout


def marketplace():
    listing = json.loads(plugin("marketplace", "list", "--json", capture=True))
    for entry in listing["marketplaces"]:
        if entry["name"] == MARKET:
            require(entry.get("marketplaceSource", {}).get("sourceType") == "local",
                    "Manage the existing Git source with Codex directly.")
            return Path(entry["root"]).resolve()


def verify_market(path):
    manifest = json.loads((path / ".agents/plugins/marketplace.json").read_text())
    require(manifest["name"] == MARKET and
            [p["name"] for p in manifest["plugins"]] == ["task-progress"],
            "Expected a dedicated Task Progress marketplace.")


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["install", "update", "doctor", "uninstall"])
    group = p.add_mutually_exclusive_group()
    group.add_argument("--preview", action="store_true")
    group.add_argument("--enhanced", action="store_true")
    group.add_argument("--standard", action="store_true")
    p.add_argument("--purge", action="store_true")
    p.add_argument("--confirm-purge", action="store_true")
    args = p.parse_args()
    require(sys.version_info >= (3, 10), "Install Python 3.10 or later.")
    require(shutil.which("codex"), "Install the Codex CLI and add it to PATH.")
    require(not DATA.is_symlink(), "Refusing linked data directory.")
    for path in [RULES, HELPER, BACKUP, MANAGED]:
        require(not path.is_symlink(), f"Refusing symbolic link {path}")
    require(not (args.purge or args.confirm_purge) or
            (args.action == "uninstall" and args.purge and args.confirm_purge),
            "To delete all Task Progress history use uninstall --purge --confirm-purge.")
    require(args.action in ("install", "update") or not
            (args.preview or args.standard or args.enhanced), "Invalid mode option.")
    if args.preview or args.enhanced:
        edit_rules(True, preview=True)
        if args.preview:
            return
    os.environ["CODEX_HOME"] = str(HOME)
    os.environ.pop("CODEX_THREAD_ID", None)
    print("Codex home", HOME, flush=True)
    if args.action == "doctor":
        subprocess.run(["codex", "--version"], check=True, timeout=10)
        require(HELPER.is_file(), "Missing status.py. Run install.command.")
        require(HELPER.read_bytes() == (ROOT / "status.py").read_bytes(),
                "Status utility differs. Review before updating.")
        subprocess.run([sys.executable, "-I", "-B", str(ROOT / "probe.py"), "--background"],
                       check=True, timeout=90)
        return
    if args.action == "install":
        # Codex requires an explicitly configured home to exist before discovery.
        HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    old = marketplace()
    if old:
        verify_market(old)
    if args.action == "uninstall":
        require(old == ROOT, "Use uninstall.command from the registered installation.")
        edit_rules(False)
        plugin("remove", PLUGIN)
        plugin("marketplace", "remove", MARKET)
        if HELPER.exists() and read(HELPER) == read(ROOT / "status.py"):
            HELPER.unlink()
        if args.purge:
            for suffix in ("", "-wal", "-shm", "-journal"):
                (DATA / ("plans.sqlite" + suffix)).unlink(missing_ok=True)
            print("Task Progress history deleted.")
        else:
            print("History retained in", DATA)
        return
    verify_market(ROOT)
    require(old in (None, ROOT) or args.action == "update",
            "Another local installation exists. Run update.command from the new folder.")
    DATA.mkdir(parents=True, mode=0o700, exist_ok=True)
    helper = (ROOT / "status.py").read_bytes()
    if HELPER.exists() and read(HELPER) != helper:
        # A fast-forward updates the registered checkout in place, including status.py.
        previous = hashlib.sha256(read(HELPER)).hexdigest()
        known_031 = "ffdc92c4d30585594c18e5b77f243bb1c1a7d74f0bdb8d90b1d34c46be757092"
        require(old and (read(old / "status.py") == read(HELPER) or
                         (args.action == "update" and previous == known_031)),
                "Unrecognized status.py. Back it up and move it before retrying.")
    moving = old and old != ROOT
    if moving:
        plugin("marketplace", "remove", MARKET)
    try:
        plugin("marketplace", "add", str(ROOT))
        plugin("add", PLUGIN)
    except (subprocess.SubprocessError, KeyboardInterrupt):
        if moving:
            if marketplace() == ROOT:
                plugin("marketplace", "remove", MARKET)
            plugin("marketplace", "add", str(old))
            plugin("add", PLUGIN)
        raise
    atomic(HELPER, helper)
    if args.enhanced or args.standard:
        edit_rules(args.enhanced)
    print("Review Task Progress in Settings > Hooks. Open a fresh chat after approval.")
    subprocess.run([sys.executable, "-I", "-B", str(__file__), "doctor"], check=True)


if __name__ == "__main__":
    try:
        run()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(f"Task Progress setup failed. {exc}. See docs/installation.md.")
