"""Check SEAD source-key ranges against represented table rosters."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.sead.checked_key_ranges import (
    check_ledger,
    check_table,
)

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
LEDGER = (
    ROOT
    / "data/sead/normalized/acquisitions/sead-full-evidence-39bfff6a-ce80714e/source_key_ledger.json"
)
ACQUISITION = ROOT / "data/sead/raw/acquisitions/sead-full-evidence-39bfff6a-ce80714e"
LEDGER_SHA256 = "b19631362c3e1b8a734157bbbacd417432c2e0c4950056d492ec16a051cfc986"


def _checker(selected: str | None) -> Path:
    if selected is None:
        pytest.skip("Compiled SEAD range checker was not selected")
    return Path(selected)


def _run(
    checker: Path, ranges: list[list[int]], roster: list[int]
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(checker)],
        input=json.dumps(
            {"table": "sites", "ranges": ranges, "roster": roster}
        ).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )


def test_checker_accepts_canonical_and_empty_rosters() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_SEAD_SOURCE_KEY_RANGES_CHECKER"))
    for ranges, roster in (([[1, 2], [4, 4]], [1, 2, 4]), ([], [])):
        result = _run(checker, ranges, roster)
        assert (result.returncode, result.stdout) == (0, b"accepted\n")


def test_checker_refuses_invalid_ranges_and_rosters() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_SEAD_SOURCE_KEY_RANGES_CHECKER"))
    for ranges, roster in (
        ([[0, 1]], [0, 1]),
        ([[1, 2], [3, 3]], [1, 2, 3]),
        ([[1, 3], [3, 4]], [1, 2, 3, 3, 4]),
        ([[4, 2]], []),
        ([[1, 2]], [1, 3]),
        ([[1, 2]], [1, 2, 2]),
    ):
        result = _run(checker, ranges, roster)
        assert (result.returncode, result.stdout) == (1, b"rejected\n")


def test_source_payload_identity_and_key_refusals() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_SEAD_SOURCE_KEY_RANGES_CHECKER"))

    def record(rows: list[dict[str, Any]]) -> tuple[dict[str, Any], bytes]:
        raw = json.dumps({"table": "sites", "rows": rows}).encode()
        return {
            "table": "sites",
            "primary_key": "id",
            "payload": {"sha256": sha256(raw).hexdigest()},
            "key_ranges": [[1, 2]],
            "row_count": 2,
        }, raw

    table, raw = record([{"id": 1}, {"id": 2}])
    assert check_table(table, raw, checker) == 2
    with pytest.raises(ValueError, match="digest"):
        check_table(table, raw + b" ", checker)
    invalid_rows: list[list[dict[str, Any]]] = [
        [{"id": 1}, {"id": 1}],
        [{"id": True}, {"id": 2}],
        [{"id": 1}, {"id": 3}],
    ]
    for rows in invalid_rows:
        changed, raw = record(rows)
        with pytest.raises(ValueError):
            check_table(changed, raw, checker)
    changed = dict(table, table="other")
    with pytest.raises(ValueError, match="identity"):
        check_table(
            changed,
            json.dumps({"table": "sites", "rows": [{"id": 1}, {"id": 2}]}).encode(),
            checker,
        )


def test_retained_acquisition_roster() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_SEAD_SOURCE_KEY_RANGES_CHECKER"))
    result = check_ledger(LEDGER, ACQUISITION, LEDGER_SHA256, checker)
    assert (result["table_count"], result["key_count"], result["range_count"]) == (
        61,
        522270,
        23574,
    )
    with pytest.raises(ValueError, match="ledger digest"):
        check_ledger(LEDGER, ACQUISITION, "0" * 64, checker)


@pytest.mark.parametrize(
    ("ranges", "row_count"),
    [([[True, 1]], 1), ([[1.0, 1]], 1), ([[1, 1]], True), ([[1, 1]], 1.0)],
)
def test_direct_table_check_rejects_numeric_aliases_before_checker(
    monkeypatch: pytest.MonkeyPatch, ranges: object, row_count: object
) -> None:
    raw = json.dumps({"table": "sites", "rows": [{"id": 1}]}).encode()
    table = {
        "table": "sites",
        "primary_key": "id",
        "payload": {"sha256": sha256(raw).hexdigest()},
        "key_ranges": ranges,
        "row_count": row_count,
    }
    launched = False

    def accept(*args: object, **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        nonlocal launched
        launched = True
        return subprocess.CompletedProcess(["unused-checker"], 0, b"accepted\n")

    monkeypatch.setattr(subprocess, "run", accept)
    with pytest.raises(ValueError):
        check_table(table, raw, Path("unused-checker"))
    assert not launched
