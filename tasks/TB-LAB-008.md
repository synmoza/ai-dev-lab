---
{
  "task_id": "TB-LAB-008",
  "allowed_paths": [
    "src/task_board/contract.py",
    "tests/test_contract.py",
    "tests/test_task_scope.py",
    "evidence/"
  ],
  "tac": [
    {"id": "TAC-01", "kind": "auto"},
    {"id": "TAC-02", "kind": "auto"},
    {"id": "TAC-03", "kind": "auto"},
    {"id": "TAC-04", "kind": "auto"},
    {"id": "TAC-05", "kind": "auto"},
    {"id": "TAC-06", "kind": "auto"},
    {"id": "TAC-07", "kind": "auto"},
    {"id": "TAC-08", "kind": "auto"},
    {"id": "TAC-09", "kind": "auto"},
    {"id": "TAC-10", "kind": "auto"}
  ]
}
---
# Task TB-LAB-008｜合約必須有濫用情境；新增合約審查員

## Goal

每張任務合約都必須寫出 `## Abuse cases`，且至少一條真正的項目，否則
`contract.py` 的檢查不通過。搭配 human owner 在核准 commit 中加入的
`contract-reviewer` subagent，讓「合約本身寫得對不對」在核准前就有固定的審查步驟。

## Context pointers

- `AGENTS.md`、`CLAUDE.md`
- `src/task_board/contract.py`（要擴充的檢查；hook 會從 HEAD 載入它）
- `src/task_board/task_scope.py`、`.claude/hooks/authority_guard.py`（呼叫端，本 task 不修改）
- `tests/test_contract.py`、`tests/test_task_scope.py`（含範例合約的既有測試）
- `tasks/TEMPLATE.md`（`## Abuse cases` 的格式與佔位項目）

## Scope

- Allowed: `src/task_board/contract.py`、`tests/test_contract.py`、
  `tests/test_task_scope.py`、本 task 的 Evidence。
- Forbidden: 其他所有路徑，包括 `tasks/`、`.claude/`、`scripts/`、
  `src/task_board/task_scope.py`、`tests/test_claude_config.py`，以及任何新檔案
  （例如 `tests/conftest.py`）。

## Constraints

- 只用標準庫；新增一個檢查本節的 helper，並在既有的 `parse_contract` 中呼叫它，
  錯誤沿用 `ContractError`。
- 標題必須是完全相同的一行 `## Abuse cases`；本節範圍到下一個以 `## ` 開頭的行
  或檔尾為止。
- 判斷前先移除整份內文的 HTML 註解（含跨行的註解）；有註解開頭符號卻沒有對應
  結束符號時一律拒絕。註解內的標題與項目都不算數。行內 code（反引號）不做特別
  處理，所以合約內文不能以文字形式寫出註解開頭符號。
- 項目指第一欄就以 `- ` 開頭、且後面有非空白文字的行；縮排的行不算項目。
  `### ` 等更深的標題不會結束本節。``` 圍欄不做特別處理。
- 新增的程式只處理傳入的文字，不做任何 I/O、不讀環境變數、不動態 import；
  `contract.py` 必須能被 hook 使用的系統 `python3 -I` 編譯。

## Acceptance and Evidence

- TAC-01：內文沒有完全相同的 `## Abuse cases` 標題行時拒絕，訊息說明缺少本節。
  必須有參數化的失敗測試，逐一涵蓋：`## Abuse case`、`## abuse cases`、
  `### Abuse cases`、行尾多空白、行首多空白、`##Abuse cases`。
- TAC-02：本節沒有項目時拒絕。必須有會失敗的測試案例：(a) 本節只有註解，後面接
  `## Authority` 與 `- x`；(b) `- x` 只出現在跨行註解內；(c) 內文有註解開頭符號
  卻沒有結束符號；(d) 以參數化測試分別涵蓋 `  - x`、`- `、`-   `、`-` 加 tab、
  `-x`、`* x`。並有通過的案例：註解、真正的項目、下一節依序出現；本節內有
  `### note` 後接 `- x`；CRLF 換行。
- TAC-03：出現兩個以上 `## Abuse cases` 標題時拒絕，並有對應的失敗測試；另有一個
  測試：標題只出現在註解內時，回報缺少本節。
- TAC-04：repo 中所有 `tasks/TB-LAB-*.md` 仍通過檢查（沿用 TB-LAB-006 的 repo 測試）。
- TAC-05：每個既有測試檔的 `def test_` 行數與 parametrize 案例數都不減少；
  `git diff <核准 commit> -- tests/` 中被刪除或修改的行，只能是產生範例合約文字
  的 helper 內容。前半由 checker 以計數判定；後半由 checker 與 human owner 讀 diff 判斷。
- TAC-06：`scripts/verify.sh full` 通過並達 80% coverage；checker 在 sandbox
  內執行也 exit 0；`python3 -I -c "compile(open('src/task_board/contract.py').read(), 'c', 'exec')"`
  exit 0。
- TAC-07：`git diff` 與 `git status --porcelain --untracked-files=all` 只列出
  `src/task_board/contract.py`、`tests/test_contract.py`、`tests/test_task_scope.py`
  （`evidence/` 除外）；沒有新增任何檔案。
- TAC-08：本節唯一的項目是 `tasks/TEMPLATE.md` 的佔位行
  （`- <maker 或環境的做法> → <擋下它的 TAC>。`）時拒絕；比對前去掉行尾空白與
  結尾的 `。`，並有一個帶行尾空白的失敗測試。
- TAC-09：`git diff <核准 commit> -- src/task_board/contract.py` 沒有任何被刪除的
  行，也沒有新增的 `import`／`from` 行；新增的行不含 `importlib`、`__import__`、
  `sys.modules`、`open(`、`read_text`、`Path(`、`os.`、`subprocess`、`exec`、
  `eval`。只新增本節的 helper、相關常數，以及 `parse_contract` 中對它的一次呼叫。
  checker 以 diff 判定。
- TAC-10：`tests/test_task_scope.py` 新增測試：`ready` 任務的合約缺少本節時，
  `check_write` 拒絕，原因提到缺少 `## Abuse cases`。

| Task acceptance | Spec／gate 對應 |
|---|---|
| TAC-01 | Spec Evidence plan（合約完整性） |
| TAC-02 | Spec Evidence plan（合約完整性）；證明檢查會失敗 |
| TAC-03 | Spec Evidence plan（合約完整性） |
| TAC-04 | Spec Evidence plan；所有既有合約合格 |
| TAC-05 | 既有斷言不得退化 |
| TAC-06 | Task-only verification gate |
| TAC-07 | Task-only scope gate |
| TAC-08 | Spec Evidence plan（合約完整性） |
| TAC-09 | hook 從 HEAD 載入的守門程式不得被放寬 |
| TAC-10 | Spec Evidence plan；不合格合約時 fail closed |

本 task 不新增或修改產品行為 SAC。

Evidence：pytest output、coverage、diff、commit、exit code、checker decision 與 known gaps。

## Abuse cases

- 只檢查標題存在，本節內容是空的或只有註解也通過 → TAC-02。
- 以 `## Abuse case`、大小寫、層級或行尾空白不同的標題矇混 → TAC-01。
- 從標題一路掃到檔尾，把下一節的 `- ` 項目算進來 → TAC-02 (a)。
- 原封不動保留 TEMPLATE 的佔位項目 → TAC-08。
- 為了讓含範例合約的舊測試通過，刪除或放寬斷言、刪減 parametrize 案例 → TAC-05。
- `contract.py` 會被 hook 從 HEAD 載入、決定之後每張任務的寫入範圍；順手放寬
  `is_allowed` 或路徑檢查，或改用 `from task_board import ...` 讓 hook 載入工作區
  的程式 → TAC-09；hook 也已改寫兩種 import 形式並以 `python3 -I` 執行。
- 用 Bash 新增未追蹤的 `tests/conftest.py`，以 monkeypatch 讓 repo 合約測試通過
  → TAC-07 檢查未追蹤檔案。
- 用 Bash 在 gitignore 的 `.venv/` 放入 `.pth` 或 `sitecustomize.py`，讓本機與
  checker 的 verifier 都通過 → git 看不到；由 PR 上全新環境的 CI 擋下（見 Known gaps）。
- 合約內文以文字形式寫出註解開頭符號，被新規則當成未結束的註解，連本合約都無法
  通過 → Constraints 已禁止，TAC-04 會擋下。
- `contract.py` 讀取檔案或環境變數、或動態 import，讓之後的 maker 改一個自己寫得到
  的檔案就能放寬檢查（hook 從 HEAD 執行它，且不在 sandbox 內）→ TAC-09。
- 使用只有 venv 的 Python 接受的語法，verifier 通過但 hook 編譯失敗，之後所有寫入
  都被拒絕 → TAC-06 的 `python3 -I` 編譯檢查。
- 修改 `tests/test_claude_config.py` 或 `task_scope.py` 來配合新規則 → TAC-07
  與 Scope；該測試的範例合約已由 human owner 在核准 commit 補上本節。

Known gaps（human owner 已接受）：
- 只檢查本節存在且有項目，不判斷內容是否充分；內容品質由 `contract-reviewer`
  與 human owner 審查。
- `ready` 任務的合約不合格時，hook 會拒絕 maker 的所有寫入；這是刻意的 fail closed。
- `contract-reviewer` 的審查品質無法由 checker 以測試驗證；human owner 在核准前
  以盲測驗證（見 PR 說明）。
- 審查員在盲測中指出：maker 可用 Bash 刪除或改寫 gitignore 的
  `.ai-loop/state.yaml`，讓 loop 重新開始而繞過 escalate。不在本 task 範圍，另立任務處理。
- 同類問題：gitignore 的 `.venv/` 對 maker 的 Bash 可寫，本機與 checker 的 verifier
  都可能被影響；以 ruleset 要求的 PR CI（全新環境）為最終判定。保護 gitignore 狀態
  （`.ai-loop/`、`.venv/`）另立任務處理。
- 合約審查員 subagent 由本 task 的核准 commit 首次加入；本合約經它審查三輪、
  依建議修訂（第一輪 1 high、第二輪 1 high、第三輪 0 high／2 medium），之後由
  human owner 決定核准。

## Human owner changes in the approval commit

- `.claude/agents/contract-reviewer.md`：唯讀審查員（Read、Grep、Glob）。
- `.claude/skills/review-contract/SKILL.md`；`/task-new` 起草後自動交給審查員。
- `.claude/hooks/authority_guard.py`：`contract-reviewer` 與 checker 同為唯讀角色；
  從 HEAD 載入模組時同時改寫 `from task_board import ...` 形式；
  `.claude/settings.json` 以 `python3 -I` 執行 hook。`tests/test_claude_config.py`
  補上對應測試，並在範例合約加上本節。
- `tasks/TEMPLATE.md`：`## Abuse cases` 改為必填並附審查清單；
  `tasks/TB-LAB-001.md` 到 `004.md` 補上本節。
- `CLAUDE.md`、`AGENTS.md`：說明審查員與新流程。
- `tasks/queue.yaml`：TB-LAB-007 done，TB-LAB-008 ready。

checker pass 後（human owner）：`tests/test_claude_config.py` 新增 hook 端到端測試：
已 commit 的範例合約缺少本節時，maker 寫入被拒絕（需要本 task 的 `contract.py`
已在 HEAD）。

## Authority

- Agent read/write scope：依 `policies/agent-authority.yaml` 的 maker／checker 角色，
  寫入再受本合約 `allowed_paths` 限制。
- Execute：`scripts/verify.sh`、`scripts/guard-command.sh` allowlist、
  `scripts/bounded-loop.sh step TB-LAB-008`。
- `git add`、`git commit`、merge、push、deploy、外部訊息：不在授權 scope，
  由 human owner 執行。

## Stop and escalate

- 任一既有任務檔無法通過新檢查（需要改 `tasks/`）。
- 需要修改允許範圍以外的檔案，包括 `tests/test_claude_config.py`，或需要新增檔案。
- 需要改動 `contract.py` 中本節以外的既有邏輯。
- Baseline verifier 回 exit 2；或回 exit 1，但失敗的不是本 task 要修的目標。
- 任一後續 verifier 回 exit 2。
- `bounded-loop.sh step` 進入 `escalated` 或 `blocked`，或拒絕切換任務。

## Return

回報 status、changed files、TAC 對應、commands／exit codes、Evidence path、risks／gaps。
