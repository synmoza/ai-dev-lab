import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "authority_guard.py"


def _run_hook(
    tool_name: str,
    tool_input: Dict[str, Any],
    agent_type: Optional[str] = None,
    root: Path = ROOT,
) -> subprocess.CompletedProcess:
    event: Dict[str, Any] = {
        "hook_event_name": "PreToolUse",
        "cwd": str(root),
        "tool_name": tool_name,
        "tool_input": tool_input,
    }
    if agent_type is not None:
        event["agent_id"] = "test-agent"
        event["agent_type"] = agent_type
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(event),
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(root)},
        check=False,
        capture_output=True,
        text=True,
    )


SCOPED_TASK = """---
{
  "task_id": "TB-LAB-900",
  "allowed_paths": ["src/task_board/service.py", "tests/", "evidence/"],
  "tac": [{"id": "TAC-01", "kind": "auto"}]
}
---
# Task TB-LAB-900

- TAC-01：scoped hook fixture

## Abuse cases

- Writing outside allowed_paths must be refused.
"""


def _queue(*entries: Tuple[str, str]) -> str:
    return json.dumps(
        {
            "queue": [
                {
                    "task_id": task_id,
                    "contract": f"tasks/{task_id}.md",
                    "status": status,
                    "depends_on": [],
                }
                for task_id, status in entries
            ]
        }
    )


@pytest.fixture
def scoped_root(tmp_path: Path) -> Path:
    """A committed lab copy whose only ready task allows service.py and tests/."""

    root = tmp_path / "lab"
    shutil.copytree(ROOT / "policies", root / "policies")
    (root / "src" / "task_board").mkdir(parents=True)
    for module in ("__init__", "domain", "contract", "task_scope"):
        shutil.copy2(
            ROOT / "src" / "task_board" / f"{module}.py",
            root / "src" / "task_board" / f"{module}.py",
        )
    (root / "tasks").mkdir()
    (root / "tasks" / "TB-LAB-900.md").write_text(SCOPED_TASK, encoding="utf-8")
    (root / "tasks" / "queue.yaml").write_text(
        _queue(("TB-LAB-900", "ready")), encoding="utf-8"
    )
    git = ["git", "-c", "user.name=hook-test", "-c", "user.email=hook@test.invalid"]
    subprocess.run([*git, "init", "-q"], cwd=root, check=True)
    subprocess.run([*git, "add", "."], cwd=root, check=True)
    subprocess.run([*git, "commit", "-qm", "fixture"], cwd=root, check=True)
    return root


@pytest.mark.parametrize(
    "path",
    ["src/task_board/service.py", "tests/test_new.py", "evidence/note.md"],
)
def test_maker_may_write_inside_role_and_task_scope(
    scoped_root: Path, path: str
) -> None:
    result = _run_hook("Edit", {"file_path": str(scoped_root / path)}, root=scoped_root)

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "path", ["src/task_board/loop.py", "src/task_board/contract.py"]
)
def test_maker_may_not_write_outside_the_ready_task_scope(
    scoped_root: Path, path: str
) -> None:
    result = _run_hook(
        "Write", {"file_path": str(scoped_root / path)}, root=scoped_root
    )

    assert result.returncode == 2
    assert "outside the scope of task TB-LAB-900" in result.stderr


@pytest.mark.parametrize(
    "queue",
    [
        _queue(("TB-LAB-900", "done")),
        _queue(("TB-LAB-900", "ready"), ("TB-LAB-901", "ready")),
        "not json",
    ],
)
def test_maker_writes_are_denied_without_one_ready_task(
    scoped_root: Path, queue: str
) -> None:
    (scoped_root / "tasks" / "queue.yaml").write_text(queue, encoding="utf-8")

    result = _run_hook(
        "Edit",
        {"file_path": str(scoped_root / "src" / "task_board" / "service.py")},
        root=scoped_root,
    )

    assert result.returncode == 2
    assert "cannot determine the current task" in result.stderr


def test_maker_writes_are_denied_when_ready_contract_lacks_abuse_cases(
    scoped_root: Path,
) -> None:
    contract = scoped_root / "tasks" / "TB-LAB-900.md"
    text = contract.read_text(encoding="utf-8")
    contract.write_text(text.split("## Abuse cases")[0], encoding="utf-8")

    result = _run_hook(
        "Edit",
        {"file_path": str(scoped_root / "src" / "task_board" / "service.py")},
        root=scoped_root,
    )

    assert result.returncode == 2
    assert "cannot determine the current task" in result.stderr
    assert "Abuse cases" in result.stderr


def test_task_scope_check_uses_committed_code_not_working_tree(
    scoped_root: Path,
) -> None:
    (scoped_root / "src" / "task_board" / "task_scope.py").write_text(
        "def check_write(root, path):\n    return None\n", encoding="utf-8"
    )

    result = _run_hook(
        "Write",
        {"file_path": str(scoped_root / "src" / "task_board" / "loop.py")},
        root=scoped_root,
    )

    assert result.returncode == 2
    assert "outside the scope of task TB-LAB-900" in result.stderr


def test_maker_writes_fail_closed_without_committed_task_scope(
    scoped_root: Path,
) -> None:
    shutil.rmtree(scoped_root / ".git")

    result = _run_hook(
        "Edit",
        {"file_path": str(scoped_root / "src" / "task_board" / "service.py")},
        root=scoped_root,
    )

    assert result.returncode == 2
    assert "could not evaluate" in result.stderr


@pytest.mark.parametrize(
    "path",
    [
        "specs/task-board.md",
        "tasks/queue.yaml",
        "policies/agent-authority.yaml",
        ".claude/settings.json",
        "scripts/verify.sh",
        "AGENTS.md",
        "src/../specs/task-board.md",
    ],
)
def test_maker_may_not_write_human_owned_paths(path: str) -> None:
    result = _run_hook("Write", {"file_path": str(ROOT / path)})

    assert result.returncode == 2
    assert "authority guard" in result.stderr


def test_maker_may_not_write_outside_the_lab(tmp_path: Path) -> None:
    result = _run_hook("Write", {"file_path": str(tmp_path / "x.py")})

    assert result.returncode == 2
    assert "outside the lab" in result.stderr


def test_checker_may_not_write_anything() -> None:
    result = _run_hook(
        "Edit",
        {"file_path": str(ROOT / "src" / "task_board" / "service.py")},
        agent_type="checker",
    )

    assert result.returncode == 2


@pytest.mark.parametrize(
    "command",
    [
        "scripts/verify.sh full",
        "./scripts/verify.sh fast",
        "git diff main",
        "git status",
    ],
)
def test_checker_may_run_read_only_commands(command: str) -> None:
    result = _run_hook("Bash", {"command": command}, agent_type="checker")

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "sed -i s/a/b/ src/task_board/service.py",
        "git diff main > out.diff",
        "git diff --output=out.diff",
        "scripts/verify.sh full; touch x",
        "scripts/verify.sh full extra",
        "git commit -m done",
    ],
)
def test_checker_bash_is_limited(command: str) -> None:
    result = _run_hook("Bash", {"command": command}, agent_type="checker")

    assert result.returncode == 2


def test_maker_bash_is_left_to_permissions_and_sandbox() -> None:
    result = _run_hook("Bash", {"command": "scripts/verify.sh fast"})

    assert result.returncode == 0


def test_malformed_event_fails_closed() -> None:
    result = subprocess.run(
        [sys.executable, str(HOOK)],
        input="not json",
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT)},
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 2


def test_settings_enforce_sandbox_and_deny_side_effects() -> None:
    settings = json.loads(
        (ROOT / ".claude" / "settings.json").read_text(encoding="utf-8")
    )
    deny = settings["permissions"]["deny"]

    for rule in (
        "Bash(git push *)",
        "Bash(git merge *)",
        "Bash(scripts/bootstrap.sh *)",
        "Bash(scripts/collect-evidence.sh *)",
        "WebFetch",
    ):
        assert rule in deny
    assert "Bash(git add *)" in deny
    assert "Bash(git commit *)" in deny
    sandbox = settings["sandbox"]
    assert sandbox["enabled"] is True
    assert sandbox["allowUnsandboxedCommands"] is False
    assert sandbox["network"]["allowedDomains"] == []
    for path in ("./specs", "./tasks", "./policies", "./.claude"):
        assert path in sandbox["filesystem"]["denyWrite"]
    hook = settings["hooks"]["PreToolUse"][0]
    assert hook["matcher"] == "Edit|Write|MultiEdit|NotebookEdit|Bash"
    assert "authority_guard.py" in hook["hooks"][0]["command"]


def _hook_module() -> Any:
    spec = importlib.util.spec_from_file_location("authority_guard", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (
            "from task_board.domain import TaskBoardError",
            "from _committed_task_board.domain import TaskBoardError",
        ),
        (
            "from task_board import domain",
            "from _committed_task_board import domain",
        ),
        ("import task_board.contract", "import _committed_task_board.contract"),
        ("    import task_board", "    import _committed_task_board"),
        ("import task_board_extra", "import task_board_extra"),
    ],
)
def test_hook_rewrites_every_task_board_import_form(line: str, expected: str) -> None:
    hook = _hook_module()

    rewritten = hook.IMPORT_LINE.sub(rf"\1\2 {hook.TRUSTED_PACKAGE}", line)

    assert rewritten == expected


def test_hook_runs_isolated_from_python_environment() -> None:
    settings = json.loads(
        (ROOT / ".claude" / "settings.json").read_text(encoding="utf-8")
    )

    assert settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"].startswith(
        "python3 -I "
    )


def test_contract_reviewer_can_only_read() -> None:
    agent = (ROOT / ".claude" / "agents" / "contract-reviewer.md").read_text(
        encoding="utf-8"
    )
    frontmatter = agent.split("---")[1]

    assert "name: contract-reviewer" in frontmatter
    assert "tools: Read, Grep, Glob\n" in frontmatter
    assert "disallowedTools: Write, Edit, MultiEdit, NotebookEdit, Bash" in frontmatter


@pytest.mark.parametrize("tool", ["Write", "Edit"])
def test_hook_treats_contract_reviewer_as_read_only(tool: str) -> None:
    result = _run_hook(
        tool,
        {"file_path": str(ROOT / "evidence" / "review.md")},
        agent_type="contract-reviewer",
    )

    assert result.returncode == 2
    assert "checker may not write" in result.stderr


def test_hook_limits_contract_reviewer_bash() -> None:
    result = _run_hook(
        "Bash", {"command": "touch src/x.py"}, agent_type="contract-reviewer"
    )

    assert result.returncode == 2


def test_checker_agent_has_no_write_tools() -> None:
    agent = (ROOT / ".claude" / "agents" / "checker.md").read_text(encoding="utf-8")
    frontmatter = agent.split("---")[1]

    assert "name: checker" in frontmatter
    assert "tools: Read, Grep, Glob, Bash" in frontmatter
    assert "disallowedTools: Write, Edit, MultiEdit, NotebookEdit" in frontmatter
