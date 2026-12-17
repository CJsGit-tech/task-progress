# 0.3.0 Public Beta qualification

Run from an isolated checkout on macOS. Record the ZIP SHA-256, host versions, test IDs, sanitized results and cleanup. A skipped case is open. A model check needs a signed-in disposable profile and an explicitly reviewed hook. Never switch the user's active chat to check status. Keep public distribution disabled until independent approval.

## Required scenarios

| ID | Exercise and pass condition |
| --- | --- |
| AT-01 | Ask for a pickup repair without naming the plugin. Planning and plan creation precede project inspection. |
| AT-02 | Ask a one-sentence definition of E2E. No plan appears. |
| AT-03 | Refer to an older plan clearly, then ambiguously. Only the ambiguous request asks for clarification, with both plans intact. |
| AT-04 | Revise one step. Unaffected test histories match byte for byte. |
| AT-05 | Fail then skip a required check. Completion is refused. |
| AT-06 | Fix and rerun. Only current revision evidence passes. |
| AT-07 | Reopen a chat after two tasks. Both histories survive. |
| AT-08 | Update three chat sessions concurrently. No step or rerun crosses sessions. |
| AT-09 | Disconnect the service mid-task. Keep the checklist and failures in chat. |
| AT-10 | Restore service. Replay missing events once, preserve failures and rerun only safe unverified tests. |

## Distribution gates

| IDs | Cases in order |
| --- | --- |
| UT-01…03 | Match versions. Scan the source and package for secrets. Resolve linked files and anchors. |
| UT-04…05 | Passive reads leave storage unchanged. Unobserved visibility remains unknown. |
| E2E-01…04 | Install cleanly. Reinstall once. Explain missing prerequisites. Recover after interruption. |
| E2E-05…08 | Fresh Desktop activation. Five successive tasks in one tab. Three isolated chats. Respect a dismissed tab. |
| E2E-09…10 | Keep status checks in the background. Repeat 100 times without opening any tabs. |
| SEC-01…04 | No plugin telemetry. Reject invalid local requests. Upgrade a real 0.2.3 with history. Remove only owned settings. |
| PKG-01…04 | Exercise the extracted installer. Verify the file allowlist. Compare two builds. Check documentation, media and commands. |

## Reproduction

Use [development commands](docs/development.md). Supply TASK_PROGRESS_023 pointing to an extracted 0.2.3 source tree for the genuine upgrade test. Otherwise the version-only fixture tests the migration mechanism, not historical compatibility. The [security notes](SECURITY.md) describe the local trust boundary. Desktop observation and real model choices are separate from protocol and headless checks. No build or CI job authorizes publication.
