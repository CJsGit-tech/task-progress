import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import shutil
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent
PLUGIN = "task-progress@task-progress-local"


class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "custom home"
        self.home.mkdir()
        self.env = dict(os.environ, CODEX_HOME=str(self.home))
        self.data = self.home / "task-progress"
        self.rules = self.home / "AGENTS.md"
        self.rules.write_bytes(b"Unrelated user text")

    def command(self, *args, fail=False):
        result = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True,
                                timeout=120, text=True)
        self.assertEqual(result.returncode != 0, fail, result.stdout + result.stderr[-1500:])
        return result.stdout + result.stderr

    def script(self, name, *flags, fail=False):
        return self.command("/bin/sh", ROOT / "scripts" / (name + ".command"), *flags, fail=fail)

    def test_missing_cli_and_invalid_purge(self):
        self.script("uninstall", "--purge", fail=True)
        self.env["PATH"] = ""
        self.assertIn("Codex CLI", self.command(sys.executable, "-B",
                      ROOT / "scripts/manage.py", "install", fail=True))
        self.assertFalse(self.data.exists())

    def test_fresh_custom_home(self):
        home = self.root / "brand new home"
        self.env["CODEX_HOME"] = str(home)
        self.script("install", "--preview")
        self.assertFalse(home.exists())
        self.script("install")
        self.assertTrue((home / "task-progress/status.py").is_file())
        self.assertEqual(home.stat().st_mode & 0o077, 0)
        self.assertFalse((home / "AGENTS.md").exists())
        self.script("uninstall")

    def test_standard_enhanced_and_uninstall(self):
        self.assertIn("Task Progress enhanced", self.script("install", "--preview"))
        self.assertFalse(self.data.exists())
        self.script("install")
        self.assertEqual(self.rules.read_bytes(), b"Unrelated user text")
        self.assertEqual((self.data / "status.py").read_bytes(), (ROOT / "status.py").read_bytes())
        self.script("install", "--enhanced")
        self.assertEqual((self.data / "AGENTS.before-enhanced.md").read_bytes(),
                         b"Unrelated user text")
        self.assertEqual(self.rules.read_text().count("<!-- Task Progress enhanced"), 1)
        with self.rules.open("a") as out:
            out.write("Other change\n")
        self.script("uninstall")
        self.assertEqual(self.rules.read_text(), "Unrelated user text\nOther change\n")
        self.assertFalse((self.data / "status.py").exists())
        self.assertTrue((self.data / "plans.sqlite").exists())

    def test_retry_interrupted_install(self):
        shim = self.root / "codex"
        shim.write_text("#!/bin/sh\n"
                        'if [ "$1 $2" = "plugin add" ]; then exit 77; fi\n'
                        'exec "' + shutil.which("codex") + '" "$@"\n')
        shim.chmod(0o755)
        self.env["PATH"] = str(self.root) + os.pathsep + self.env["PATH"]
        self.script("install", fail=True)
        self.assertFalse((self.data / "status.py").exists())
        shim.unlink()
        self.rules.unlink()
        self.script("install", "--enhanced")
        self.assertTrue(self.rules.exists())
        self.script("uninstall")
        self.assertFalse(self.rules.exists())

    def test_upgrade_from_023(self):
        old = self.root / "old version"
        old.mkdir()
        if os.environ.get("TASK_PROGRESS_023"):
            shutil.copytree(os.environ["TASK_PROGRESS_023"], old, dirs_exist_ok=True)
        else:
            shutil.copytree(ROOT / "plugins", old / "plugins")
            shutil.copytree(ROOT / ".agents", old / ".agents")
            manifest = old / "plugins/task-progress/.codex-plugin/plugin.json"
            import json
            manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), version="0.2.3")))
        self.command("codex", "plugin", "marketplace", "add", str(old))
        self.command("codex", "plugin", "add", PLUGIN)
        self.data.mkdir(exist_ok=True)
        self.command(sys.executable, "-B", "-c", """
import sys,os,pathlib
sys.path.insert(0,sys.argv[1])
import engine
db=pathlib.Path(os.environ["CODEX_HOME"])/"task-progress/plans.sqlite"
engine.apply(db,"a","create",dict(id="p",title="Old",steps=[dict(id=i,title=i) for i in "abc"]))
engine.apply(db,"a","step",dict(plan="p",step="a",status="passed",evidence="proof"))
""", str(old / "plugins/task-progress"))
        def saved():
            db = sqlite3.connect(self.data / "plans.sqlite")
            try:
                return db.execute("SELECT body FROM progress WHERE chat='a'").fetchone()[0]
            finally:
                db.close()
        before = saved()
        self.assertIn("proof", before)
        self.script("install", fail=True)
        self.script("update")
        self.assertEqual(saved(), before)
        self.script("uninstall", "--purge", "--confirm-purge")
        self.assertFalse((self.data / "plans.sqlite").exists())
        self.assertEqual(self.rules.read_bytes(), b"Unrelated user text")

    def test_ck24_upgrade_backup_restore(self):
        """Simulate in-place updates. Optionally use the actual previous distribution."""
        from contextlib import closing
        import json
        src = self.root / "market"
        previous = os.environ.get("TASK_PROGRESS_031")
        if previous:
            shutil.copytree(previous, src)
        else:
            shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns(".git", "node_modules", "dist"))
            manifest = src / "plugins/task-progress/.codex-plugin/plugin.json"
            manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), version="0.3.1")))
        self.command("sh", src / "scripts/install.command")
        store = self.data / "plans.sqlite"
        self.command(sys.executable, "-B", "-c", """
import sys, pathlib
sys.path.insert(0,sys.argv[1])
import engine
db=pathlib.Path(sys.argv[2])
for chat in ('fixture1', 'fixture2'):
    check=dict(id='total',kind='unit',title='Total',expected='42',command='pytest')
    plan=dict(id='old',title='Orders',steps=[dict(id=i,title=i,tests=[check]) for i in 'abc'])
    engine.apply(db, chat, 'create', plan)
    engine.apply(db, chat, 'result', dict(plan='old',step='a',test='total',
        revision=1,run='first',status='passed',evidence='PASS total'))
""", str(src/"plugins/task-progress"), str(store))
        def rows(file):
            with closing(sqlite3.connect(file)) as db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
                return db.execute("SELECT * FROM progress ORDER BY chat,id").fetchall()
        backup = self.root / "backup.sqlite"
        before = rows(store)
        self.assertEqual(len(before), 2)
        with closing(sqlite3.connect(store)) as db, closing(sqlite3.connect(backup)) as copy:
            db.backup(copy)
        self.assertEqual(rows(backup), before)
        shutil.copytree(ROOT, src, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "node_modules", "dist"))
        helper = self.data / "status.py"
        old = helper.read_bytes()
        helper.write_text("# custom user helper")
        self.assertIn("Unrecognized status.py", self.command("sh", src/"scripts/update.command", fail=True))
        helper.write_bytes(old)
        self.command("sh", src/"scripts/update.command")
        self.assertEqual(helper.read_bytes(), (ROOT/"status.py").read_bytes())
        self.assertEqual(rows(store), before)
        self.assertEqual(self.rules.read_bytes(), b"Unrelated user text")
        root = self.home / "plugins/cache/task-progress-local/task-progress"
        self.assertEqual([f.name for f in root.iterdir() if f.is_dir()], ["0.4.0"])
        self.command("sh", src/"scripts/uninstall.command", "--purge", "--confirm-purge")
        self.assertFalse(store.exists())
        with closing(sqlite3.connect(backup)) as copy, closing(sqlite3.connect(store)) as db:
            copy.backup(db)
        self.assertEqual(rows(store), before)
