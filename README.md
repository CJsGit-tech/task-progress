![Task Progress for Codex on macOS](assets/hero.png)

# Task Progress

**0.3.0 Public Beta · macOS · MIT** · [繁體中文安裝教學](docs/installation.md#繁體中文快速安裝)

See what Codex is doing, which tests failed, and what still needs verification. Task Progress keeps a separate checklist for each task in a chat. A failed required check keeps its step open.

[Watch the 34-second demo](assets/demo/task-progress.webm) · [Usage](docs/usage.md) · [Troubleshooting](docs/troubleshooting.md) · [Privacy](PRIVACY.md)

## Screenshots

These captures show the running panel with a disposable restaurant pickup project. The test rejected an incorrect result. Expand the failed check to inspect its output, copy the command or queue a rerun after a fix.

| English · Light | 繁體中文 · 深色 |
| --- | --- |
| <img src="assets/screenshots/panel-light.png" width="350" alt="Failed pickup check with expected result, command, and evidence"> | <img src="assets/screenshots/panel-dark-zh.png" width="350" alt="繁中面板顯示未通過的取餐測試、執行指令與重跑按鈕"> |

## Installation

You need macOS, Git, Python 3.10 or later, and a signed-in Codex installation with CLI plugin support. No npm or separate service is needed for normal use.

1. Clone into a folder you intend to keep. Codex uses this folder as the local marketplace.

```sh
git clone https://github.com/CJsGit-tech/task-progress.git
cd task-progress
```

2. Review [the installer](scripts/manage.py), [the hook](plugins/task-progress/hook.py), and [MCP configuration](plugins/task-progress/.mcp.json). Then run the installer in Terminal.

```sh
sh scripts/install.command
```

3. The installer runs a connection check. Look for four tools and a successful progress response. An untrusted hook means automatic activation is pending. In Codex **Settings → Hooks**, review Task Progress → UserPromptSubmit. Approve only if you trust the command to run outside the sandbox. Open a fresh local chat.

Prefer a download? Use **Code → Download ZIP**, extract it to a permanent folder and follow steps 2–3. See [manual installation, updates and removal](docs/installation.md). Standard installation leaves AGENTS.md unchanged. Enhanced mode is optional.

## First task

In a disposable project with tests, try this prompt.

> Use Task Progress to reproduce a failing test, fix the bug, then rerun the affected tests. Keep unrelated changes intact.

Look for a planning notice, the step checklist, then named test output. Try “Also check the empty input case” to update the same plan. If the panel is queued, return to that chat and ask “Open this chat’s Task Progress panel.” To check the installation again without opening a panel, run `sh scripts/doctor.command` from the checkout.

## Beta status

The real panel has been tested in headless Chrome. End-to-end verification of automatic activation, chat restoration and outage recovery in a signed-in Codex Desktop environment is pending. Use an explicit Task Progress request for predictable activation. See [acceptance criteria](ACCEPTANCE.md). This repository distributes source code only. There is no official directory listing.

## What stays on your Mac

Each chat has its own plans. The plugin stores steps and evidence in SQLite. Completed plans expire after 14 days on the next retention sweep. Open plans persist. Background checks do not change your active chat. Codex can still receive task text and test output. See [Security](SECURITY.md).

## Update or uninstall

From the same checkout, back up the local database, close active plugin sessions and run:

```sh
git pull --ff-only
sh scripts/update.command
```

To uninstall, run `sh scripts/uninstall.command`. By default your plans remain on disk. For manual installs and optional data removal, see [removal](docs/installation.md#removal).

[Development](docs/development.md) · [Release notes](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
