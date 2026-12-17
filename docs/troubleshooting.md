# Troubleshooting Task Progress

[Installation](../README.md#installation) · [Usage](usage.md)

## Check the connection

Run the probe from the repository root in the same Codex environment as the plugin.

```sh
python3 -B probe.py --background
```

The probe starts a temporary local Codex thread, checks discovery and requests its progress. It creates no plan. Read each result separately.

| Output | Meaning |
| --- | --- |
| `Activation hook untrusted` | Codex has discovered the hook and is waiting for your review. Explicit requests can still work. |
| A tool list containing `progress`, `show_progress`, `panel_state` and `panel_rerun` | The MCP server advertised its tools. Order may vary. |
| A successful `progress` response with empty `plans` and `requests` | The server answered. The probe’s fresh chat has no history. |
| `show_progress` reports “Progress unavailable” after a successful state read | Request a fresh panel in the original chat. Pass its showProgress object to show_progress. Old view keys expire when the server restarts. |

A successful probe checks connectivity. To test automatic activation, open a fresh chat and give Codex a [multi-step task](usage.md#try-a-real-task) without mentioning the plugin.

## No checklist appears

1. Confirm the request needs multiple steps. Simple questions intentionally skip tracking.
2. Open **Settings → Hooks** in Codex and review the Task Progress `UserPromptSubmit` hook. Trust it only after reviewing the [hook script](../plugins/task-progress/hook.py). Check again after an update.
3. If the plugin was installed while the chat was open, try a new local chat. Ask “Use Task Progress to track this task.” A new chat has its own plan history.
4. If tools are missing, verify `codex --version` and `python3 --version` work, check the [installation steps](../README.md#installation), then restart Codex and rerun the probe.

If you see **interactive approval is unavailable in exec mode**, use an interactive Codex chat that can show the tool request. Review the requested action there.

## The panel is empty, offline or showing an old plan

Return to the chat where the work began and ask Codex to restore the view.

> Reconnect Task Progress for this chat. Check the saved results against work done while offline, then give me a fresh local panel link.

A browser link expires when its local server stops. **Offline** means the last visible snapshot may be stale. The panel retries the connection, and Codex can continue tracking in chat. During recovery, preserve existing failures and rerun only safe, repeatable checks whose results are missing. If Codex cannot establish the chat identity, keep the checklist in chat. Never supply another conversation’s ID.

## The panel was queued but never appeared

A working local URL means that the server started. Desktop can still queue the tab if the chat is in the background. Return to the original chat and ask “Open this chat’s Task Progress panel on the right now.” Codex should reuse the chat’s tracker. A queued request can take time. If the old tab shows a browser error that prevents navigation, close that expired tab and request the tracker again. A recent browser render can come from a hidden tab. Use **Open progress** if the checklist stays hidden.

**Live** indicates connectivity. **Planning** appears only after the agent sends a planning event, and expires after three minutes if work stops. **Plan updated** reflects a saved revision. A status question or a simple reply should not start a new plan. If the indicator does not change after an upgrade, request a fresh panel in a new local session and check hook trust. An old server process can keep serving its previous UI.

## A test stays open

- **Queued for the next Codex sync** means the request is waiting. Ask Codex in the same chat to process pending reruns.
- **Provide matching named test output** means the evidence did not establish a pass. Ask for a focused verbose rerun and the exact test name. A skipped test cannot clear a failure.
- If every check looks green, ask Codex to verify the step’s outcome and check for outstanding rerun requests.

## Storage or permission error

A read-only database error can occur even during an MCP state read because the store also cleans up expired records. Use your normal local Codex account and verify that its Codex home and `task-progress` directory are writable. Avoid deleting the database or disabling sandbox protections to diagnose this.

If the issue persists, provide the Codex and Python versions, the action that failed and a redacted probe excerpt. Remove local panel URLs, session IDs, personal paths and credentials before sharing diagnostics.

### Desktop tasks assigned from another chat

In Desktop 0.178.0-alpha.5, an observed `create_thread` assignment arrived as
a `function_call_output` containing `codex_delegation`. No prompt hook reminder
was observed even though `hooks/list` showed the plugin enabled and trusted.
Test typed prompts and delegated tasks separately. A plan in SQLite alone
does not prove that the panel appeared.

Use the optional Enhanced installer mode for delegated requests. For background checks, read the assigned chat IDs with the status utility. Do not switch chats or send messages to check status. Test visibility separately in a dedicated Desktop environment with explicit permission.
