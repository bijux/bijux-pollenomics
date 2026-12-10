"""Private chronology screens require caller-declared field roles."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from bijux_pollenomics_dev.source_completion.rootsi import field_roles
from bijux_pollenomics_dev.source_completion.rootsi.field_roles import (
    build_successor,
    input_identity,
    verify_workbook_witnesses,
    write_successor,
)


def _row(heading: str, owner: str = "one") -> dict[str, str]:
    return {
        "workbook": owner,
        "workbook_age_column": heading,
        "chronology_id": "id",
        "chronology_name": "named",
        "source_age_type": "calendar",
        "raw_equal_0_05": "1",
        "paired": "2",
        "1950_minus_equal_0_05": "0",
    }


def _case() -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, object]]:
    rows = [_row("sample age"), _row("cabbage pollen")]
    register = [
        {
            "workbook": "one",
            "workbook_sha256": "0" * 64,
            "age_disposition": (
                "sample age vs id named [calendar]: raw 1/2; 1950-minus 0/not tested"
                " | cabbage pollen vs id named [calendar]: raw 1/2; 1950-minus 0/not tested"
            ),
            "other": "unchanged",
        },
        {
            "workbook": "two",
            "workbook_sha256": "1" * 64,
            "age_disposition": "historical",
            "other": "retained",
        },
    ]
    roles: dict[str, object] = {
        "schema_version": "rootsi-field-role-decisions.v1",
        "review_reference": "caller-declared example",
        "register_sha256": input_identity(register),
        "screen_sha256": input_identity(rows),
        "decisions": [
            {
                "workbook": "one",
                "heading": "sample age",
                "role": "age",
                "sheet_index": 0,
                "header_row": 0,
                "column_index": 1,
            },
            {
                "workbook": "one",
                "heading": "cabbage pollen",
                "role": "pollen",
                "sheet_index": 0,
                "header_row": 0,
                "column_index": 2,
            },
        ],
    }
    return register, rows, roles


def test_declared_pollen_is_removed_from_consumed_chronology() -> None:
    register, screen, decisions = _case()
    successor, role_rows, receipt = build_successor(register, screen, decisions)
    assert "cabbage" not in successor[0]["age_disposition"]
    assert "sample age" in successor[0]["age_disposition"]
    assert successor[1]["other"] == register[1]["other"]
    assert "not requalified" in successor[1]["age_disposition"].lower()
    assert role_rows[1]["field_role"] == "pollen"
    assert receipt["changed_register_rows"] == 2
    assert register[0]["age_disposition"].count("cabbage") == 1


def test_undeclared_headings_remain_unknown() -> None:
    register, screen, decisions = _case()
    decisions["decisions"] = []
    successor, role_rows, _ = build_successor(register, screen, decisions)
    assert all(row["field_role"] == "unknown" for row in role_rows)
    assert "unknown" in successor[0]["age_disposition"].lower()
    assert "sample age vs" not in successor[0]["age_disposition"]


@pytest.mark.parametrize("declared", [0, 2])
def test_cli_receipt_limits_binding_to_declared_fields(
    declared: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    register, screen, decisions = _case()
    entries = decisions["decisions"]
    assert isinstance(entries, list)
    decisions["decisions"] = entries[:declared]
    monkeypatch.setattr(
        field_roles,
        "_rows",
        lambda path: register if path.name == "register" else screen,
    )
    monkeypatch.setattr(
        field_roles, "_read", lambda path: json.dumps(decisions).encode()
    )
    checked: list[object] = []
    monkeypatch.setattr(
        field_roles,
        "verify_workbook_witnesses",
        lambda root, rows, roles: checked.append(roles),
    )
    receipts: list[dict[str, object]] = []
    monkeypatch.setattr(
        field_roles,
        "write_successor",
        lambda root, output, rows, roles, receipt: receipts.append(receipt),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "field_roles",
            "--repository",
            "repo",
            "--register",
            "register",
            "--chronology-screen",
            "screen",
            "--decisions",
            "decisions",
            "--workbooks",
            "workbooks",
            "--output",
            "output",
        ],
    )
    assert field_roles.main() == 0
    assert checked == [decisions]
    assert (
        receipts[0]["workbook_binding"]
        == "declared_fields_only_exact_bytes_and_columns"
    )
    assert receipts[0]["verified_declared_fields"] == declared


def test_duplicate_or_unrelated_decisions_are_refused() -> None:
    register, screen, decisions = _case()
    entries = decisions["decisions"]
    assert isinstance(entries, list)
    for extra in (
        deepcopy(entries[0]),
        {
            "workbook": "other",
            "heading": "x",
            "role": "age",
            "sheet_index": 0,
            "header_row": 0,
            "column_index": 1,
        },
    ):
        broken = deepcopy(decisions)
        assert isinstance(broken["decisions"], list)
        broken["decisions"].append(extra)
        with pytest.raises(ValueError):
            build_successor(register, screen, broken)


def test_historical_disposition_must_match_input_screen() -> None:
    register, screen, decisions = _case()
    register[0]["age_disposition"] = "manually changed"
    decisions["register_sha256"] = input_identity(register)
    with pytest.raises(ValueError, match="Historical"):
        build_successor(register, screen, decisions)


def test_declared_roles_do_not_follow_changed_sources() -> None:
    register, screen, decisions = _case()
    screen[0]["workbook_age_column"] = "another heading"
    with pytest.raises(ValueError, match="identity"):
        build_successor(register, screen, decisions)


def test_declared_field_requires_pinned_unique_physical_column(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = b"synthetic workbook"
    (tmp_path / "one.xls").write_bytes(payload)
    register = [
        {"workbook": "one.xls", "workbook_sha256": hashlib.sha256(payload).hexdigest()}
    ]
    decision = {
        "workbook": "one.xls",
        "heading": "cabbage pollen",
        "role": "pollen",
        "sheet_index": 0,
        "header_row": 0,
        "column_index": 2,
    }
    rows = [["sample depth (cm)", "sample age", "cabbage pollen"]]

    class Sheet:
        nrows = 1
        ncols = 3

        def cell(self, row: int, column: int) -> SimpleNamespace:
            return SimpleNamespace(value=rows[row][column])

    class Book:
        def sheets(self) -> list[Sheet]:
            return [Sheet()]

        def release_resources(self) -> None:
            pass

    class Parser:
        def open_workbook(self, *, file_contents: bytes, formatting_info: bool) -> Book:
            assert file_contents == payload and formatting_info
            return Book()

    monkeypatch.setattr(field_roles, "parser", lambda: Parser())
    verify_workbook_witnesses(tmp_path, register, {"decisions": [decision]})
    wrong = {**decision, "column_index": 1}
    with pytest.raises(ValueError, match="physical field"):
        verify_workbook_witnesses(tmp_path, register, {"decisions": [wrong]})
    rows[0][1] = "sample depth (cm)"
    with pytest.raises(ValueError, match="ambiguous"):
        verify_workbook_witnesses(tmp_path, register, {"decisions": [decision]})
    (tmp_path / "one.xls").write_bytes(b"different")
    with pytest.raises(ValueError, match="identity"):
        verify_workbook_witnesses(tmp_path, register, {"decisions": [decision]})


def test_output_requires_ignored_absent_artifact_path(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".gitignore").write_text("artifacts/*\n")
    (repo / "artifacts").mkdir()
    register, screen, decisions = _case()
    successor, role_rows, receipt = build_successor(register, screen, decisions)
    with pytest.raises(ValueError):
        write_successor(repo, repo / "public", successor, role_rows, receipt)
    (repo / "artifacts/link").symlink_to(repo, target_is_directory=True)
    with pytest.raises(ValueError):
        write_successor(
            repo, repo / "artifacts/link/private", successor, role_rows, receipt
        )
    dest = repo / "artifacts/private"
    write_successor(repo, dest, successor, role_rows, receipt)
    assert (dest / "dispositions.csv").is_file()
    assert (dest / "field-roles.csv").is_file()
    assert dest.stat().st_mode & 0o077 == 0
    with pytest.raises(ValueError):
        write_successor(repo, dest, successor, role_rows, receipt)
