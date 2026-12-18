"""Create a reproducible local marketplace archive from reviewed files only."""

from hashlib import sha256
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
PLUGIN = Path("plugins/task-progress")
FILES = [
    Path(name)
    for name in (
        ".agents/plugins/marketplace.json",
        "README.md",
        "SECURITY.md",
        "docs/usage.md",
        "docs/troubleshooting.md",
        "docs/installation.md",
        "PRIVACY.md", "CHANGELOG.md", "CONTRIBUTING.md", "ACCEPTANCE.md", "LICENSE",
        "assets/hero.png", "assets/screenshots/panel-light.png",
        "assets/screenshots/panel-dark-zh.png", "assets/demo/task-progress.webm",
        "scripts/confirm.py", "scripts/manage.py", "scripts/install.command", "scripts/update.command",
        "scripts/doctor.command", "scripts/uninstall.command",
        "status.py", "rollout.py",
        "docs/development.md",
        "probe.py",
    )
] + [
    PLUGIN / name
    for name in (
        ".codex-plugin/plugin.json",
        ".mcp.json",
        "hooks/hooks.json",
        "hook.py",
        "skills/progress/SKILL.md",
        "server.py",
        "native.py",
        "engine.py",
        "panel.html",
        "assets/icon.png",
    )
]


def build():
    version = json.loads((ROOT / PLUGIN / ".codex-plugin/plugin.json").read_text())[
        "version"
    ]
    if version != json.loads((ROOT / "package.json").read_text())["version"]:
        raise ValueError("Version mismatch")
    target = ROOT / "dist" / f"task-progress-{version}.zip"
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w") as out:
        for file in sorted(FILES):
            path = ROOT / file
            if path.resolve() != path or not path.is_file():
                raise ValueError(f"Missing or linked file: {file}")
            data = path.read_bytes()
            if file.suffix == ".json":
                json.loads(data)
            item = zipfile.ZipInfo("task-progress/" + file.as_posix())
            item.create_system = 3
            item.external_attr = (0o100755 if file.suffix == ".command" else 0o100644) << 16
            out.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED)
    digest = sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(f"{digest}  {target.name}\n")
    (target.parent / "SHA256SUMS").write_text(f"{digest}  {target.name}\n")
    print(target.name, digest)
    return target


if __name__ == "__main__":
    build()
