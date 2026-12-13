"""Conditional marked-window screening against retained metadata."""

from dataclasses import replace
from pathlib import Path
import os

import pytest

from bijux_pollenomics.collection.sources.landclim.study_inventory import (
    LandClimStudyInventoryRefusal,
    read_landclim_study_inventory,
)
from bijux_pollenomics.collection.sources.landclim.study_inventory.window_age_support import (
    checked_marked_window_age_support,
)
from bijux_pollenomics.collection.sources.landclim.study_inventory.window_evidence import (
    SequenceWindowEvidence,
    bind_exported_window_evidence,
)


def _checker(value: str | None) -> str:
    if not value:
        pytest.skip("formal marginal-window checker not selected")
    return value


def test_conditional_window_extrema_and_boundary_controls() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_MARGINAL_CHECKER"))
    row = SequenceWindowEvidence(
        "test",
        "source!1",
        3,
        "3",
        (("0-100", "B"), ("100-350", "L")),
        "100",
        "100",
        "1",
    )
    result = checked_marked_window_age_support(
        row, checker, convention="hypothetical-half-open"
    )
    assert result.marked_windows == (("0-100", False), ("100-350", True))
    fractional = replace(row, reported_youngest_bp="99.5", reported_oldest_bp="100.5")
    assert checked_marked_window_age_support(
        fractional, checker, convention="hypothetical-half-open"
    ).marked_windows == (("0-100", True), ("100-350", True))
    for invalid in (None, "bad", "101"):
        outcome = checked_marked_window_age_support(
            replace(row, reported_youngest_bp=invalid),
            checker,
            convention="hypothetical-half-open",
        )
        assert outcome.marked_windows == (("0-100", None), ("100-350", None))
    with pytest.raises(LandClimStudyInventoryRefusal, match="convention"):
        checked_marked_window_age_support(row, checker, convention="source")
    with pytest.raises(LandClimStudyInventoryRefusal, match="duplicate"):
        checked_marked_window_age_support(
            replace(row, window_flags=(("0-100", "B"), ("0-100", "L"))),
            checker,
            convention="hypothetical-half-open",
        )


def test_retained_source_window_age_support() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_MARGINAL_CHECKER"))
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    inventory = read_landclim_study_inventory(
        root / "data/landclim/raw",
        predecessor_receipt=root
        / "data/landclim/provenance/landclim-raw-predecessor.json",
    )
    evidence = bind_exported_window_evidence(
        inventory,
        (
            root / "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
        ).read_bytes(),
    )
    rows = {row.record_id: row for row in evidence.sequences}
    for name, total, marked, oldest, samples in (
        ("EXHU", "8", 16, "6973", "108"),
        ("ROGB", "5", 13, "5835", "45"),
    ):
        row = rows["937075:" + name]
        assert (
            row.reported_total,
            row.marked_window_count,
            row.reported_youngest_bp,
            row.reported_oldest_bp,
            row.reported_sample_count,
        ) == (total, marked, "-60", oldest, samples)
        support = checked_marked_window_age_support(
            row, checker, convention="hypothetical-half-open"
        )
        assert len(support.marked_windows) == marked
        assert all(overlap for _, overlap in support.marked_windows)
