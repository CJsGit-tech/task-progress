# Security and privacy

Task Progress is a single-user local tool. Install only a checkout you trust. Review changes before updating, especially the hook, server command and skill.

- The hook reads the session ID and supplies context to Codex. It does not retain prompt text. The agent can still send plan content and evidence through your usual Codex environment.
- Plan data, test commands and supplied evidence live in `$CODEX_HOME/task-progress/plans.sqlite`. The default home is `~/.codex`. The plugin has no cloud synchronization service. Treat the database as private, unencrypted user data.
- Completed records are pruned on access after 14 days. Open plans persist. To retire all local history, close the plugin’s sessions, back up any needed data, then remove only the Task Progress database and matching SQLite sidecars. Preserve unrelated files and backups.
- The browser view listens on loopback with a random URL for each chat. Keep that link private. Anyone with local access to it can read results and queue a rerun. The server does not execute test commands. Review commands and normal Codex permission requests, especially tests that touch external systems.
- The native view accepts a host-bound session or a random, per-chat view key valid only in the issuing server process. Keep the key private. A missing binding and missing or invalid key fail closed. When the host supplies no binding, the progress tool uses a chat ID provided by the local agent. This is logical separation within one trusted user account. Do not share the service across users.
- The evidence validator checks reported text and revision. Preserve authoritative CI reports. Redact personal data, paths, tokens and credentials before submission.

Report issues privately to the repository owner. Include reproduction steps, versions and sanitized errors. Omit live URLs, raw database files, tokens and private project data.

## Public Beta safeguards

- Do not run commands copied from an untrusted plan. A masked command containing `[REDACTED]` is incomplete and marked unsafe for automatic execution. Get a clean command from the project and revise the test first.
- The local filter recognizes common token assignments, password flags, bearer tokens and embedded URL credentials. It can miss unfamiliar formats or mask ordinary text. Keep credentials out of identifiers and test logs. If a credential leaks, revoke or rotate it and review local history, transcripts and backups.
- The status helper accepts explicitly identified chats in the current local account. Its results can include sensitive task titles. It is not a multi-user authorization mechanism.
- Use only the intended Codex home. Keep installer sources and the Task Progress directory private to your account. Never grant hook trust automatically. Review the optional Enhanced changes and protect any generated instruction backups.

See the [privacy notice](PRIVACY.md) for storage and deletion controls.
