# Using Task Progress

[Installation](../README.md#installation) · [Troubleshooting](troubleshooting.md)

## Try a real task

After installation, open a fresh local Codex chat in a project you can edit. Here’s a sample request for an order-processing project.

> Fix pickup so it rejects the wrong meal. Reproduce the bug, make the smallest change, and run the tests for both matching and mismatched orders.

Codex should create a plan before inspecting the project. Look for 3–7 steps with focused checks under the steps that need them. A quick question like “What does E2E mean?” should leave the checklist alone.

If tracking doesn't start, name the plugin in your request.

> Use Task Progress for this task. Show me this chat’s progress panel.

The panel can appear beside the chat or in Codex’s built-in browser. Codex reuses one tracker per chat, including after a server restart. Other previews stay open. If it cannot confirm visibility, look for a compact checklist and a local link in chat. Keep the link private. Anyone who can open it on this Mac can see that chat’s plans and request reruns.

Before each ordinary task or substantial follow-up, Codex checks this chat’s sidebar. It reuses the tracker or requests one if missing. Closing it during a task keeps it closed for that task. A queued open is never retried. To skip the sidebar, ask “Run this task in the background.” That choice applies only to the requested work. Passive status checks never switch chats.

## Watch the next plan start

On a multi-step request, look for **Planning** with the new task title before the checklist changes. The previous plan stays visible until Codex saves the new one. The notice expires after three minutes if work is interrupted. This reflects a planning event from the skill, not private model reasoning. When the host supports it, Codex can open the browser on the right using the returned target. If the tracker stays hidden, use **Open progress** in the chat. You can also ask “Open this chat’s Task Progress panel on the right now.”

The panel follows the system color scheme. Select **繁中** or **EN** to change interface language. Task text and evidence stay in their original language.

## Read the checklist

The header tracks **steps complete** and **checks passed** separately. Even if both pickup tests pass, the step remains open until Codex verifies the outcome and records it.

| Panel item | What to look for |
| --- | --- |
| **Live** | The panel has received the latest available snapshot. Codex may be idle. |
| **Pending** | Expand a step with checks to preview the planned checks. |
| **Running** | Active steps expand so you can follow individual checks. |
| **Failed**, **blocked** or **skipped** | The step stays open. **尚未驗收** means the outcome still needs verification. |
| **Passed** | Expand a completed step to inspect its results. |
| **Previous plans** | Expand an older task from this conversation without changing its status. |

Select a check to compare **Expected** with **Result** and **Evidence**. **Check history** shows prior attempts, including failures that were later fixed. All checks must pass before the step can pass. Steps with no checks still need an observed outcome.

## How Codex chooses checks

Each step can have different checks. For a checkout fix, Codex might cover a discount calculation with a unit test, inspect the layout on a phone and exercise a complete purchase. A report about pricing might need a source citation and an independent recalculation. A setup step can stay empty. You can request a specific check or ask Codex why it chose one.

| Kind | What it covers |
| --- | --- |
| Unit | One function or boundary condition |
| Integration | Interactions between components or services |
| E2E | A complete user journey |
| Regression | A previously fixed issue or behavior that should stay intact |
| Visual | The rendered screen at relevant sizes or themes |
| Performance | A measurement against a threshold |
| Security | Authorized checks of access controls or sensitive data handling |
| Review | A document, design or code change against stated criteria |
| Validation | A calculation, record or requirement checked for correctness |
| Research | Whether sources support a claim |
| Manual | A decision or observation reserved for a person |

## Verify and repeat a check

- **Automated** checks need output naming the check, such as a verbose test runner line ending in `ok`. Exit code zero alone is insufficient. **Rerun** queues work for Codex. Review the working directory and command before using **Copy command**. Only safe, repeatable, isolated checks should run again automatically.
- **Evidence** checks include the observed outcome and a **Reference**, such as a screenshot path or a report URL and section. **Recheck** requests a fresh observation. The plugin checks the supplied fields but cannot authenticate the source or independently judge the observation. Keep original reports and avoid private URLs or tokens.
- **Manual** checks wait for your confirmation. Review the current revision and the expected result. From a trusted copy of the repository, run `python3 -I -B scripts/confirm.py --help` in your own Terminal. Supply the matching chat, plan, step, check and revision as instructed. Confirm only after verifying the outcome yourself. Never ask Codex to approve on your behalf.

For a Manual check, use the IDs shown in its details. Replace each placeholder with the actual value. The first command lists matching chats without changing data. Choose the correct chat, verify the displayed expectation and enter your observation before typing `CONFIRM`. Run these commands yourself in Terminal. Piped input and Codex sessions are rejected. This is a local interaction safeguard, not authentication against a process with full access to your files.

```sh
python3 -I -B scripts/confirm.py --find PLAN STEP CHECK REVISION
python3 -I -B scripts/confirm.py CHAT PLAN STEP CHECK REVISION
```

Unit, integration, E2E and regression checks use automated mode. Manual checks use human confirmation. Other kinds can use evidence or an automated test. If Codex has finished its turn, send “Process the queued checks and show the results.” A queue entry never grants extra permissions. Old plans still show earlier unit and E2E results.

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
It omits check evidence, commands, panel URLs and unrelated chat history.
A saved running step may be stale. Connection and visibility are unknown.
Do not navigate to a chat, send it a message, or open a panel for a check.
