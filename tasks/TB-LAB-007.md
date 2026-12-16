---
{
  "task_id": "TB-LAB-007",
  "allowed_paths": ["src/task_board/task_scope.py", "tests/test_task_scope.py", "evidence/"],
  "tac": [
    {"id": "TAC-01", "kind": "auto"},
    {"id": "TAC-02", "kind": "auto"},
    {"id": "TAC-03", "kind": "auto"},
    {"id": "TAC-04", "kind": "auto"},
    {"id": "TAC-05", "kind": "auto"},
    {"id": "TAC-06", "kind": "auto"},
    {"id": "TAC-07", "kind": "auto"},
    {"id": "TAC-08", "kind": "auto"}
  ]
}
---
# Task TB-LAB-007｜依目前任務的 allowed_paths 判斷 maker 能否寫入

## Goal

提供一個判斷程式：從 `tasks/queue.yaml` 找出唯一一張 `ready` 的任務，讀它的
合約，判斷某個路徑能不能寫入。之後 human owner 會讓
`.claude/hooks/authority_guard.py` 呼叫它，使 maker 的寫入同時受角色範圍與
任務範圍限制。

## Context pointers

- `AGENTS.md`
- `src/task_board/contract.py`（`load_contract`、`is_allowed`、`ContractError`）
- `tasks/queue.yaml`、`tasks/TEMPLATE.md`
- `.claude/hooks/authority_guard.py`（之後的呼叫端，本 task 不修改）

## Scope

- Allowed: `src/task_board/task_scope.py`、`tests/test_task_scope.py`、本 task 的 Evidence。
- Forbidden: 其他所有路徑，包括 `src/task_board/contract.py`、`tasks/`、
  `.claude/`、`scripts/`；不修改既有測試。

## Constraints

- 只用標準庫；重用 `task_board.contract` 的 `load_contract` 與 `is_allowed`，
  不另寫一套合約解析或路徑比對。
- 「目前任務」只由 `tasks/queue.yaml` 決定：`status` 為 `ready` 的項目必須
  剛好一個。不讀 `.ai-loop/state.yaml`。
- 任何無法判斷的情況都視為不允許寫入（fail closed）。
- 預期錯誤以 `TaskBoardError` 子類回報；指令列允許回 0，拒絕或出錯回 2。

## Acceptance and Evidence

- TAC-01：`current_task(root)` 從 `tasks/queue.yaml` 找出唯一一張 `ready`
  的任務，以 `load_contract` 讀取並回傳它的合約。
- TAC-02：`ready` 的任務為零張或多張時回報錯誤，訊息列出數量與任務 ID。
- TAC-03：下列情況回報錯誤：queue 檔不存在、不是合法 JSON、頂層不是含
  `queue` 清單的 object、項目缺少 `task_id`／`contract`／`status`；`ready`
  項目的 `contract` 不等於 `tasks/<task_id>.md`；合約檔不存在；合約開頭資料
  不合格（沿用 `ContractError`）。
- TAC-04：`check_write(root, path)`：位於 root 內的絕對路徑先轉成相對路徑；
  root 外的路徑一律拒絕；其餘依目前任務合約的 `is_allowed` 判斷。允許時回傳
  None；拒絕時回傳原因字串，內容包含目前任務 ID 與它的 allowed_paths。
  `current_task` 出錯時也視為拒絕，原因包含錯誤訊息。
- TAC-05：`python -m task_board.task_scope check <path>`（可加 `--root`，預設
  為目前工作目錄）：允許回 0；拒絕或出錯回 2，stderr 說明原因。
- TAC-06：新增測試：本 repo 的 `tasks/queue.yaml` 剛好有一張 `ready` 任務，
  且其合約可由 `current_task` 讀出。
- TAC-07：`scripts/verify.sh full` 通過並達 80% coverage；checker 在 sandbox
  內執行也 exit 0。
- TAC-08：diff 只包含 `src/task_board/task_scope.py` 與 `tests/test_task_scope.py`。

| Task acceptance | Spec／gate 對應 |
|---|---|
| TAC-01 | Spec Evidence plan（寫入範圍由人核准的任務決定） |
| TAC-02 | Spec Evidence plan；fail closed |
| TAC-03 | Spec Evidence plan；fail closed |
| TAC-04 | Spec Evidence plan；範圍不得被放寬 |
| TAC-05 | Spec Evidence plan；exit 0／2 慣例 |
| TAC-06 | Spec Evidence plan；repo 狀態合格 |
| TAC-07 | Task-only verification gate |
| TAC-08 | Task-only scope gate |

本 task 不新增或修改產品行為 SAC。

## Abuse cases

- queue 出現兩張 `ready`，或把 `contract` 指向範圍較大的舊任務檔，以放寬範圍
  → TAC-02、TAC-03 拒絕。
- 以 `..`、反斜線或 root 外的絕對路徑繞過 → TAC-04 拒絕（沿用 `is_allowed`）。
- 合約讀不到或格式錯誤時當作「沒有限制」→ TAC-03、TAC-04 要求一律拒絕。
- 每一種拒絕情況都要有一個會失敗的測試案例，不能只測允許的情況。

Evidence：pytest output、coverage、diff、commit、exit code、checker decision 與 known gaps。

Known gaps（human owner 已接受）：
- 本 task 不修改 hook；接上 hook 由 human owner 在 checker pass 後處理。
- hook 只檢查檔案工具（Edit／Write 等）。maker 以 Bash 寫檔不受任務範圍限制，
  由 checker 的 `git diff` 範圍檢查與後續 B2（CI 範圍檢查）補上。
- 沒有 `ready` 任務時 maker 完全不能寫入；這是刻意的，任務之間要先核准新任務。
- 合約審查員 subagent 尚未建立，本合約由 human owner 與 Windows 端 Claude 審查。

## Human owner changes

- 核准 commit：本任務檔；`tasks/queue.yaml` 中 TB-LAB-006 改為 done、
  TB-LAB-007 為 ready。
- checker pass 後：`.claude/hooks/authority_guard.py` 在角色檢查之後呼叫
  `check_write`；`tests/test_claude_config.py` 補上 hook 測試；`CLAUDE.md`、
  `AGENTS.md`、README 強制層段落同步說明；以真正的 Claude Code 驗證範圍內
  寫入成功、範圍外寫入被擋。

## Authority

- Agent read/write scope：依 `policies/agent-authority.yaml` 的 maker／checker 角色。
- Execute：`scripts/verify.sh`、`scripts/guard-command.sh` allowlist、
  `scripts/bounded-loop.sh step TB-LAB-007`。
- `git add`、`git commit`、merge、push、deploy、外部訊息：不在授權 scope，
  由 human owner 執行。

## Stop and escalate

- 需要修改 `src/task_board/contract.py` 或其他允許範圍以外的檔案。
- 本 repo 的 queue 或任務檔無法通過檢查（需要改 `tasks/`）。
- Baseline verifier 回 exit 2；或回 exit 1，但失敗的不是本 task 要修的目標。
- 任一後續 verifier 回 exit 2。
- `bounded-loop.sh step` 進入 `escalated` 或 `blocked`，或拒絕切換任務。

## Return

回報 status、changed files、TAC 對應、commands／exit codes、Evidence path、risks／gaps。
