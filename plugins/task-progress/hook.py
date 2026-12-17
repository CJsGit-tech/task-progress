"""Supply only session identity and instructions. Never persist prompt text."""

import json, sys, re

event = json.load(sys.stdin)
chat = event.get("session_id", "")
if re.fullmatch("[a-zA-Z0-9_-]{1,128}", chat) and not event.get("agent_id"):
    context = (
        f'Task Progress session {chat}. For multi-step work or related follow-ups, use the progress skill and call progress action planning with a short title and chat="{chat}" before drafting steps. For background work do not open or focus any tabs. Never switch chats to check status. Otherwise inspect current chat tabs first. Reuse this chat’s Task Progress tab across tasks and reconnects. Open only once if missing. Never retry a queued open. Announce step changes in chat. '
        "Skip trivial requests. If tracking is unavailable, maintain the same checklist and test evidence in chat."
    )
    print(
        json.dumps(
            {
                "hookSpecificOutput": dict(
                    hookEventName="UserPromptSubmit", additionalContext=context
                )
            }
        )
    )
