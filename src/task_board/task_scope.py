"""Decide whether the maker may write a path, by the ready task's contract.

The current task is the single ``ready`` entry of ``tasks/queue.yaml``.
Anything that cannot be decided is treated as a refusal (fail closed).
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from task_board.contract import Contract, is_allowed, load_contract
from task_board.domain import TaskBoardError

QUEUE_PATH = Path("tasks") / "queue.yaml"
ITEM_FIELDS = ("task_id", "contract", "status")
READY = "ready"


class TaskScopeError(TaskBoardError):
    """Raised when the current task cannot be determined from the queue."""


def _reject_duplicate_keys(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise TaskScopeError(f"task queue has duplicate key: {key}")
        result[key] = value
    return result


def _load_queue(root: Path) -> List[Dict[str, str]]:
    path = root / QUEUE_PATH
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise TaskScopeError(f"task queue not found: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise TaskScopeError(f"cannot read task queue {path}: {exc}") from None
    try:
        data = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except json.JSONDecodeError as exc:
        raise TaskScopeError(f"task queue is not valid JSON: {exc}") from None
    if not isinstance(data, dict) or not isinstance(data.get("queue"), list):
        raise TaskScopeError("task queue must be a JSON object with a queue list")
    items = data["queue"]
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise TaskScopeError(f"task queue item {index} must be an object")
        for field in ITEM_FIELDS:
            if not isinstance(item.get(field), str):
                raise TaskScopeError(f"task queue item {index} needs a string {field}")
    return items


def current_task(root: Path) -> Contract:
    """Return the contract of the single ``ready`` task in ``root``'s queue."""

    ready = [item for item in _load_queue(root) if item["status"] == READY]
    if len(ready) != 1:
        ids = ", ".join(item["task_id"] for item in ready) or "none"
        raise TaskScopeError(
            f"task queue must have exactly 1 ready task, found {len(ready)} "
            f"ready: {ids}"
        )
    task_id, contract = ready[0]["task_id"], ready[0]["contract"]
    expected = f"tasks/{task_id}.md"
    if contract != expected:
        raise TaskScopeError(
            f"ready task {task_id} contract {contract!r} must be {expected}"
        )
    return load_contract(root / expected)


def _relative_to_root(root: Path, path: str) -> Optional[str]:
    """Return ``path`` relative to ``root``, or None when it lies outside."""

    if not os.path.isabs(path):
        return path
    for base in (str(root.absolute()), str(root.resolve())):
        prefix = base.rstrip("/") + "/"
        if path.startswith(prefix):
            return path[len(prefix) :]
    return None


def check_write(root: Path, path: str) -> Optional[str]:
    """Return None if the current task allows writing ``path``, else a reason."""

    try:
        contract = current_task(root)
    except TaskBoardError as exc:
        return f"cannot determine the current task: {exc}"
    allowed = ", ".join(contract.allowed_paths)
    scope = f"task {contract.task_id} allows only: {allowed}"
    relative = _relative_to_root(root, path)
    if relative is None:
        return f"{path} is outside the repository root {root}; {scope}"
    if not is_allowed(contract, relative):
        return f"{path} is outside the scope of {scope}"
    return None


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m task_board.task_scope")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="check one path against the task")
    check.add_argument("path")
    check.add_argument("--root", type=Path, default=None)
    args = parser.parse_args(argv)

    root = Path.cwd() if args.root is None else args.root
    reason = check_write(root, args.path)
    if reason is not None:
        print(f"write refused: {reason}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
