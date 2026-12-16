"""Parse and check the machine-readable front matter of task contracts."""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from task_board.domain import TaskBoardError

DELIMITER = "---"
FIELDS = frozenset({"task_id", "allowed_paths", "tac"})
TAC_FIELDS = frozenset({"id", "kind"})
TAC_KINDS = frozenset({"auto", "manual"})
TAC_ID_PATTERN = re.compile(r"TAC-[0-9]{2}")
BODY_TAC_PATTERN = re.compile(r"- (TAC-[0-9]{2})(?:：|（)")
WILDCARDS = frozenset("*?[")
ABUSE_HEADING = "## Abuse cases"
SECTION_PREFIX = "## "
ITEM_PREFIX = "- "
COMMENT_START = "<!--"
COMMENT_END = "-->"
ABUSE_PLACEHOLDER = "- <maker 或環境的做法> → <擋下它的 TAC>"


class ContractError(TaskBoardError):
    """Raised when a task contract's front matter cannot be trusted."""


@dataclass(frozen=True)
class Acceptance:
    """One task acceptance criterion declared in the front matter."""

    id: str
    kind: str


@dataclass(frozen=True)
class Contract:
    """The checked, machine-readable part of a task contract."""

    task_id: str
    allowed_paths: Tuple[str, ...]
    tac: Tuple[Acceptance, ...]


def _reject_duplicate_keys(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ContractError(f"front matter has duplicate key: {key}")
        result[key] = value
    return result


def _split(text: str) -> Tuple[str, List[str]]:
    lines = text.splitlines()
    if not lines or lines[0] != DELIMITER:
        raise ContractError("missing front matter: first line must be ---")
    try:
        end = lines.index(DELIMITER, 1)
    except ValueError:
        raise ContractError("front matter has no closing --- line") from None
    return "\n".join(lines[1:end]), lines[end + 1 :]


def _load_json(raw: str) -> Dict[str, Any]:
    try:
        data = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)
    except json.JSONDecodeError as exc:
        raise ContractError(f"front matter is not valid JSON: {exc}") from None
    if not isinstance(data, dict):
        raise ContractError("front matter must be a JSON object")
    missing = sorted(FIELDS - data.keys())
    if missing:
        raise ContractError(f"front matter is missing fields: {', '.join(missing)}")
    unknown = sorted(data.keys() - FIELDS)
    if unknown:
        raise ContractError(f"front matter has unknown fields: {', '.join(unknown)}")
    return data


def _path_is_unsafe(path: str) -> bool:
    if not path or path.startswith("/") or "\\" in path:
        return True
    if any(char in WILDCARDS for char in path):
        return True
    segments = path[:-1].split("/") if path.endswith("/") else path.split("/")
    return any(segment in ("", ".", "..") for segment in segments)


def _check_task_id(value: Any, expected: str) -> str:
    if not isinstance(value, str):
        raise ContractError("task_id must be a string")
    if value != expected:
        raise ContractError(f"task_id {value} does not match file name {expected}")
    return value


def _check_paths(value: Any) -> Tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ContractError("allowed_paths must be a non-empty list")
    seen = set()
    for path in value:
        if not isinstance(path, str):
            raise ContractError("allowed_paths entries must be strings")
        if _path_is_unsafe(path):
            raise ContractError(
                f"allowed_paths entry {path!r} must be an exact relative file "
                "or a directory ending in /, without wildcards, '.', or '..'"
            )
        if path in seen:
            raise ContractError(f"allowed_paths has duplicate entry: {path}")
        seen.add(path)
    return tuple(value)


def _check_tac(value: Any) -> Tuple[Acceptance, ...]:
    if not isinstance(value, list) or not value:
        raise ContractError("tac must be a non-empty list")
    result = []
    seen = set()
    for item in value:
        if not isinstance(item, dict) or item.keys() != TAC_FIELDS:
            raise ContractError("each tac entry must have exactly id and kind")
        tac_id, kind = item["id"], item["kind"]
        if not isinstance(tac_id, str) or not TAC_ID_PATTERN.fullmatch(tac_id):
            raise ContractError(f"tac id {tac_id!r} must look like TAC-NN")
        if tac_id in seen:
            raise ContractError(f"tac has duplicate id: {tac_id}")
        if not isinstance(kind, str) or kind not in TAC_KINDS:
            raise ContractError(f"tac {tac_id} kind {kind!r} must be auto or manual")
        seen.add(tac_id)
        result.append(Acceptance(id=tac_id, kind=kind))
    return tuple(result)


def _check_body(tac: Tuple[Acceptance, ...], body: Sequence[str]) -> None:
    body_ids: List[str] = []
    for line in body:
        match = BODY_TAC_PATTERN.match(line)
        if match:
            body_ids.append(match.group(1))
    duplicates = sorted({tac_id for tac_id in body_ids if body_ids.count(tac_id) > 1})
    if duplicates:
        raise ContractError(f"body has duplicate TAC lines: {', '.join(duplicates)}")
    declared = {item.id for item in tac}
    extra = sorted(set(body_ids) - declared)
    if extra:
        raise ContractError(f"body TAC not in front matter: {', '.join(extra)}")
    missing = sorted(declared - set(body_ids))
    if missing:
        raise ContractError(f"front matter TAC not in body: {', '.join(missing)}")


def _strip_comments(text: str) -> str:
    parts: List[str] = []
    position = 0
    while True:
        start = text.find(COMMENT_START, position)
        if start < 0:
            parts.append(text[position:])
            return "".join(parts)
        end = text.find(COMMENT_END, start + len(COMMENT_START))
        if end < 0:
            raise ContractError("body has an HTML comment that is never closed")
        parts.append(text[position:start])
        position = end + len(COMMENT_END)


def _is_abuse_item(line: str) -> bool:
    return line.startswith(ITEM_PREFIX) and bool(line[len(ITEM_PREFIX) :].strip())


def _is_placeholder(line: str) -> bool:
    text = line.rstrip()
    if text.endswith("。"):
        text = text[: -len("。")]
    return text == ABUSE_PLACEHOLDER


def _check_abuse_cases(body: Sequence[str]) -> None:
    lines = _strip_comments("\n".join(body)).splitlines()
    starts = [index for index, line in enumerate(lines) if line == ABUSE_HEADING]
    if not starts:
        raise ContractError(f"body is missing {ABUSE_HEADING} section")
    if len(starts) > 1:
        raise ContractError(f"body has more than one {ABUSE_HEADING} section")
    section: List[str] = []
    for line in lines[starts[0] + 1 :]:
        if line.startswith(SECTION_PREFIX):
            break
        section.append(line)
    items = [line for line in section if _is_abuse_item(line)]
    if not items:
        raise ContractError(f"{ABUSE_HEADING} has no items")
    if all(_is_placeholder(line) for line in items):
        raise ContractError(
            f"{ABUSE_HEADING} has no items other than the TEMPLATE placeholder"
        )


def parse_contract(text: str, expected_task_id: str) -> Contract:
    """Parse and check a contract whose file name gives ``expected_task_id``."""

    raw, body = _split(text)
    data = _load_json(raw)
    contract = Contract(
        task_id=_check_task_id(data["task_id"], expected_task_id),
        allowed_paths=_check_paths(data["allowed_paths"]),
        tac=_check_tac(data["tac"]),
    )
    _check_body(contract.tac, body)
    _check_abuse_cases(body)
    return contract


def load_contract(path: Path) -> Contract:
    """Read ``path`` and check it, using the file stem as the task ID."""

    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ContractError(f"contract file not found: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise ContractError(f"cannot read contract {path}: {exc}") from None
    return parse_contract(text, path.stem)


def is_allowed(contract: Contract, path: str) -> bool:
    """Return whether a repo-relative ``path`` is inside the contract scope."""

    while path.startswith("./"):
        path = path[2:]
    if path.endswith("/") or _path_is_unsafe(path):
        return False
    for allowed in contract.allowed_paths:
        if allowed.endswith("/"):
            if path.startswith(allowed):
                return True
        elif path == allowed:
            return True
    return False


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m task_board.contract")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="check one task contract")
    check.add_argument("path", type=Path)
    args = parser.parse_args(argv)

    try:
        contract = load_contract(args.path)
    except ContractError as exc:
        print(f"contract error: {exc}", file=sys.stderr)
        return 2
    manual = sum(1 for item in contract.tac if item.kind == "manual")
    print(
        f"{contract.task_id}: {len(contract.allowed_paths)} allowed paths, "
        f"{len(contract.tac)} TAC ({len(contract.tac) - manual} auto, "
        f"{manual} manual)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
