# Task Progress installation

Use macOS with Python 3.10+, a signed-in local Codex setup and the Codex CLI on PATH. Check `python3 --version`, `codex --version` and `codex plugin marketplace list --json`. Use the same account and Codex home as Desktop. No sudo, npm, external Python packages or cloud service are required by the installer. Only install sources you trust. Review the hook, MCP commands and scripts first.

## Standard setup

Clone the repository or extract a trusted ZIP into a stable location under your home folder. Keep this folder in place while registered. In Terminal, enter the extracted folder containing README.md and run:

```sh
sh scripts/install.command
sh scripts/doctor.command
```

The installer registers this local marketplace using the Codex CLI, installs the plugin, copies the read-only status helper into the Codex data folder and runs a background connection check. The doctor checks tool discovery and a state read in an ephemeral thread. It does not navigate Desktop or verify panel visibility. No automatic hook trust. Review the Task Progress command under Settings → Hooks, approve it only after inspection, and try a new chat. You can explicitly request Task Progress if automatic activation is unavailable.

To use a non-default Codex home, export an absolute CODEX_HOME before running the scripts. Standard mode leaves AGENTS.md untouched on a fresh install. Reinstallation preserves an existing choice. The equivalent core CLI operations are:

```sh
codex plugin marketplace add "$PWD"
codex plugin add task-progress@task-progress-local
```

The bare CLI route skips the separate status helper and optional rules. Run install.command from the same checkout to add the helper.

## Optional Enhanced setup

For additional delegated-task guidance and background-only monitoring instructions, first preview the exact text, then run the second command only if you agree:

```sh
sh scripts/install.command --preview
sh scripts/install.command --enhanced
```

This modifies global AGENTS.md in the chosen Codex home. The original bytes are saved privately under task-progress/AGENTS.before-enhanced.md. Keep that backup safe. Existing manual Task Progress rules are not adopted automatically. Review any conflict yourself. To remove the managed block, run `sh scripts/install.command --standard`. Other text and subsequent edits outside that block remain. Edited blocks require manual review.

## Upgrades and troubleshooting

Close active plugin sessions and back up task-progress/plans.sqlite and any SQLite sidecars first. Keep your previous checkout until verification succeeds. Extract the new release to a **different stable folder**. Run this inside the **new** folder:

```sh
sh scripts/update.command
```

For an existing dedicated local marketplace, this switches the registered source to the new directory and reinstalls the plugin. Your plans stay in the same Codex home. No hooks are approved automatically. Review any changed command before trusting. Git-managed or shared marketplaces require separate management. Do not remove a shared marketplace to work around a conflict.

If setup stops, fix the reported issue and rerun the same command. Check the registered path with `codex plugin marketplace list --json`. Missing CLI or Python requires installing the prerequisite and restarting Terminal. If the helper has changed locally, inspect it and move it aside before retrying. Use [troubleshooting](troubleshooting.md) for connection failures.

## Removal

From the registered release folder, run `sh scripts/uninstall.command`. This removes the plugin, dedicated local marketplace, unmodified helper and managed instructions. The database, user backups and source directory remain. For permanent deletion of **all Task Progress plan and evidence history in this Codex home**, close all plugin sessions and instead run `sh scripts/uninstall.command --purge --confirm-purge` during uninstall. This does not erase Codex conversations, user files or backups.

## 繁體中文快速安裝

適用於 macOS 本機 Codex. 請先登入 Codex, 並確認 Terminal 可以執行 `python3 --version` (3.10 以上) 和 `codex plugin --help`. 一般使用不需安裝 Node.js.

### 1. 取得原始碼

```sh
git clone https://github.com/CJsGit-tech/task-progress.git
cd task-progress
```

沒有 Git 也可以從 GitHub 選 **Code → Download ZIP**, 解壓到長期保留的位置, 再用 Terminal 切換到包含 README.md 的資料夾. 安裝後請保留這個資料夾, Codex 會從這裡讀取外掛來源.

### 2. 安裝並確認連線

先查看 [安裝程式](../scripts/manage.py)、[Hook](../plugins/task-progress/hook.py) 和 [MCP 設定](../plugins/task-progress/.mcp.json). 確認信任後再執行.

```sh
sh scripts/install.command
```

預設 Standard 模式不動全域 AGENTS.md. 安裝會自動檢查連線, 預期列出 progress、panel_state、panel_rerun 和 show_progress, 並讀到空的計畫與重跑佇列. 如要重新診斷, 執行 `sh scripts/doctor.command`.

### 3. 審核 Hook 並試用

在 Codex 的 **Settings → Hooks** 找到 **Task Progress → UserPromptSubmit**. 這段 Python 會在沙箱外執行, 請只在審閱並信任後核准. 顯示 untrusted 表示尚未核准. 保留未核准狀態時, 可直接點名外掛試用.

開啟新的本機 Chat, 在有測試的練習專案輸入下面這句話.

> 請用 Task Progress 找出失敗的測試, 修正問題後重跑, 把測試證據放在對應步驟下.

預期會看到規劃提示、步驟和測試結果. 點開失敗的檢查可以查看實際輸出. 視窗若尚未顯示, 可在同一個 Chat 說「打開這個對話的 Task Progress 面板」. [實際畫面](../README.md#screenshots)

### 4. 更新或移除

更新前先關閉使用中的外掛工作階段並備份資料. Git 使用者在原目錄執行 `git pull --ff-only` 再執行 `sh scripts/update.command`. ZIP 使用者請從新版解壓目錄執行更新. 移除用 `sh scripts/uninstall.command`, 預設保留進度資料. 詳見 [資料保存方式](../PRIVACY.md).

目前為公開測試版, 已登入桌面版的自動啟動、重開對話與斷線復原驗收尚未全部完成. 如果目前已有其他來源的 Task Progress, 請先確認原安裝路徑, 不要重複安裝.
