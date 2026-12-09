"""Literal parameter-name leads cannot silently become LRA taxon decisions."""

from __future__ import annotations

from copy import deepcopy
import csv
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.neotoma_parameter_candidates import (
    PARAMETERS,
    PRIORITY,
    derive,
)

REPOSITORY = Path(__file__).resolve().parents[4]


def _inputs() -> tuple[list[dict[str, str]], dict[str, Any]]:
    with (REPOSITORY / PARAMETERS).open(encoding="utf-8-sig", newline="") as handle:
        parameters = list(csv.DictReader(handle))
    priority = json.loads((REPOSITORY / PRIORITY).read_text(encoding="utf-8"))
    return parameters, priority


def test_exact_parameter_names_keep_source_units_and_review_gate() -> None:
    report = derive(*_inputs())
    assert report["parameter_row_count"] == 31
    assert report["exact_name_parameter_count"] == 20
    assert report["exact_name_concept_count"] == 23
    assert report["lra_accepted_samples"] == 0
    assert report["scientific_admission_allowed"] is False
    report_rows = report["rows"]
    assert isinstance(report_rows, list)
    assert all(isinstance(row, dict) for row in report_rows)
    rows = {row["parameter_source_name"]: row for row in report_rows}
    for name in ("Betula", "Tilia", "Ulmus"):
        assert {source["source_unit"] for source in rows[name]["source_concepts"]} == {
            "NISP",
            "NISP digitized",
        }
    assert rows["Cerealia-t"]["literal_name_match_status"] == "no_exact_source_name"


def test_changed_concept_review_status_requires_new_decision() -> None:
    parameters, priority = _inputs()
    changed = deepcopy(priority)
    changed_rows = changed["rows"]
    assert isinstance(changed_rows, list)
    first_row = changed_rows[0]
    assert isinstance(first_row, dict)
    first_row["review_state"] = "accepted"
    with pytest.raises(ValueError, match="review state changed"):
        derive(parameters, changed)


def test_publisher_reports_the_bytes_used_when_source_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import shutil

    from bijux_pollenomics_dev.source_completion import (
        neotoma_parameter_candidates as owner,
    )

    for path in (owner.PARAMETERS, owner.PRIORITY):
        destination = tmp_path / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPOSITORY / path, destination)
    parameter_path = tmp_path / owner.PARAMETERS
    original = parameter_path.read_bytes()
    derive_original = owner.derive

    def replace_after_parse(
        parameters: list[dict[str, str]], priority: dict[str, Any]
    ) -> dict[str, object]:
        parameter_path.write_bytes(original + b"\n")
        return derive_original(parameters, priority)

    monkeypatch.setattr(owner, "derive", replace_after_parse)
    report = owner.publish(tmp_path, tmp_path / "output")
    assert (
        cast(list[dict[str, object]], report["inputs"])[0]["sha256"]
        == hashlib.sha256(original).hexdigest()
    )


def test_publisher_replays_governed_candidate_ledger(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.neotoma_parameter_candidates import (
        publish,
    )

    publish(REPOSITORY, tmp_path)
    governed = (
        REPOSITORY
        / "docs/report/source-relations/neotoma/parameter-candidates/report.json"
    )
    assert (tmp_path / "report.json").read_bytes() == governed.read_bytes()


def test_capture_enforces_exact_size_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.source_completion import (
        parameter_source_capture as owner,
    )

    monkeypatch.setattr(owner, "_MAX_INPUT_BYTES", 4)
    source = tmp_path / "input.txt"
    source.write_bytes(b"1234")
    payload, identity = owner.capture(tmp_path, Path("input.txt"))
    assert payload == b"1234"
    assert identity["bytes"] == 4
    source.write_bytes(b"12345")
    with pytest.raises(ValueError):
        owner.capture(tmp_path, Path("input.txt"))
