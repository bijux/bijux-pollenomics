"""The local Solsø ledger retains separate source owners and refusals."""

from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.solsoe_local_ledger import build_rows


def sample(sample_id: str, dataset: str) -> dict[str, Any]:
    return {
        "sample_id": sample_id,
        "dataset_id": dataset,
        "collection_unit_id": dataset,
        "source_depth": 10,
    }


def claim(
    sample_id: str, dataset: str, age: int, younger: int, status: str
) -> dict[str, Any]:
    return {
        "subject_id": sample_id,
        "dataset_id": dataset,
        "collection_unit_id": dataset,
        "calibration_status": "calibrated",
        "chronology_claim_id": f"claim-{sample_id}",
        "chronology_id": f"chronology-{dataset}",
        "source_age_value": age,
        "source_age_younger": younger,
        "source_age_older": 100,
        "comparability_status": status,
        "admission_reason": "negative_bp" if status == "refused" else None,
    }


def observation(sample_id: str, dataset: str, name: str, value: int) -> dict[str, Any]:
    return {
        "sample_id": sample_id,
        "dataset_id": dataset,
        "collection_unit_id": dataset,
        "source_element": "pollen",
        "source_element_type": "pollen",
        "source_unit": "NISP",
        "unit_family": "count",
        "detection_status": "reported_value",
        "source_value": value,
        "source_reported_name": name,
    }


def test_rows_keep_core_denominators_and_refused_age_separate() -> None:
    samples = [sample("a", "81"), sample("b", "83"), sample("c", "81")]
    claims = [
        claim("a", "81", 1500, 1400, "comparable"),
        claim("b", "83", 1500, 1400, "comparable"),
        claim("c", "81", 7, -41, "refused"),
    ]
    observations = [
        observation("a", "81", "Alnus", 2),
        observation("a", "81", "Other", 3),
        observation("b", "83", "Betula", 4),
        observation("c", "81", "Alnus", 5),
    ]
    rows = build_rows(
        samples,
        claims,
        observations,
        {"a", "b"},
        {"81": "SOLSOE81", "83": "SOLSOE83"},
        {"a": "claim-a", "b": "claim-b"},
    )
    assert [
        (r["core"], r["reported_pollen_grains"], r["panel_grains"], r["bin_id"])
        for r in rows
    ] == [("SOLSOE81", 5, 2, 3), ("SOLSOE83", 4, 4, 3), ("SOLSOE81", 5, 5, None)]
    assert rows[2]["age_status"] == "refused"
    assert rows[2]["younger_bp"] == -41
    assert rows[2]["age_reason"] == "negative_bp"


def test_cross_core_observation_and_missing_count_refuse() -> None:
    samples = [sample("a", "81")]
    claims = [claim("a", "81", 1500, 1400, "comparable")]
    with pytest.raises(ValueError):
        build_rows(
            samples,
            claims,
            [observation("a", "83", "Alnus", 2)],
            {"a"},
            {"81": "SOLSOE81"},
            {"a": "claim-a"},
        )
    with pytest.raises(ValueError):
        build_rows(samples, claims, [], {"a"}, {"81": "SOLSOE81"}, {"a": "claim-a"})


def test_report_failure_does_not_publish_ledger(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.solsoe_source_lineage import (
        _finish_publication,
    )

    output = tmp_path / "output"
    output.mkdir()
    (output / "report.json").mkdir()
    ledger = tmp_path / "ledger.json"

    def write_ledger() -> None:
        ledger.write_text("incomplete")

    with pytest.raises(OSError):
        _finish_publication(output, {}, write_ledger)
    assert not ledger.exists()


def test_report_and_ledger_destination_collision_is_refused(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.solsoe_source_lineage import publish

    output = tmp_path / "output"
    with pytest.raises(ValueError, match="must be distinct"):
        publish(tmp_path, output, local_ledger=output / "report.json")
    assert not output.exists()
