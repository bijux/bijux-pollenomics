"""Report inventories must not omit inaccessible input or output subtrees."""

import hashlib
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.rebuild_reports import (
    ReproducibleReportError,
    inventory_inputs,
    inventory_reports,
)


def _policy() -> dict[str, object]:
    return {
        "input_paths": ["tree"],
        "allowed_input_symlinks": {},
        "excluded_input_globs": ["**/__pycache__", "**/*.pyc"],
        "volatile_text_rules": [],
    }


@pytest.mark.parametrize("surface", ["inputs", "reports"])
@pytest.mark.parametrize("target", ["root", "nested"])
def test_traversal_failure_refuses_inventory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, surface: str, target: str
) -> None:
    root = tmp_path / "tree"
    denied = root / "inaccessible"
    denied.mkdir(parents=True)
    (root / "visible.txt").write_text("visible", encoding="utf-8")
    (denied / "hidden.txt").write_text("hidden", encoding="utf-8")
    scandir = os.scandir
    failure = PermissionError("injected inaccessible directory")

    def refuse_selected(path: Any) -> Any:
        if Path(os.fsdecode(path)) == (root if target == "root" else denied):
            raise failure
        return scandir(path)

    monkeypatch.setattr(os, "scandir", refuse_selected)
    with pytest.raises(ReproducibleReportError) as caught:
        if surface == "inputs":
            inventory_inputs(tmp_path, _policy())
        else:
            inventory_reports(root, _policy())
    assert caught.value.__cause__ is failure


def test_successful_input_and_report_inventory_preserves_exact_bytes(
    tmp_path: Path,
) -> None:
    root = tmp_path / "tree"
    (root / "nested").mkdir(parents=True)
    (root / "nested" / "record.txt").write_bytes(b"observed\n")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "ignored.pyc").write_bytes(b"ignored")
    policy = _policy()
    inputs = inventory_inputs(tmp_path, policy)
    reports = inventory_reports(root, policy)
    entry = next(row for row in inputs if row.path == "tree/nested/record.txt")
    report = next(row for row in reports if row.path == "nested/record.txt")
    assert entry.size == report.size == len(b"observed\n")
    assert entry.sha256 == report.sha256 == hashlib.sha256(b"observed\n").hexdigest()
    assert entry.canonical_sha256 == report.canonical_sha256 == entry.sha256
    assert not any("__pycache__" in row.path for row in inputs)
    assert any("__pycache__" in row.path for row in reports)


def test_allowlisted_input_symlink_is_still_bound_without_following(
    tmp_path: Path,
) -> None:
    root = tmp_path / "tree"
    root.mkdir()
    (root / "record.txt").write_bytes(b"record")
    (root / "link").symlink_to("record.txt")
    policy = _policy()
    policy["allowed_input_symlinks"] = {"tree/link": "record.txt"}
    entries = inventory_inputs(tmp_path, policy)
    link = next(row for row in entries if row.path == "tree/link")
    assert link.kind == "symlink"
    assert link.symlink_target == "record.txt"
    assert link.sha256 == hashlib.sha256(b"record.txt").hexdigest()
