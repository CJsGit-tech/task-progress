# Development and release checks

[Installation](../README.md#installation) · [User guide](usage.md) · [Security](../SECURITY.md)

## Project layout

| Path | Responsibility |
| --- | --- |
| `.agents/plugins/marketplace.json` | Local Codex marketplace, with paths relative to the repository root |
| `plugins/task-progress/.codex-plugin/plugin.json` | Plugin metadata, skill, hook and MCP registration |
| `plugins/task-progress/hook.py` | Session-scoped context for main-thread requests |
| `plugins/task-progress/skills/progress/SKILL.md` | Agent behavior, tool arguments, follow-up and retry decisions |
| `plugins/task-progress/server.py` | MCP stdio transport and per-chat loopback views |
| `plugins/task-progress/engine.py` | SQLite transactions, plan revisions, history and evidence checks |
| `plugins/task-progress/native.py` and `panel.html` | Native bridge and shared checklist UI |

A Codex turn supplies the chat identity. The agent reads state and creates or revises a plan. SQLite serializes writes. A test result belongs to a run ID and a specific test revision. The panel polls for snapshots. A rerun request records identifiers only. Codex decides how to rerun the test when it next synchronizes. There is no background shell runner.

## Run the checks

Use Python 3.13, Node 24 with npm and installed Google Chrome. The lockfile pins the development CLI and Playwright. The test suite creates a temporary Codex home for its installation check. It needs no signed-in chat. Run from a source checkout.

```sh
npm ci
export PATH="$PWD/node_modules/.bin:$PATH"
python3 -B -m unittest -v
npm test
python3 -B release_check.py
(cd dist && shasum -a 256 -c task-progress-0.4.0.zip.sha256)
```

The browser regression launches headless Chrome, observes actual failing and passing unittest output, queues a rerun, stops the server and checks recovery. The native bridge test uses a simulated parent. The transport test checks two isolated chats and rejects an unknown key. The Desktop visibility check still requires a foreground window with the correct tab selected.

Use `python3 -B release_check.py --export /path/to/new/task-progress` to prepare an independent source tree without Git history. The path must not exist. For a real upgrade, set `TASK_PROGRESS_023` to a trusted local 0.2.3 source tree before running the suite.

The build packages an explicit allowlist of runtime files, documentation and the diagnostic probe. Extract the ZIP and enter the enclosed task-progress folder. Follow the local marketplace commands in the README. Keep the hidden .agents and .codex-plugin directories. Updating a ZIP installation requires replacing the extracted checkout at the same path and reinstalling the plugin. Use a full Git clone for development.

## Optional live smoke

Run `python3 -B live.py` only in a dedicated signed-in test environment with the current build installed. This consumes model usage and permits local progress-server form requests in two disposable threads. It creates a temporary Python project, checks a simple question, asks for a bug fix and verifies the tests. It removes only the temporary project and its own progress rows. A zero project document budget alone cannot prove that global instructions were absent. Inspect the test home first. Use `--normal` for the final smoke under normal settings.

## Release checklist

Run each case in local Codex on macOS using a test home without progress instructions. Record the build, rerun steps and sanitized evidence. Keep failed, blocked or skipped cases open. These live cases are separate from CI.

1. In a new chat, ask for the pickup repair without naming the plugin. Confirm the plan exists before project inspection.
2. Ask a one-sentence question in another chat. Confirm no plan is created.
3. Give a clear follow-up to an older plan, then an ambiguous one. Only the ambiguous request should require clarification.
4. Compare unaffected steps and their test histories before and after the update.
5. Fail a required test and then skip it. Check the step stays open.
6. Fix the behavior and rerun. Check named evidence for the current revision.
7. Start an independent task in the same chat and reopen the chat. Verify both histories.
8. Update two chats concurrently. Verify each sees only its own work.
9. Interrupt tracking during work and verify the chat retains the active checklist and failures.
10. Restore the service. Verify no duplicate events, no stale passes, and safe reruns only for missing evidence.

Also inspect the right-side view with an available pane and with an existing preview. Record whether automatic opening, manual browser access or chat fallback worked. Check cleanup separately.

The optional rollout helper is for maintainers who staged a temporary invocation line. It operates on an explicitly supplied file, checks reviewed artifact hashes and restores the line if the supplied final smoke fails. The installer imports its optional Enhanced rules. Normal installation needs no instruction edits.
