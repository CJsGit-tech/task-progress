# 0.4.0 Public Beta qualification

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

## Checks verification results

All 24 CK scenarios passed for [0.4.0 at 74e3f87](https://github.com/CJsGit-tech/task-progress/commit/74e3f8771f04d8762e2909a76d2e8da37027963e). [CI on macOS and Ubuntu](https://github.com/CJsGit-tech/task-progress/actions/runs/50227198989) ran the automated suite. Desktop and model observations were collected separately. These results cover the CK scenarios only.

| Scenarios | Observed results |
| --- | --- |
| CK-01–10 | The engine accepted all 11 kinds and legacy data. Two rounds of six model prompts produced checks appropriate to each task, including setup without checks. |
| CK-11–15 | Missing evidence, failures, skipped checks and stale results blocked completion. Manual confirmation used a test double and a temporary database. |
| CK-16–22 | Browser tests covered both languages and themes. Recovery, selective invalidation and isolation across three chats passed. |
| CK-23 | The first background attempt was inconclusive. In the active Desktop chat with an isolated plugin instance, the visible tracker count went from zero to one and stayed at one. The second plan appeared under the same tab ID. |
| CK-24 | An isolated upgrade from the 0.3.1 ZIP verified backup, a single installed version, removal and restore. |

## 0.4.0 Checks qualification

Record actual observations separately from the criteria below. Run the offline suite with
`python3 -B -m unittest -v`, `npm test` and `python3 -B release_check.py`.

| Cases | Required evidence |
| --- | --- |
| CK-01–04 | All 11 kinds, invalid definitions, empty steps and old histories in test_checks.py |
| CK-05–10 | Run `python3 -B test_selection.py --prompts`. In an ephemeral model session provide the skill and these six independent tasks without the scoring rubric. Ask for create payloads keyed by ID. Pipe only the JSON into `python3 -B test_selection.py --score`. Require unit, visual plus E2E, research plus validation, review, empty setup and mixed step-specific choices respectively. Never run generated commands. |
| CK-11–15 | Missing evidence, failed runs, manual approval boundary, stale revisions and skipped checks in test_checks.py and test_confirm.py |
| CK-16–19 | Browser checks for kinds and proof, smart expansion, mode-specific controls, English and Traditional Chinese with both themes. Verify the native bridge separately. |
| CK-20–22 | Change one definition, replay after disconnection and run isolated concurrent chats. Check preserved history and rerun isolation. |
| CK-23 | Check automatic right-side opening and same-tab follow-ups in a disposable Desktop chat. A queued request alone does not prove tab creation. Record tab identity separately from foreground visibility. Run the headless Chrome restart and repeat tests too. |
| CK-24 | Set TASK_PROGRESS_031 to an extracted 0.3.1 distribution for the real in-place upgrade rehearsal. Verify backup, restore, configuration, single installation and cleanup. |

Clean up disposable chats and stores. Keep records free of private links, chat IDs and credentials.
