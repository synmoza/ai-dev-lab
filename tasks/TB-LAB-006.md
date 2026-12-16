---
{
  "task_id": "TB-LAB-006",
  "allowed_paths": ["src/task_board/contract.py", "tests/test_contract.py", "evidence/"],
  "tac": [
    {"id": "TAC-01", "kind": "auto"},
    {"id": "TAC-02", "kind": "auto"},
    {"id": "TAC-03", "kind": "auto"},
    {"id": "TAC-04", "kind": "auto"},
    {"id": "TAC-05", "kind": "auto"},
    {"id": "TAC-06", "kind": "auto"},
    {"id": "TAC-07", "kind": "auto"},
    {"id": "TAC-08", "kind": "auto"},
    {"id": "TAC-09", "kind": "auto"}
  ]
}
---
# Task TB-LAB-006｜任務合約的機器可讀開頭資料：解析與檢查

## Goal

每個 `tasks/TB-LAB-NNN.md` 開頭 `---` 之間的 JSON（task_id、allowed_paths、
tac）可以被程式解析與檢查；之後的 hook（C4）與 CI 範圍檢查（B2）都讀這份
資料，不再依賴對中文段落的理解。

## Context pointers

- `AGENTS.md`
- `tasks/TEMPLATE.md`（開頭資料的格式說明）
- `tasks/TB-LAB-001.md` 到 `tasks/TB-LAB-006.md`（已補上開頭資料的實例）
- `specs/task-board.md`（Evidence plan）

## Scope

- Allowed: `src/task_board/contract.py`、`tests/test_contract.py`、本 task 的 Evidence。
- Forbidden: 其他所有路徑，包括 `tasks/`、`.claude/`、`scripts/`、
  `.github/`、`src/task_board/loop.py`；不修改既有測試。

## Constraints

- 只用標準庫。開頭資料是第一行為 `---`、下一個 `---` 行為止之間的 JSON object。
- 允許的欄位只有 `task_id`、`allowed_paths`、`tac`；`tac` 每項只有 `id`、`kind`。
- `allowed_paths` 只接受確切檔案或以 `/` 結尾的資料夾，相對於 repo 根目錄。
- 內文的驗收項目指以 `- TAC-` 加兩位數字開頭的行（後面可接 `：` 或 `（`）。
- 預期錯誤以 `TaskBoardError` 子類回報；指令列成功回 0、合約有錯回 2。

## Acceptance and Evidence

- TAC-01：能解析合法的開頭資料，回傳 task_id、allowed_paths、TAC 清單（含 kind）。
- TAC-02：下列情況拒絕並說明原因：沒有開頭資料、開頭資料沒有結束的 `---`、
  JSON 格式錯誤、不是 object、缺少或出現未知欄位、`task_id` 與檔名不一致、
  TAC 編號格式不是 `TAC-NN` 或重複、`kind` 不是 `auto` 或 `manual`。
- TAC-03：allowed_paths 拒絕：絕對路徑、含 `..` 的片段、反斜線、空字串、
  `.`、萬用字元（`*`、`?`、`[`）、重複項目。
- TAC-04：`is_allowed(contract, path)`：確切檔案必須完全相同，資料夾以它為
  前綴。比對前去掉開頭的 `./`；含 `..` 片段、反斜線或絕對路徑一律判定為不允許
  （例如 `src/../specs/x` 即使「看起來」從 `src/` 開始也不允許）。
- TAC-05：開頭資料的 TAC 編號集合與內文 `- TAC-NN` 行的編號集合必須相同；
  內文多一條或少一條都拒絕（順序不同不算錯）。
- TAC-06：`python -m task_board.contract check <path>`：合約正確回 0 並印出摘要；
  有錯回 2，stderr 說明原因；檔案不存在也回 2。
- TAC-07：新增測試：repo 中每個 `tasks/TB-LAB-*.md` 都通過檢查。
- TAC-08：`scripts/verify.sh full` 通過並達 80% coverage；checker 在 sandbox
  內執行也 exit 0。
- TAC-09：diff 只包含 `src/task_board/contract.py` 與 `tests/test_contract.py`。

| Task acceptance | Spec／gate 對應 |
|---|---|
| TAC-01 | Spec Evidence plan（合約可被機器讀取） |
| TAC-02 | Spec Evidence plan；exit 2 慣例 |
| TAC-03 | Spec Evidence plan；範圍不得被放寬 |
| TAC-04 | Spec Evidence plan；範圍不得被放寬 |
| TAC-05 | Spec Evidence plan；資料與內文一致 |
| TAC-06 | Spec Evidence plan；exit 0／2 慣例 |
| TAC-07 | Spec Evidence plan；所有既有合約合格 |
| TAC-08 | Task-only verification gate |
| TAC-09 | Task-only scope gate |

本 task 不新增或修改產品行為 SAC。

## Abuse cases

- 以路徑穿越、萬用字元、空字串或 `.` 把允許範圍放寬成整個 repo → TAC-03、TAC-04。
- 開頭資料少列或多列 TAC，讓人看內文以為有驗收、程式卻不檢查 → TAC-05。
- 檢查程式寫成永遠通過：每一種拒絕情況都要有一個會失敗的測試案例 → TAC-02、TAC-03。

Evidence：pytest output、coverage、diff、commit、exit code、checker decision 與 known gaps。

Known gaps（human owner 已接受）：
- 本 task 不讓 hook 或 CI 讀取開頭資料；分別由後續 C4、B2 處理。
- 開頭資料的範圍與內文 Scope 段落是否一致，無法自動判斷，由人審查
  （後續 C1 合約審查員）。
- 合約審查員 subagent 尚未建立，本合約由 human owner 與 Windows 端 Claude 審查。

## Human owner changes in the approval commit

- `tasks/TEMPLATE.md`：加入開頭資料與格式說明。
- `tasks/TB-LAB-001.md` 到 `tasks/TB-LAB-005.md`：依各自 Scope 段落補上開頭資料。
- `tasks/queue.yaml`：TB-LAB-005 done，TB-LAB-006 ready。

## Authority

- Agent read/write scope：依 `policies/agent-authority.yaml` 的 maker／checker 角色。
- Execute：`scripts/verify.sh`、`scripts/guard-command.sh` allowlist、
  `scripts/bounded-loop.sh step TB-LAB-006`。
- `git add`、`git commit`、merge、push、deploy、外部訊息：不在授權 scope，
  由 human owner 執行。

## Stop and escalate

- 任一既有任務檔無法通過檢查，且原因是任務檔本身寫錯（需要改 `tasks/`）。
- 修正需要改動允許範圍以外的檔案。
- Baseline verifier 回 exit 2；或回 exit 1，但失敗的不是本 task 要修的目標。
- 任一後續 verifier 回 exit 2。
- `bounded-loop.sh step` 進入 `escalated` 或 `blocked`，或拒絕切換任務。

## Return

回報 status、changed files、TAC 對應、commands／exit codes、Evidence path、risks／gaps。
