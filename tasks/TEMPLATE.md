---
{
  "task_id": "TB-LAB-NNN",
  "allowed_paths": ["src/task_board/<file>.py", "tests/<file>.py", "evidence/"],
  "tac": [
    {"id": "TAC-01", "kind": "auto"},
    {"id": "TAC-02", "kind": "auto"}
  ]
}
---
# Task TB-LAB-NNN｜<一句話說明要交付的行為>

<!--
使用方式：
1. 複製成 `tasks/TB-LAB-NNN.md`，NNN 取下一個未使用的編號。
   檔案開頭 `---` 之間的 JSON 是機器可讀的合約，允許範圍以它為準：
   - `task_id` 必須與檔名相同。
   - `allowed_paths` 只寫確切檔案，或以 `/` 結尾的資料夾；不得使用
     萬用字元、`..`、絕對路徑。下方 Scope 段落要和它一致。
   - `tac` 列出內文每一條 `- TAC-NN` 驗收項目；`kind` 為 `auto`
     （測試驗證）或 `manual`（human owner 確認）。
2. 若需要新的產品行為，先在 `specs/task-board.md` 新增或修改 SAC，
   Spec 變更屬於人工決策，不交給 Agent。
3. 在 `tasks/queue.yaml` 加一筆 `{"task_id", "contract", "status": "ready",
   "depends_on"}`。
4. 由 human owner commit 上述檔案；commit 即代表核准這張 task。
5. 不需要 reset：`scripts/bounded-loop.sh step TB-LAB-NNN` 會在上一張
   task 為 `done` 時自動開始新 task。上一張若停在 `retrying`、`escalated`
   或 `blocked`，human owner 先處理並 `reset`。
刪掉本註解後再 commit。
-->

## Goal

<完成後，使用者可以觀察到什麼行為？用可驗證的句子描述。>

## Context pointers

- `AGENTS.md`
- `specs/task-board.md`
- `context/context-manifest.md`
- `policies/agent-authority.yaml`

## Scope

- Allowed: <例如 `src/task_board/`、`tests/`、本 task 的 Evidence。>
- Forbidden: <明確列出不可碰的路徑與功能，例如 Spec、policy、網路、資料庫。>

## Constraints

- Python 3.12+；exact tool profile 由
  `constraints/runtime-profile.txt` 定義。
- Runtime 只用標準庫。
- <本 task 特有的技術限制。>

## Acceptance and Evidence

- TAC-01：<可由測試或命令驗證的驗收條件。>
- TAC-02：<…>
- TAC-NN：`scripts/verify.sh full` 通過並達 80% coverage。

| Task acceptance | Spec／gate 對應 |
|---|---|
| TAC-01 | SAC-<編號> |
| TAC-NN | Task-only verification gate |

Evidence：pytest output、coverage、diff、commit、exit code 與 known gaps。

## Abuse cases

<!--
必填，至少一條 `- ` 開頭的項目。每條寫「maker 或環境怎麼做 → 哪條 TAC 擋下」。
逐項想過：狀態能否被繞過、是否信任 maker 改得到的輸入、出錯時是否放行、
測試能否永遠通過、能否藉機刪改斷言、人與 maker 的改動順序會不會卡死、
sandbox／CI 環境差異、範圍是否大於需要。核准前用 `/review-contract` 審查。
-->

- <maker 或環境的做法> → <擋下它的 TAC>。

## Authority

- Agent read/write scope：依 `policies/agent-authority.yaml` 的 maker／checker 角色。
- Execute：`scripts/verify.sh`、`scripts/guard-command.sh` allowlist、
  `scripts/bounded-loop.sh step TB-LAB-NNN`。
- Merge、push、deploy、外部訊息：不在授權 scope，由 human owner 執行。

## Stop and escalate

- Acceptance 需要改動 `specs/task-board.md` 或 policy。
- 需要 runtime dependency、network、credential 或 production data。
- Baseline verifier 回 exit 2；或回 exit 1，但失敗的不是本 task 要修的目標。
- 任一後續 verifier 回 exit 2。
- `bounded-loop.sh step` 進入 `escalated` 或 `blocked`。

## Return

回報 status、changed files、TAC／SAC 對應、commands／exit codes、Evidence path、risks／gaps。
