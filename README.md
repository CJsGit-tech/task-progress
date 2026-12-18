![Task Progress for Codex on macOS](assets/hero.png)

# Task Progress

**0.4.0 Public Beta · macOS · MIT** · [繁體中文安裝教學](docs/installation.md#繁體中文快速安裝)

See what Codex is doing, which checks failed, and what still needs verification. Task Progress keeps a separate checklist for each task in a chat. A failed required check keeps its step open.

[Watch the 35-second demo](assets/demo/task-progress.webm) · [Usage](docs/usage.md) · [Troubleshooting](docs/troubleshooting.md) · [Privacy](PRIVACY.md)

[0.4.0 verification results](ACCEPTANCE.md#checks-verification-results) · [Upgrade from 0.3.x](docs/installation.md#upgrades-and-troubleshooting) · [Latest CI runs](https://github.com/CJsGit-tech/task-progress/actions/workflows/checks.yml)

## Checks in 0.4.0

Codex chooses checks for each step. A setup step can have none. A checkout change might need a unit test for a calculation, a visual check for a clipped button and an E2E test for the purchase. A research task can cite the original report and independently recalculate a number.

- **Automated** checks use named test output. Unit, integration, E2E and regression checks require it.
- **Evidence-based** checks pair an observation with a reference. Visual, performance, security, review, validation and research can also use automated checks.
- **Manual** checks require [your confirmation](docs/usage.md#verify-and-repeat-a-check) from a separate terminal. Codex cannot approve them through MCP.

Old test histories remain readable. [See all 11 kinds](docs/usage.md#how-codex-chooses-checks).

## Sidebar behavior

Before an ordinary multi-step task or a follow-up, Codex checks the current chat’s sidebar. It reuses the existing tracker or requests one on the right if none is open or queued. Other previews stay open. Closing the tracker keeps it closed for the rest of that task.

To skip the sidebar for one task, say **“Run this task in the background.”** The next ordinary task checks again. Passive status checks never switch chats.

If you see **queued**, wait for the tracker to appear before requesting it again. [Verify the sidebar](docs/installation.md#verify-the-sidebar) with two requests in the same chat.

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

In a new local chat, try this in a disposable Python project without mentioning the plugin.

> Write a subtotal function for price and quantity. Reject negative inputs. Add unit tests for normal, zero and negative values, then run them.

Look for **Planning** before Codex inspects the project, followed by a checklist and test results. Then ask **“Add a total for multiple items and test an empty list.”** The same tracker tab should update.

If the open request is queued, return to that chat and let it finish. If the panel stays hidden, ask “Open this chat’s Task Progress panel.” See [installation checks](docs/installation.md#verify-the-sidebar) for diagnostics.

## Beta status

In one fresh Codex Desktop chat, the initial task requested one tracker and two follow-ups used the same tab ID. The chat stayed in the background, so we could verify tab creation and reuse but could not confirm foreground visibility. Chat restoration and outage recovery still need full Desktop verification. See [acceptance criteria](ACCEPTANCE.md). This repository distributes source code only. There is no official directory listing.

## What stays on your Mac

Each chat has its own plans. The plugin stores steps and evidence in SQLite. Completed plans expire after 14 days on the next retention sweep. Open plans persist. Background checks do not change your active chat. Codex can still receive task text and test output. See [Security](SECURITY.md).

## Update or uninstall

For a Git checkout, close active plugin sessions, [back up your plans](docs/installation.md#upgrades-and-troubleshooting) and run these commands in the registered folder.

```sh
git pull --ff-only
sh scripts/update.command
```

Review the updated **UserPromptSubmit** hook in Codex, then start a fresh local chat. ZIP users should follow the [ZIP upgrade instructions](docs/installation.md#upgrades-and-troubleshooting).

To uninstall, run `sh scripts/uninstall.command`. By default your plans remain on disk. For manual installs and optional data removal, see [removal](docs/installation.md#removal).

[Development](docs/development.md) · [Release notes](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
