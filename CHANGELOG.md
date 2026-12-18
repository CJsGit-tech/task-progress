# Release notes

## 0.4.0

- Choose from eleven check types per step. Keep existing Unit and E2E histories.
- Require named output, an observation with a reference, or personal confirmation depending on the mode.
- Show checks, evidence, history and the appropriate action in English and Traditional Chinese.
- The hook script is unchanged from 0.3.1. Codex may still flag it as modified after the installation path changes. [Review hook status and try a fresh chat](docs/installation.md#verify-the-sidebar).
- [Checks verification](ACCEPTANCE.md#checks-verification-results) covers all 24 CK scenarios, including sidebar reuse and an upgrade from 0.3.1.

## 0.3.1

- Check the current chat’s sidebar before ordinary work and follow-ups. Reuse an existing tracker and check for pending opens. Reserve background mode for explicit requests.

## 0.3.0 Public Beta (source preview)

- Install, check, update or remove the plugin from the extracted package. Standard mode makes no changes to global instructions. Enhanced mode is optional.
- Read saved progress across specified chats without opening a tab. Unknown visibility remains unknown.
- Follow the checklist in English or Traditional Chinese with light and dark appearances.
- Review privacy guidance and credential masking before sharing test evidence.

Keep a backup of your local database before upgrading. Review modified hooks again. Registered marketplaces must point to a stable directory. This package targets local macOS users. No cloud service, account creation or telemetry is included.

## 0.2.3

Introduced per-chat tab reuse across restarts, a delegated-task fallback and a standalone passive status utility.
