import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch

import build


class Package(unittest.TestCase):
    def test_install_update_probe_and_remove(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder).resolve()
            home = base / "codex"
            home.mkdir()
            env = dict(os.environ, CODEX_HOME=str(home))
            env.pop("CODEX_THREAD_ID", None)
            src = base / "source"
            for item in build.FILES:
                (src / item).parent.mkdir(exist_ok=True, parents=True)
                (src / item).write_bytes((build.ROOT / item).read_bytes())
            (src / "package.json").write_bytes(
                (build.ROOT / "package.json").read_bytes()
            )
            (src / ".env").write_text("fixture")
            with patch.object(build, "ROOT", src):
                archive = build.build()
                first = archive.read_bytes()
                self.assertEqual(first, build.build().read_bytes())
            with ZipFile(archive) as package:
                self.assertNotIn("task-progress/.env", package.namelist())
                self.assertIn("task-progress/status.py", package.namelist())
                self.assertTrue(package.getinfo("task-progress/scripts/install.command").external_attr >> 16 & 0o111)
                self.assertEqual(set(package.namelist()), {"task-progress/" + p.as_posix() for p in build.FILES})
                package.extractall(base)
            repo = base / "task-progress"

            def run(*command):
                result = subprocess.run(
                    command,
                    cwd=repo,
                    env=env,
                    text=True,
                    capture_output=True,
                    timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stderr[-1600:])
                return result.stdout

            run("codex", "plugin", "marketplace", "add", str(repo))
            for _ in range(2):
                run("codex", "plugin", "add", "task-progress@task-progress-local")
                result = run(sys.executable, "-B", "probe.py")
                self.assertIn("Activation hook", result)
                self.assertIn("'plans': []", result)
            run("codex", "plugin", "remove", "task-progress@task-progress-local")
            run("codex", "plugin", "marketplace", "remove", "task-progress-local")
            self.assertNotIn(
                "[marketplaces.task-progress-local]", (home / "config.toml").read_text()
            )

    def test_guide_links(self):
        for guide in [
            build.ROOT / "README.md",
            build.ROOT / "SECURITY.md",
            *(build.ROOT / "docs").glob("*.md"),
        ]:
            for target in re.findall(r'\]\(([^)]+)\)|src="([^"]+)"', guide.read_text()):
                link = "".join(target)
                if "://" in link:
                    continue
                path, _, anchor = link.partition("#")
                dest = (guide.parent / path).resolve() if path else guide
                self.assertTrue(dest.is_file(), link)
                if anchor:
                    headings = re.findall(r"^#+ (.+)$", dest.read_text(), re.M)
                    self.assertIn(
                        anchor, [h.lower().replace(" ", "-") for h in headings]
                    )
