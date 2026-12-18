"""Verify the local candidate and export reviewed source without private Git history."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import build
import test_installer

SOURCE = build.FILES + [Path(x) for x in (
    ".editorconfig", ".gitignore", ".github/workflows/checks.yml",
    ".github/ISSUE_TEMPLATE/bug_report.md", ".github/ISSUE_TEMPLATE/feature_request.md",
    ".github/pull_request_template.md", "assets/mark.svg",
    "package.json", "package-lock.json", "panel-test.cjs", "live.py", "build.py",
    "release_check.py", "test_beta.py", "test_build.py", "test_engine.py", "test_hook.py",
    "test_host.py", "test_installer.py", "test_native.py", "test_protocol.py",
    "test_rollout.py", "test_security.py", "test_status.py", "test_checks.py", "test_selection.py", "test_confirm.py",
)]
PRIVATE = re.compile(rb"/[U]sers/[^/\s]+/|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
                     rb"(?:sk-|ghp_|github_pat_)[a-zA-Z0-9_-]{24,}|"
                     rb"127[.]0[.]0[.]1:[0-9]{4,}/[a-zA-Z0-9_/-]{32,}")


def verify_sources():
    for rel in SOURCE:
        file = build.ROOT / rel
        if file.resolve() != file or not file.is_file():
            raise ValueError(f"Missing or unsafe file {rel}")
        if PRIVATE.search(file.read_bytes()):
            raise ValueError(f"Review private data in {rel}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, help="New, empty destination for clean source")
    args = parser.parse_args()
    verify_sources()
    archive = build.build()
    digest = sha256(archive.read_bytes()).hexdigest()
    if sha256(build.build().read_bytes()).hexdigest() != digest:
        raise RuntimeError("Build differs on repeat")
    with TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        with ZipFile(archive) as z:
            names = ["task-progress/" + f.as_posix() for f in sorted(build.FILES)]
            if z.namelist() != names or z.testzip():
                raise RuntimeError("Archive inventory or checksum mismatch")
            z.extractall(base)
            repo = base / "task-progress"
            for f in build.FILES:
                if (repo / f).read_bytes() != (build.ROOT / f).read_bytes():
                    raise RuntimeError(f"Unexpected payload {f}")
                if f.suffix == ".command":
                    mode = z.getinfo("task-progress/" + f.as_posix()).external_attr >> 16
                    if mode != 0o100755:
                        raise RuntimeError(f"Expected executable {f}")
                    (repo / f).chmod(0o755)
        with patch.object(test_installer, "ROOT", repo):
            suite = unittest.defaultTestLoader.loadTestsFromModule(test_installer)
            if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
                raise SystemExit(1)
    if base.exists():
        raise RuntimeError("Temporary workspace not removed")
    if args.export:
        dest = args.export.resolve()
        dest.mkdir(parents=True, exist_ok=False)
        for rel in SOURCE:
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(build.ROOT / rel, dest / rel)
            (dest / rel).chmod(0o755 if rel.suffix == ".command" else 0o644)
    print("PASS", len(SOURCE), "source files,", len(build.FILES), "archive files, cleanup verified")


if __name__ == "__main__":
    main()
