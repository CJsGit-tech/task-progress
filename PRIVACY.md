# Privacy notice

Task Progress 0.4.0 Public Beta · local macOS edition

## What stays on this Mac

Task Progress uses a local SQLite database for each user's chat identifiers, plan and step names, check definitions, commands, observations, references, manual confirmation records, timestamps, revision history and rerun requests. These records let the plugin restore work, display progress and reject stale results. The database is unencrypted. Protect your account and backups.

The default file is `~/.codex/task-progress/plans.sqlite`. When using a custom Codex home, look under `$CODEX_HOME/task-progress/`. Enhanced installation also saves a copy of your original AGENTS.md and the managed instructions in this directory. Review the preview before opting in. Standard installation needs no edits to your instructions.

## Where information can travel

The plugin has no telemetry endpoint, developer account or cloud sync service. Its browser panel communicates with a local server. Codex and GitHub have their own services and data practices. Installation or updates can use the network. Prompts, tool arguments and results, including evidence or task titles, may pass through Codex. The hook reads the event locally and uses the session identifier to supply planning guidance. It does not save the prompt.

Before writing new titles, expected outcomes, commands and evidence, the plugin masks common inline credentials. This best-effort filter cannot inspect everything. It does not scrub identifiers, arbitrary personal information, previous databases or chat transcripts. Exclude sensitive data before submitting it.

## Retention and deletion

- Completed plans and their evidence expire after 14 days. The next ordinary progress operation prunes them. Planning notices expire after three minutes. Unfinished or reopened plans persist.
- The read-only status tool filters expired records without deleting them. It reads only the specified chats and reports saved plan summaries. It cannot tell whether a tab is visible.
- Removing the plugin normally retains plan history. To delete **all** Task Progress plans for this Codex home, stop active sessions, back up what you need, then run `scripts/uninstall.command --purge --confirm-purge` from the registered ZIP installation. If already uninstalled, remove only the database and its matching SQLite sidecars after stopping all writers.
- This does not erase Codex chat history, CI reports, system backups or AGENTS.md backups. Review any remaining backups separately. Local file deletion cannot guarantee recovery is impossible.

See [Security](SECURITY.md) before reporting a privacy issue.
