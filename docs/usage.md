# Using Task Progress

[Installation](../README.md#installation) · [Troubleshooting](troubleshooting.md)

## Try a real task

After installation, open a fresh local Codex chat in a project you can edit. Here’s a sample request for an order-processing project.

> Fix pickup so it rejects the wrong meal. Reproduce the bug, make the smallest change, and run the tests for both matching and mismatched orders.

Codex should create a plan before inspecting the project. Look for 3–7 steps with focused unit or end-to-end (E2E) checks under the steps that need them. A quick question like “What does E2E mean?” should leave the checklist alone.

If tracking doesn't start, name the plugin in your request.

> Use Task Progress for this task. Show me this chat’s progress panel.

The panel can appear beside the chat or in Codex’s built-in browser. Codex reuses one tracker per chat, including after a server restart. Other previews stay open. If it cannot confirm visibility, look for a compact checklist and a local link in chat. Keep the link private. Anyone who can open it on this Mac can see that chat’s plans and request reruns.

Before each ordinary task or substantial follow-up, Codex checks this chat’s sidebar. It reuses the tracker or requests one if missing. Closing it during a task keeps it closed for that task. A queued open is never retried. To skip the sidebar, ask “Run this task in the background.” That choice applies only to the requested work. Passive status checks never switch chats.

## Watch the next plan start

On a multi-step request, look for **Planning** with the new task title before the checklist changes. The previous plan stays visible until Codex saves the new one. The notice expires after three minutes if work is interrupted. This reflects a planning event from the skill, not private model reasoning. When the host supports it, Codex can open the browser on the right using the returned target. If the tracker stays hidden, use **Open progress** in the chat. You can also ask “Open this chat’s Task Progress panel on the right now.”

The panel follows the system color scheme. Select **繁中** or **EN** to change interface language. Task text and evidence stay in their original language.

## Read the checklist

The header tracks **steps complete** and **tests passed** separately. Even if both pickup tests pass, the step remains open until Codex verifies the outcome and records it.

| Panel item | What to look for |
| --- | --- |
| **Live** | The panel has received the latest available snapshot. Codex may be idle. |
| **Pending** | Expand a step with tests to preview the planned checks. |
| **Running** | Active steps expand so you can follow individual checks. |
| **Failed**, **blocked** or **skipped** | The step stays open. **尚未驗收** means the outcome still needs verification. |
| **Passed** | Expand a completed step to inspect its results. |
| **Previous plans** | Expand an older task from this conversation without changing its status. |

Select a test to compare **Expected** with **Result** and **Evidence**. **Run history** shows prior attempts, including a failure that was later fixed. A passing result needs output identifying the current check, such as a verbose test runner line ending in `ok`. Exit code zero alone is insufficient. The plugin checks the text Codex supplies. Keep the original CI report for independent review.

## Request a rerun

- **Rerun** queues the selected test for Codex. If Codex has finished its turn, send “Process the queued rerun and show the result.” Normal project permissions apply.
- **Copy command** puts the command on your clipboard. Review the command and working directory before running it. For a manual run, ask Codex to check the resulting report and update the plan.

After a fix, Codex should rerun affected checks. If a test touches a real account or external service, review the proposed action before approving it.

## Continue or change direction

Stay in the same chat to reuse a plan. Codex uses the request and conversation to decide which work to reopen.

| Intent | Example request |
| --- | --- |
| Review progress | “Which pickup checks are still blocked?” |
| Modify one feature | “Also reject expired pickup codes. Keep unrelated results.” |
| Start separate work | “Start a new task to add CSV export and test the downloaded file.” |
| Return to earlier work | “Go back to the pickup plan and test a missing order ID.” |

When a check changes, its previous run stays in history and the new revision needs fresh evidence. If two plans could match, identify the feature you mean.

## Local history

Plans are grouped by chat in `task-progress/plans.sqlite` under the Codex home directory. Completed plans and their embedded evidence expire 14 days after completion, with cleanup on the next access. Reopened work gets a new retention window when it completes again. Project tests and CI artifacts stay in your project. Keep secrets and customer data out of test output and stored commands.

### Background checks

Use `read_thread` (metadata only) or `wait_threads` for execution status.
For a read-only snapshot of saved progress run `python3 -I -B status.py`
from the checkout. It defaults to CODEX_THREAD_ID. Pass known assigned
chat IDs as separate arguments to compare them in one read transaction.
The installed local copy is `~/.codex/task-progress/status.py`.
It omits test evidence, commands, panel URLs and unrelated chat history.
A saved running step may be stale. Connection and visibility are unknown.
Do not navigate to a chat, send it a message, or open a panel for a check.
