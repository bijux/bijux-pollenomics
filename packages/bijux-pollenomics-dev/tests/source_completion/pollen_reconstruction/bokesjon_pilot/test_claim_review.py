"""Exercise the published claim review on the exact public Bökesjön source."""

from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.claim_review import (
    build_review,
    publish_review,
    verify_review,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.claim_withdrawal import (
    WINDOW,
    _audit,
    _read_source,
    _reassess,
)


@pytest.fixture
def repository() -> Path:
    """Use the same explicit public-source checkout as the native reader tests."""
    location = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if location is None:
        pytest.skip("public Bökesjön source checkout was not selected")
    return Path(location)


@pytest.fixture
def review(repository: Path) -> dict[str, Any]:
    """Build the real review from the repository-owned input."""
    return build_review(repository)


def test_complete_count_and_independent_subset(review: dict[str, Any]) -> None:
    historical = review["historical_result"]
    assert historical["grains"] == 769
    assert historical["sample_ids"] == [552419, 552422, 552421]
    assert historical["taxon_counts"] == {"Betula": 570, "Fraxinus": 94, "Ulmus": 105}
    original = review["current"]
    assert original["original_count"] == "rechecked"
    cases = review["controls"]
    missing = cases["selected_assignment_withdrawn"]
    assert missing["original_count"] == "needs_reassessment"
    assert missing["unresolved_sample_ids"] == [552419]
    assert missing["eligible_sample_rows"] == historical["rows"][1:]
    assert missing["named_subset_grains"] == 478
    assert cases["krageholm_context_withdrawn"] == {"context": {}, **original}
    outside = cases["outside_assignment_withdrawn"]
    assert outside["selected_sample_ids"] == original["selected_sample_ids"]
    assert outside["named_subset_grains"] == 769
    assert outside["unresolved_sample_ids"] == [552418]
    assert outside["original_count"] == "needs_reassessment"


def test_distinguishes_weakening_empty_and_unavailable(review: dict[str, Any]) -> None:
    cases = review["controls"]
    field = "birch_majority_in_at_least_one_eligible_sample"
    assert cases["selected_assignment_withdrawn"][field] == {
        "status": "weakened",
        "supporting_sample_ids": [552422, 552421],
    }
    assert cases["two_assignments_withdrawn"][field] == {
        "status": "weakened",
        "supporting_sample_ids": [552421],
    }
    unresolved = cases["all_selected_assignments_withdrawn"]
    assert unresolved["selection_status"] == "some_eligibility_unresolved"
    assert set(unresolved["unresolved_sample_ids"]) == {552419, 552422, 552421}
    assert unresolved[field] == {
        "status": "no_remaining_support",
        "supporting_sample_ids": [],
    }
    unavailable = cases["shared_chronology_withdrawn"]
    assert unavailable["selection_status"] == "chronology_unavailable"
    assert unavailable["selected_sample_ids"] is None
    assert unavailable["unresolved_sample_ids"] is None
    assert unavailable["named_subset_grains"] is None
    empty = cases["valid_model_empty_selection"]
    assert empty["selection_status"] == "assessed_empty"
    assert empty["selected_sample_ids"] == []
    assert empty["unresolved_sample_ids"] == []
    changed = cases["window_changed"]
    assert changed["selected_sample_ids"] == review["current"]["selected_sample_ids"]
    assert changed["original_count"] == "incomparable_window"
    assert changed[field]["status"] == "incomparable_window"


@pytest.mark.parametrize(
    "omission", (True, False), ids=("owner-omission", "same-total-swap")
)
def test_recheck_requires_the_full_roster_and_selected_cells(
    repository: Path, omission: bool
) -> None:
    raw, _ = _read_source(repository)
    baseline = _audit(raw, WINDOW)
    edited_copy = deepcopy(raw)
    dataset = edited_copy["rows"][0]["site"]["collectionunit"]["dataset"]
    if omission:
        dataset["samples"] = [
            sample for sample in dataset["samples"] if sample["sampleid"] != 552418
        ]
    else:
        sample = next(row for row in dataset["samples"] if row["sampleid"] == 552419)
        for pollen in sample["datum"]:
            if pollen["taxonid"] == 29:
                pollen["value"] += 1
            elif pollen["taxonid"] == 369:
                pollen["value"] -= 1
    control = _reassess(_audit(edited_copy, WINDOW), baseline)
    assert control["selected_sample_ids"] == baseline["selected_sample_ids"]
    assert control["unresolved_sample_ids"] == []
    assert control["named_subset_grains"] == 769
    assert control["original_count"] == "needs_reassessment"


def test_reader_recomputes_opened_products(repository: Path, tmp_path: Path) -> None:
    output = tmp_path / "review"
    publish_review(repository, output)
    verify_review(repository, output)
    markdown = output / "claim-review.md"
    packet = output / "claim-review.json"
    source = json.loads(packet.read_bytes())
    assert source["formal"]["execution"] == "not_run"
    assert "**not run**" in markdown.read_text(encoding="utf-8")
    for value in (
        {"execution": "consumed", "checker_sha256": "0" * 64},
        {"selection_sha256": "0" * 64},
    ):
        changed = {**source, "formal": {**source["formal"], **value}}
        packet.write_text(json.dumps(changed, indent=2, sort_keys=True) + "\n")
        with pytest.raises(
            ValueError, match="differs from the current source and checker"
        ):
            verify_review(repository, output)


def test_refused_build_cannot_be_verified(repository: Path, tmp_path: Path) -> None:
    build = tmp_path / "unavailable-build"
    output = tmp_path / "review"
    publish_review(repository, output, formal_build=build)
    result = json.loads((output / "claim-review.json").read_bytes())
    assert result["formal"]["execution"] == "refused"
    assert "checker_sha256" not in result["formal"]
    with pytest.raises(ValueError, match="differs from the current source and checker"):
        verify_review(repository, output, formal_build=build)


def test_real_consumer_receipt_requires_current_build(
    repository: Path, tmp_path: Path
) -> None:
    location = os.environ.get("BIJUX_BOKESJON_FORMAL_BUILD")
    if location is None:
        pytest.skip("audited Bökesjön formal build was not selected")
    build = Path(location)
    output = tmp_path / "review"
    publish_review(repository, output, formal_build=build)
    verify_review(repository, output, formal_build=build)
    packet = output / "claim-review.json"
    original = json.loads(packet.read_bytes())
    receipt = original["formal"]
    assert receipt["execution"] == "consumed"
    assert len(receipt["checker_sha256"]) == 64
    assert len(receipt["execution_receipt_sha256"]) == 64
    assert (
        "Pollenomics/Commands/Time/AgeWindow.lean" in receipt["checker_source_sha256"]
    )
    with pytest.raises(ValueError, match="differs from the current source and checker"):
        verify_review(repository, output)
    for field in ("checker_sha256", "selection_sha256", "build_receipt_sha256"):
        changed = {**original, "formal": {**receipt, field: "0" * 64}}
        packet.write_text(json.dumps(changed, indent=2, sort_keys=True) + "\n")
        with pytest.raises(
            ValueError, match="differs from the current source and checker"
        ):
            verify_review(repository, output, formal_build=build)
