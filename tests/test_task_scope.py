import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from task_board.contract import ContractError
from task_board.domain import TaskBoardError
from task_board.task_scope import (
    TaskScopeError,
    check_write,
    current_task,
    main,
)

ROOT = Path(__file__).resolve().parents[1]
PATHS = ["src/task_board/task_scope.py", "tests/", "evidence/"]


def _contract_text(task_id: str, paths: Optional[List[str]] = None) -> str:
    front = {
        "task_id": task_id,
        "allowed_paths": PATHS if paths is None else paths,
        "tac": [{"id": "TAC-01", "kind": "auto"}],
    }
    body = (
        f"# Task {task_id}\n\n- TAC-01：something verifiable.\n"
        "\n## Abuse cases\n\n- 放寬範圍 → TAC-01。\n"
    )
    return "---\n" + json.dumps(front, indent=2) + "\n---\n" + body


def _item(task_id: str, status: str = "done", **overrides: Any) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "task_id": task_id,
        "contract": f"tasks/{task_id}.md",
        "status": status,
        "depends_on": [],
    }
    item.update(overrides)
    return item


def _repo(
    tmp_path: Path,
    items: Optional[List[Any]] = None,
    queue_text: Optional[str] = None,
    contracts: Optional[Dict[str, str]] = None,
) -> Path:
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    if queue_text is None:
        if items is None:
            items = [_item("TB-LAB-001"), _item("TB-LAB-002", "ready")]
        queue_text = json.dumps({"queue": items}, indent=2)
    (tasks / "queue.yaml").write_text(queue_text, encoding="utf-8")
    if contracts is None:
        contracts = {
            "TB-LAB-001": _contract_text("TB-LAB-001", ["src/"]),
            "TB-LAB-002": _contract_text("TB-LAB-002"),
        }
    for task_id, text in contracts.items():
        (tasks / f"{task_id}.md").write_text(text, encoding="utf-8")
    return tmp_path


def _scope_error(root: Path, *needles: str) -> str:
    with pytest.raises(TaskScopeError) as excinfo:
        current_task(root)
    message = str(excinfo.value)
    for needle in needles:
        assert needle in message
    return message


# TAC-01: the single ready task's contract is loaded with load_contract.


def test_current_task_returns_contract_of_the_ready_task(tmp_path: Path) -> None:
    contract = current_task(_repo(tmp_path))

    assert contract.task_id == "TB-LAB-002"
    assert contract.allowed_paths == tuple(PATHS)


def test_current_task_ignores_other_statuses(tmp_path: Path) -> None:
    items = [
        _item("TB-LAB-001", "blocked"),
        _item("TB-LAB-002", "ready"),
        _item("TB-LAB-003", "backlog"),
    ]
    root = _repo(tmp_path, items)

    assert current_task(root).task_id == "TB-LAB-002"


def test_scope_error_is_a_task_board_error() -> None:
    assert issubclass(TaskScopeError, TaskBoardError)


# TAC-02: zero or several ready tasks are errors naming the count and IDs.


def test_no_ready_task_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, [_item("TB-LAB-001"), _item("TB-LAB-002")])

    _scope_error(root, "0 ready")


def test_two_ready_tasks_are_an_error_naming_both(tmp_path: Path) -> None:
    items = [_item("TB-LAB-001", "ready"), _item("TB-LAB-002", "ready")]
    root = _repo(tmp_path, items)

    _scope_error(root, "2 ready", "TB-LAB-001", "TB-LAB-002")


def test_empty_queue_is_an_error(tmp_path: Path) -> None:
    _scope_error(_repo(tmp_path, []), "0 ready")


# TAC-03: malformed queue, mismatched contract, missing or bad contract.


def test_missing_queue_file_is_an_error(tmp_path: Path) -> None:
    _scope_error(tmp_path, "queue", "not found")


def test_queue_that_is_not_json_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, queue_text="queue:\n  - task_id: TB-LAB-002\n")

    _scope_error(root, "not valid JSON")


def test_queue_that_is_not_utf8_is_an_error(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "tasks" / "queue.yaml").write_bytes(b"\xff\xfe{")

    _scope_error(root, "cannot read")


def test_queue_with_duplicate_keys_is_an_error(tmp_path: Path) -> None:
    text = (
        '{"queue": [{"task_id": "TB-LAB-001", "contract": "tasks/TB-LAB-001.md",'
        ' "status": "ready", "status": "done"}]}'
    )

    _scope_error(_repo(tmp_path, queue_text=text), "duplicate key")


@pytest.mark.parametrize(
    "queue_text",
    ["[]", '"queue"', "{}", '{"queue": {}}', '{"queue": "TB-LAB-002"}'],
)
def test_queue_without_a_queue_list_is_an_error(
    tmp_path: Path, queue_text: str
) -> None:
    _scope_error(_repo(tmp_path, queue_text=queue_text), "queue")


def test_queue_item_that_is_not_an_object_is_an_error(tmp_path: Path) -> None:
    items: List[Any] = [_item("TB-LAB-002", "ready"), "TB-LAB-003"]
    root = _repo(tmp_path, items)

    _scope_error(root, "item 1")


@pytest.mark.parametrize("field", ["task_id", "contract", "status"])
def test_queue_item_missing_a_field_is_an_error(tmp_path: Path, field: str) -> None:
    item = _item("TB-LAB-001")
    del item[field]
    root = _repo(tmp_path, [item, _item("TB-LAB-002", "ready")])

    _scope_error(root, "item 0", field)


@pytest.mark.parametrize("field", ["task_id", "contract", "status"])
def test_queue_item_field_that_is_not_a_string_is_an_error(
    tmp_path: Path, field: str
) -> None:
    item = _item("TB-LAB-002", "ready")
    item[field] = ["TB-LAB-002"]
    root = _repo(tmp_path, [_item("TB-LAB-001"), item])

    _scope_error(root, "item 1", field)


@pytest.mark.parametrize(
    "contract",
    [
        "tasks/TB-LAB-001.md",
        "tasks/../tasks/TB-LAB-002.md",
        "./tasks/TB-LAB-002.md",
        "TB-LAB-002.md",
        "/tmp/TB-LAB-002.md",
    ],
)
def test_ready_contract_must_be_the_tasks_own_file(
    tmp_path: Path, contract: str
) -> None:
    # Abuse case: point the ready task at a wider, older contract.
    items = [_item("TB-LAB-001"), _item("TB-LAB-002", "ready", contract=contract)]
    root = _repo(tmp_path, items)

    _scope_error(root, "TB-LAB-002", "tasks/TB-LAB-002.md")


def test_missing_contract_file_is_a_contract_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, contracts={})

    with pytest.raises(ContractError, match="not found"):
        current_task(root)


def test_bad_front_matter_is_a_contract_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, contracts={"TB-LAB-002": "# no front matter\n"})

    with pytest.raises(ContractError, match="front matter"):
        current_task(root)


def test_contract_whose_task_id_differs_is_a_contract_error(tmp_path: Path) -> None:
    root = _repo(tmp_path, contracts={"TB-LAB-002": _contract_text("TB-LAB-001")})

    with pytest.raises(ContractError, match="does not match"):
        current_task(root)


# TAC-04: check_write decides one path against the current task.


@pytest.mark.parametrize(
    "path",
    [
        "src/task_board/task_scope.py",
        "./src/task_board/task_scope.py",
        "tests/test_task_scope.py",
        "evidence/loop-runs/attempt-1/verifier.out",
    ],
)
def test_check_write_allows_relative_paths_in_scope(tmp_path: Path, path: str) -> None:
    assert check_write(_repo(tmp_path), path) is None


def test_check_write_allows_absolute_path_inside_root(tmp_path: Path) -> None:
    root = _repo(tmp_path)

    assert check_write(root, str(root / "src/task_board/task_scope.py")) is None


def test_check_write_accepts_a_relative_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    monkeypatch.chdir(root)

    assert check_write(Path("."), str(root / "tests/test_x.py")) is None
    assert check_write(Path("."), "tests/test_x.py") is None


def test_check_write_follows_a_symlinked_root(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    _repo(real)
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)

    assert check_write(link, str(real / "tests/test_x.py")) is None
    assert check_write(link, str(link / "tests/test_x.py")) is None


@pytest.mark.parametrize(
    "path",
    [
        "src/task_board/contract.py",
        "src/task_board/",
        "tasks/queue.yaml",
        "tasks/TB-LAB-002.md",
        ".claude/hooks/authority_guard.py",
        "scripts/verify.sh",
        "",
        ".",
        "tests/../tasks/queue.yaml",
        "../outside.py",
        "tests\\..\\tasks\\queue.yaml",
        "tests/*.py",
    ],
)
def test_check_write_rejects_relative_paths_out_of_scope(
    tmp_path: Path, path: str
) -> None:
    reason = check_write(_repo(tmp_path), path)

    assert reason is not None
    assert "TB-LAB-002" in reason
    for allowed in PATHS:
        assert allowed in reason


def test_check_write_rejects_absolute_path_inside_root_out_of_scope(
    tmp_path: Path,
) -> None:
    root = _repo(tmp_path)

    reason = check_write(root, str(root / "tasks/queue.yaml"))

    assert reason is not None
    assert "TB-LAB-002" in reason


@pytest.mark.parametrize(
    "suffix",
    ["", "/", "/tests/../tasks/queue.yaml", "//tests/x.py", "/tests/"],
)
def test_check_write_rejects_unnormalised_absolute_paths(
    tmp_path: Path, suffix: str
) -> None:
    root = _repo(tmp_path)

    assert check_write(root, str(root) + suffix) is not None


def test_check_write_rejects_absolute_path_outside_root(tmp_path: Path) -> None:
    (tmp_path / "repo").mkdir()
    (tmp_path / "repo-other").mkdir()
    root = _repo(tmp_path / "repo")

    for path in ["/etc/passwd", str(tmp_path / "repo-other" / "tests" / "x.py")]:
        reason = check_write(root, path)
        assert reason is not None
        assert "outside" in reason
        assert "TB-LAB-002" in reason


def test_check_write_rejects_when_current_task_fails(tmp_path: Path) -> None:
    root = _repo(tmp_path, [_item("TB-LAB-001"), _item("TB-LAB-002")])

    reason = check_write(root, "tests/test_x.py")

    assert reason is not None
    assert "0 ready" in reason


def test_check_write_rejects_when_contract_is_unreadable(tmp_path: Path) -> None:
    # Abuse case: an unreadable contract must not mean "no limit".
    root = _repo(tmp_path, contracts={"TB-LAB-002": "garbage\n"})

    reason = check_write(root, "tests/test_x.py")

    assert reason is not None
    assert "front matter" in reason


def test_check_write_rejects_when_ready_contract_lacks_abuse_cases(
    tmp_path: Path,
) -> None:
    # TB-LAB-008 TAC-10: a contract without the section fails closed.
    text = _contract_text("TB-LAB-002").split("\n## Abuse cases")[0] + "\n"
    assert "Abuse cases" not in text
    root = _repo(tmp_path, contracts={"TB-LAB-002": text})

    reason = check_write(root, "tests/test_x.py")

    assert reason is not None
    assert "## Abuse cases" in reason


def test_check_write_rejects_when_root_has_no_queue(tmp_path: Path) -> None:
    reason = check_write(tmp_path, "tests/test_x.py")

    assert reason is not None
    assert "not found" in reason


# TAC-05: command line exit codes.


def test_main_check_allowed_returns_0(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)

    assert main(["check", "tests/test_x.py", "--root", str(root)]) == 0
    assert capsys.readouterr().err == ""


def test_main_check_rejected_returns_2_with_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)

    assert main(["check", "tasks/queue.yaml", "--root", str(root)]) == 2
    err = capsys.readouterr().err
    assert "TB-LAB-002" in err
    assert "tasks/queue.yaml" in err


def test_main_check_error_returns_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", "tests/test_x.py", "--root", str(tmp_path)]) == 2
    assert "not found" in capsys.readouterr().err


def test_main_root_defaults_to_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    monkeypatch.chdir(root)

    assert main(["check", "tests/test_x.py"]) == 0
    assert main(["check", "tasks/queue.yaml"]) == 2


def test_main_without_command_exits_2() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main([])
    assert excinfo.value.code == 2


def test_module_runs_as_a_script(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    command = [sys.executable, "-m", "task_board.task_scope", "check"]

    allowed = subprocess.run(
        command + ["tests/test_x.py", "--root", str(root)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    rejected = subprocess.run(
        command + ["tasks/queue.yaml", "--root", str(root)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert allowed.returncode == 0, allowed.stderr
    assert rejected.returncode == 2
    assert "TB-LAB-002" in rejected.stderr


# TAC-06: this repository's queue has exactly one readable ready task.


def test_repo_queue_has_one_ready_task_with_a_readable_contract() -> None:
    queue = json.loads((ROOT / "tasks" / "queue.yaml").read_text(encoding="utf-8"))
    ready = [item for item in queue["queue"] if item["status"] == "ready"]

    assert len(ready) == 1
    contract = current_task(ROOT)
    assert contract.task_id == ready[0]["task_id"]
    assert contract.allowed_paths
