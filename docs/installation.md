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

## Verify the sidebar

1. Review [hook.py](../plugins/task-progress/hook.py) under **Settings → Hooks → Task Progress → UserPromptSubmit** or use `/hooks` in the Codex CLI. The command `python3 -B "$PLUGIN_ROOT/hook.py"` runs outside the sandbox. Trust only the reviewed hook if you want automatic activation.
2. Run `sh scripts/doctor.command`. Look for `Activation hook trusted`, the tools `progress`, `panel_state`, `panel_rerun` and `show_progress`, and a successful state read. An empty plan list belongs to the diagnostic session. Your existing chats keep their plans.
3. Start a fresh local chat and try the [two example requests](../README.md#first-task) without naming Task Progress. Wait for the first checklist to appear on the right. After the follow-up, verify that the new steps appear in the original tab and that the number of Task Progress tabs stays at one. A queued open can wait until the chat is visible. Avoid repeated open requests.
4. For a separate task, explicitly ask to run in the background. Codex should track progress without opening or focusing a tab. The next ordinary task checks the sidebar again.

## Optional Enhanced setup

For additional delegated-task guidance and background-only monitoring instructions, first preview the exact text, then run the second command only if you agree:

```sh
sh scripts/install.command --preview
sh scripts/install.command --enhanced
```

This modifies global AGENTS.md in the chosen Codex home. The original bytes are saved privately under task-progress/AGENTS.before-enhanced.md. Keep that backup safe. Existing manual Task Progress rules are not adopted automatically. Review any conflict yourself. To remove the managed block, run `sh scripts/install.command --standard`. Other text and subsequent edits outside that block remain. Edited blocks require manual review.

## Upgrades and troubleshooting

Close active plugin sessions first. Keep the same Codex home. To back up plans and SQLite sidecars on macOS, copy the data directory into a new private folder.

```sh
backup=$(mktemp -d "$HOME/task-progress-backup.XXXXXXXX") &&
  cp -R "${CODEX_HOME:-$HOME/.codex}/task-progress" "$backup/" &&
  echo "$backup"
```

**Git checkout** — From the registered directory, fast-forward the checkout, review the changed files and run the updater.

```sh
git pull --ff-only
sh scripts/update.command
```

**Downloaded ZIP** — Extract the new version to a different permanent folder. Keep the previous folder until verification succeeds. From the new folder containing README.md, run `sh scripts/update.command`.

**After either upgrade**, run `sh scripts/doctor.command` and check the hook status. The hook script is unchanged from 0.3.1. A status of `modified` or `untrusted` means approval is pending. [Verify the sidebar](#verify-the-sidebar) in a new chat. Existing sessions can keep an older connection.

To check that the upgrade preserved your data, revisit a recent chat with a known completed check. Expand it and compare its evidence with the original result. A blank diagnostic session cannot confirm migration. If the history is missing, keep your backup and check that the CLI and Desktop use the same Codex home before reinstalling.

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

也可以在 Codex CLI 輸入 `/hooks`, 核對指令為 `python3 -B "$PLUGIN_ROOT/hook.py"`. 審核後執行 `sh scripts/doctor.command`, 確認看到 `Activation hook trusted` 和四個工具. 診斷用的空計畫清單屬於新建的暫時工作階段, 原有進度仍保留在各自的 Chat.

在練習專案開啟新的本機 Chat, 不必點名外掛. 先輸入第一個任務.

> 寫一個 Python 函式計算單價乘數量的小計, 負數要拒絕. 加上正常、零和負數的單元測試並執行.

預期 Codex 在查看專案前先檢查側欄, 找不到進度分頁時會要求在右側開啟一次. 看到步驟和測試結果後, 接著輸入下面的需求.

> 加上多筆訂單加總功能, 再測試空清單.

確認同一個分頁更新, 沒有新增第二個追蹤分頁. 若顯示排隊中, 回到該 Chat 等候即可. 若仍未顯示, 可說「打開這個對話的 Task Progress 面板」. [實際畫面](../README.md#screenshots)

若當次不想開側欄, 可明確說「這個任務請在背景執行」. 下次一般任務會重新檢查. 單純查詢其他 Chat 的進度時不會切換對話.

### 4. 從舊版更新到 0.4.0

先結束使用中的外掛工作階段, 依[備份步驟](#upgrades-and-troubleshooting)保存資料. 如果已安裝 Task Progress, 請使用原本的 Codex home, 避免新增第二個安裝來源.

- **Git** 使用者在原本的目錄執行 `git pull --ff-only`, 檢閱變更後執行 `sh scripts/update.command`.
- **ZIP** 使用者將新版解壓到另一個固定目錄, 在新目錄執行 `sh scripts/update.command`. 確認升級成功後再清理舊目錄.

0.4.0 沿用 0.3.1 的 Hook, 舊測試紀錄可直接讀取. 若顯示 `modified` 或 `untrusted`, 請重新審閱並只核准你信任的 Hook. 重跑 `sh scripts/doctor.command`, 開新 Chat 依第 3 步驗證. 舊 Chat 可能仍使用先前的連線.

回到近期有完成檢查的 Chat, 展開該項目並核對原有的結果與證據. 診斷工具的空清單無法驗證資料是否保留. 如果看不到歷史紀錄, 先保留備份, 核對 CLI 和 Desktop 是否使用同一個 Codex home.

### 5. 確認新版 Checks

在新 Chat 請 Codex 比對兩份報表的來源並重算百分比. 確認側欄分別列出研究與資料驗證, 展開後可查看實際結果和參考資料. 人工驗收只適用於必須由你判定的項目. 請先核對預期結果, 再於自己的 Terminal 從外掛目錄執行 `python3 -I -B scripts/confirm.py --help`. [驗收方式](usage.md#verify-and-repeat-a-check)

### 6. 移除

在目前註冊的目錄執行 `sh scripts/uninstall.command`, 預設保留進度資料. 詳見[資料保存方式](../PRIVACY.md).
