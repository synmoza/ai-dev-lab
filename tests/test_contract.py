import json
from pathlib import Path
from typing import Any, Dict, Optional

import pytest

from task_board.contract import (
    Contract,
    ContractError,
    is_allowed,
    load_contract,
    main,
    parse_contract,
)
from task_board.domain import TaskBoardError

ROOT = Path(__file__).resolve().parents[1]


def _front(**overrides: Any) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "task_id": "TB-LAB-042",
        "allowed_paths": ["src/task_board/contract.py", "tests/", "evidence/"],
        "tac": [
            {"id": "TAC-01", "kind": "auto"},
            {"id": "TAC-02", "kind": "manual"},
        ],
    }
    data.update(overrides)
    return data


def _body(*tac_ids: str) -> str:
    lines = ["# Task TB-LAB-042", "", "## Acceptance and Evidence", ""]
    lines += [f"- {tac_id}：something verifiable." for tac_id in tac_ids]
    return "\n".join(lines) + "\n"


def _text(front: Optional[Dict[str, Any]] = None, body: Optional[str] = None) -> str:
    front = _front() if front is None else front
    body = _body("TAC-01", "TAC-02") if body is None else body
    return "---\n" + json.dumps(front, indent=2) + "\n---\n" + body + ABUSE_SECTION


ABUSE_SECTION = "\n## Abuse cases\n\n- 改寫範例合約 → TAC-01。\n"
PLACEHOLDER = "- <maker 或環境的做法> → <擋下它的 TAC>。"


def _raw(body: str) -> str:
    """Contract text whose body is exactly ``body`` (no Abuse cases added)."""

    return (
        "---\n"
        + json.dumps(_front(), indent=2)
        + "\n---\n"
        + _body("TAC-01", "TAC-02")
        + body
    )


def _parse(text: str, task_id: str = "TB-LAB-042") -> Contract:
    return parse_contract(text, task_id)


def _reject(text: str, needle: str) -> None:
    with pytest.raises(ContractError) as excinfo:
        _parse(text)
    assert needle in str(excinfo.value)


# TAC-01: parse a valid front matter.


def test_parse_valid_contract_returns_ids_paths_and_tac_kinds() -> None:
    contract = _parse(_text())

    assert contract.task_id == "TB-LAB-042"
    assert contract.allowed_paths == (
        "src/task_board/contract.py",
        "tests/",
        "evidence/",
    )
    assert [(tac.id, tac.kind) for tac in contract.tac] == [
        ("TAC-01", "auto"),
        ("TAC-02", "manual"),
    ]


def test_parse_accepts_crlf_line_endings() -> None:
    contract = _parse(_text().replace("\n", "\r\n"))

    assert contract.task_id == "TB-LAB-042"


def test_contract_error_is_task_board_error() -> None:
    assert issubclass(ContractError, TaskBoardError)


# TAC-02: reject malformed front matter with a reason.


def test_rejects_missing_front_matter() -> None:
    _reject("# Task TB-LAB-042\n" + _body("TAC-01"), "front matter")


def test_rejects_empty_file() -> None:
    _reject("", "front matter")


def test_rejects_front_matter_without_closing_delimiter() -> None:
    _reject("---\n" + json.dumps(_front()) + "\n" + _body("TAC-01"), "closing")


def test_rejects_invalid_json() -> None:
    _reject('---\n{"task_id": \n---\n' + _body("TAC-01"), "JSON")


def test_rejects_non_object_json() -> None:
    _reject("---\n[1, 2]\n---\n" + _body("TAC-01"), "object")


def test_rejects_duplicate_json_keys() -> None:
    raw = json.dumps(_front())[:-1] + ', "task_id": "TB-LAB-042"}'
    _reject("---\n" + raw + "\n---\n" + _body("TAC-01", "TAC-02"), "duplicate")


@pytest.mark.parametrize("field", ["task_id", "allowed_paths", "tac"])
def test_rejects_missing_field(field: str) -> None:
    front = _front()
    del front[field]
    _reject(_text(front), field)


def test_rejects_unknown_field() -> None:
    _reject(_text(_front(owner="someone")), "owner")


def test_rejects_task_id_that_differs_from_file_name() -> None:
    _reject(_text(_front(task_id="TB-LAB-043")), "TB-LAB-043")


def test_rejects_non_string_task_id() -> None:
    _reject(_text(_front(task_id=42)), "task_id")


@pytest.mark.parametrize("tac_id", ["TAC-1", "TAC-001", "tac-01", "TAC-0A", ""])
def test_rejects_malformed_tac_id(tac_id: str) -> None:
    front = _front(tac=[{"id": tac_id, "kind": "auto"}])
    _reject(_text(front, _body("TAC-01")), "TAC-NN")


def test_rejects_duplicate_tac_id() -> None:
    front = _front(
        tac=[{"id": "TAC-01", "kind": "auto"}, {"id": "TAC-01", "kind": "manual"}]
    )
    _reject(_text(front, _body("TAC-01")), "duplicate")


@pytest.mark.parametrize("kind", ["Auto", "human", "", None])
def test_rejects_unknown_tac_kind(kind: Any) -> None:
    front = _front(tac=[{"id": "TAC-01", "kind": kind}])
    _reject(_text(front, _body("TAC-01")), "kind")


@pytest.mark.parametrize(
    "item",
    [
        {"id": "TAC-01"},
        {"kind": "auto"},
        {"id": "TAC-01", "kind": "auto", "note": "x"},
        "TAC-01",
    ],
)
def test_rejects_malformed_tac_item(item: Any) -> None:
    _reject(_text(_front(tac=[item]), _body("TAC-01")), "tac")


@pytest.mark.parametrize("tac", [[], "TAC-01", None])
def test_rejects_tac_that_is_not_a_non_empty_list(tac: Any) -> None:
    _reject(_text(_front(tac=tac), _body()), "tac")


@pytest.mark.parametrize("paths", [[], "src/", None, [1]])
def test_rejects_allowed_paths_that_are_not_a_list_of_strings(paths: Any) -> None:
    _reject(_text(_front(allowed_paths=paths)), "allowed_paths")


# TAC-03: allowed_paths cannot widen the scope.


@pytest.mark.parametrize(
    "path",
    [
        "/etc/passwd",
        "/",
        "src/../specs/",
        "..",
        "../outside.py",
        "src\\task_board\\cli.py",
        "",
        ".",
        "./",
        "./src/",
        "src/./cli.py",
        "src//cli.py",
        "src/*.py",
        "src/cli?.py",
        "src/[ab].py",
    ],
)
def test_rejects_unsafe_allowed_path(path: str) -> None:
    _reject(_text(_front(allowed_paths=[path])), "allowed_paths")


def test_rejects_duplicate_allowed_path() -> None:
    _reject(_text(_front(allowed_paths=["tests/", "tests/"])), "duplicate")


# TAC-04: is_allowed matches exact files and directory prefixes only.


@pytest.fixture
def contract() -> Contract:
    return _parse(_text())


@pytest.mark.parametrize(
    "path",
    [
        "src/task_board/contract.py",
        "./src/task_board/contract.py",
        "tests/test_contract.py",
        "tests/nested/deep.py",
        "evidence/loop-runs/attempt-1/verifier.out",
    ],
)
def test_is_allowed_accepts_exact_files_and_directory_contents(
    contract: Contract, path: str
) -> None:
    assert is_allowed(contract, path)


@pytest.mark.parametrize(
    "path",
    [
        "src/task_board/contract.pyc",
        "src/task_board/contract.py/x",
        "src/task_board/cli.py",
        "src/task_board/",
        "tests",
        "testsuite/x.py",
        "specs/task-board.md",
        "tests/../specs/task-board.md",
        "src/../tests/x.py",
        "tests/..",
        "/tests/x.py",
        "tests\\x.py",
        "",
        ".",
        "./",
    ],
)
def test_is_allowed_rejects_other_and_unsafe_paths(
    contract: Contract, path: str
) -> None:
    assert not is_allowed(contract, path)


def test_is_allowed_traversal_from_allowed_prefix_is_denied() -> None:
    contract = _parse(_text(_front(allowed_paths=["src/"])))

    assert is_allowed(contract, "src/x")
    assert not is_allowed(contract, "src/../specs/x")


# TAC-05: front matter TAC ids equal body TAC lines.


def test_body_order_does_not_matter() -> None:
    contract = _parse(_text(body=_body("TAC-02", "TAC-01")))

    assert {tac.id for tac in contract.tac} == {"TAC-01", "TAC-02"}


def test_body_tac_line_with_parenthesis_counts() -> None:
    body = "- TAC-01：x\n- TAC-02（human owner 確認）：y\n"

    assert len(_parse(_text(body=body)).tac) == 2


def test_rejects_body_with_extra_tac() -> None:
    _reject(_text(body=_body("TAC-01", "TAC-02", "TAC-03")), "TAC-03")


def test_rejects_body_missing_a_tac() -> None:
    _reject(_text(body=_body("TAC-01")), "TAC-02")


def test_rejects_duplicate_body_tac_line() -> None:
    _reject(_text(body=_body("TAC-01", "TAC-02", "TAC-02")), "duplicate")


def test_body_mentions_that_are_not_items_are_ignored() -> None:
    body = _body("TAC-01", "TAC-02") + "- 濫用案例 → TAC-03\n| TAC-04 | x |\n"

    assert len(_parse(_text(body=body)).tac) == 2


# TAC-06: command line.


def _write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_load_contract_uses_file_name_as_task_id(tmp_path: Path) -> None:
    path = _write(tmp_path, "TB-LAB-042.md", _text())

    assert load_contract(path).task_id == "TB-LAB-042"


def test_load_contract_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ContractError):
        load_contract(tmp_path / "TB-LAB-042.md")


def test_cli_check_valid_contract_exits_zero_with_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(tmp_path, "TB-LAB-042.md", _text())

    assert main(["check", str(path)]) == 0
    captured = capsys.readouterr()
    assert "TB-LAB-042" in captured.out
    assert "2 TAC" in captured.out
    assert captured.err == ""


def test_cli_check_invalid_contract_exits_two_with_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(tmp_path, "TB-LAB-042.md", _text(body=_body("TAC-01")))

    assert main(["check", str(path)]) == 2
    captured = capsys.readouterr()
    assert "TAC-02" in captured.err
    assert captured.out == ""


def test_cli_check_missing_file_exits_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["check", str(tmp_path / "TB-LAB-042.md")]) == 2
    assert "TB-LAB-042.md" in capsys.readouterr().err


def test_cli_check_non_utf8_file_exits_two(tmp_path: Path) -> None:
    path = tmp_path / "TB-LAB-042.md"
    path.write_bytes(b"---\n\xff\xfe\n---\n")

    assert main(["check", str(path)]) == 2


def test_cli_usage_error_exits_two() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main([])
    assert excinfo.value.code == 2


def test_module_entry_point_runs(tmp_path: Path) -> None:
    import os
    import subprocess
    import sys

    path = _write(tmp_path, "TB-LAB-042.md", _text())
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    result = subprocess.run(
        [sys.executable, "-m", "task_board.contract", "check", str(path)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "TB-LAB-042" in result.stdout


# TAC-07: every task contract in the repo passes.


TASK_FILES = sorted((ROOT / "tasks").glob("TB-LAB-*.md"))


def test_repo_has_task_contracts() -> None:
    assert TASK_FILES


@pytest.mark.parametrize("path", TASK_FILES, ids=lambda path: path.name)
def test_repo_task_contract_passes_check(path: Path) -> None:
    contract = load_contract(path)

    assert contract.task_id == path.stem


# TB-LAB-008 TAC-01: the exact "## Abuse cases" heading line is required.


def test_contract_with_abuse_cases_section_passes() -> None:
    contract = _parse(_raw("\n## Abuse cases\n\n- 某個做法 → TAC-01。\n"))

    assert contract.task_id == "TB-LAB-042"


def test_rejects_contract_without_abuse_cases_section() -> None:
    _reject(_raw(""), "missing ## Abuse cases section")


@pytest.mark.parametrize(
    "heading",
    [
        "## Abuse case",
        "## abuse cases",
        "### Abuse cases",
        "## Abuse cases  ",
        " ## Abuse cases",
        "##Abuse cases",
    ],
)
def test_rejects_heading_that_is_not_exact(heading: str) -> None:
    _reject(_raw(f"\n{heading}\n\n- 某個做法 → TAC-01。\n"), "missing ## Abuse cases")


# TB-LAB-008 TAC-02: the section needs at least one real item.


def test_rejects_section_with_only_a_comment_before_next_section() -> None:
    body = "\n## Abuse cases\n\n<!-- 之後再寫 -->\n\n## Authority\n\n- x\n"

    _reject(_raw(body), "no items")


def test_rejects_item_that_only_appears_inside_a_multiline_comment() -> None:
    body = "\n## Abuse cases\n\n<!--\n- x\n-->\n"

    _reject(_raw(body), "no items")


def test_rejects_unclosed_comment() -> None:
    body = "\n## Abuse cases\n\n- x\n<!-- 沒有結束\n"

    _reject(_raw(body), "comment")


def test_rejects_unclosed_comment_even_outside_the_section() -> None:
    body = "\n## Abuse cases\n\n- x\n\n## Authority\n\n<!--\n"

    _reject(_raw(body), "comment")


@pytest.mark.parametrize("line", ["  - x", "- ", "-   ", "-\tx", "-x", "* x"])
def test_rejects_lines_that_are_not_items(line: str) -> None:
    _reject(_raw(f"\n## Abuse cases\n\n{line}\n"), "no items")


def test_rejects_empty_section_at_end_of_file() -> None:
    _reject(_raw("\n## Abuse cases\n"), "no items")


def test_accepts_comment_then_item_then_next_section() -> None:
    body = (
        "\n## Abuse cases\n\n<!-- 說明 -->\n\n- x → TAC-01。\n"
        "\n## Authority\n\n- y\n"
    )

    assert _parse(_raw(body)).task_id == "TB-LAB-042"


def test_accepts_deeper_heading_inside_section() -> None:
    body = "\n## Abuse cases\n\n### note\n\n- x\n"

    assert _parse(_raw(body)).task_id == "TB-LAB-042"


def test_accepts_crlf_abuse_cases_section() -> None:
    body = "\n## Abuse cases\n\n<!--\n說明\n-->\n\n- x\n\n## Authority\n"

    assert _parse(_raw(body).replace("\n", "\r\n")).task_id == "TB-LAB-042"


def test_item_on_the_same_line_after_a_comment_counts() -> None:
    body = "\n## Abuse cases\n\n<!-- a -->\n- x\n<!-- b\n-->\n"

    assert _parse(_raw(body)).task_id == "TB-LAB-042"


# TB-LAB-008 TAC-03: one heading only; a heading inside a comment does not count.


def test_rejects_two_abuse_cases_headings() -> None:
    body = "\n## Abuse cases\n\n- x\n\n## Abuse cases\n\n- y\n"

    _reject(_raw(body), "more than one ## Abuse cases")


def test_heading_only_inside_a_comment_is_missing() -> None:
    body = "\n<!--\n## Abuse cases\n\n- x\n-->\n"

    _reject(_raw(body), "missing ## Abuse cases")


def test_commented_second_heading_is_not_a_duplicate() -> None:
    body = "\n## Abuse cases\n\n- x\n<!-- ## Abuse cases -->\n"

    assert _parse(_raw(body)).task_id == "TB-LAB-042"


# TB-LAB-008 TAC-08: the TEMPLATE placeholder is not an item.


@pytest.mark.parametrize(
    "line",
    [
        PLACEHOLDER,
        PLACEHOLDER + "   ",
        PLACEHOLDER + "\t",
        PLACEHOLDER[:-1],
        PLACEHOLDER[:-1] + " ",
    ],
)
def test_rejects_template_placeholder_as_only_item(line: str) -> None:
    _reject(_raw(f"\n## Abuse cases\n\n{line}\n"), "placeholder")


def test_rejects_template_section_copied_verbatim() -> None:
    body = (
        "\n## Abuse cases\n\n<!--\n必填。\n-->\n\n" + PLACEHOLDER + "\n\n## Authority\n"
    )

    _reject(_raw(body), "placeholder")


def test_placeholder_next_to_a_real_item_passes() -> None:
    body = f"\n## Abuse cases\n\n{PLACEHOLDER}\n- 真正的做法 → TAC-01。\n"

    assert _parse(_raw(body)).task_id == "TB-LAB-042"


def test_cli_check_reports_missing_abuse_cases(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(tmp_path, "TB-LAB-042.md", _raw(""))

    assert main(["check", str(path)]) == 2
    assert "## Abuse cases" in capsys.readouterr().err
