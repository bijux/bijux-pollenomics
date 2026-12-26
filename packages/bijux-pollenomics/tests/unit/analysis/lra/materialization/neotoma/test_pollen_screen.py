"""Full-source Neotoma prerequisite screen retains refusals and source identity."""

from __future__ import annotations

from collections.abc import Iterator
import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.materialization.models import (
    SourceRow,
    canonical_bytes,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
    _comparable_owned_claim,
    assess_neotoma_pollen_screen,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.series import (
    build_neotoma_candidate_series,
)
from bijux_pollenomics.analysis.lra.materialization.reading import (
    NeotomaEvidence,
    read_neotoma_evidence,
)

from ..support import authorities


@pytest.mark.parametrize("mutation", ["duplicate", "reassigned"])
def test_screen_refuses_duplicate_or_reassigned_source_occurrence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    original_rows = NeotomaEvidence.rows

    def altered_rows(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        for index, source in enumerate(original_rows(self, surface)):
            if surface == "observations" and index == 0 and mutation == "reassigned":
                row = source.payload()
                row["sample_id"] = "neotoma:sample:200"
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )
            else:
                yield source
                if surface == "observations" and index == 0 and mutation == "duplicate":
                    yield source

    monkeypatch.setattr(NeotomaEvidence, "rows", altered_rows)
    with pytest.raises(
        ValueError, match="[Dd]uplicate source observation|identity differs"
    ):
        assess_neotoma_pollen_screen(evidence)


@pytest.mark.parametrize(
    ("field", "changed"),
    [
        ("source_unit", "%"),
        ("unit_family", "percent"),
        ("source_value", 999),
        ("source_element", "stomata"),
        ("source_taxon_id", True),
        ("variable_id", "neotoma:variable:999"),
        ("source_denominator", 100),
    ],
)
def test_screen_refuses_projection_changed_without_native_payload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, changed: object
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    original_rows = NeotomaEvidence.rows

    def altered_rows(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        for index, source in enumerate(original_rows(self, surface)):
            if surface == "observations" and index == 0:
                row = source.payload()
                row[field] = changed
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )
            else:
                yield source

    monkeypatch.setattr(NeotomaEvidence, "rows", altered_rows)
    with pytest.raises(ValueError, match="projection differs"):
        assess_neotoma_pollen_screen(evidence)


def test_chronology_quality_flags_reach_screen_and_bounded_review_without_admission(
    tmp_path: Path,
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    screen = assess_neotoma_pollen_screen(evidence).as_dict()
    sample = next(
        row
        for row in screen["sample_decisions"]
        if row["sample_id"] == "neotoma:sample:100"
    )
    quality = sample["source_quality"]
    assert "source_chronology_model_unavailable" in quality["flags"]
    assert "missing_source_depth" in quality["flags"]
    assert sample["screen_status"] == "necessary_candidate"
    assert sample["reason_codes"] == []
    assert screen["candidate_sample_ids"] == [
        f"neotoma:sample:{i * 100}" for i in range(1, 10)
    ]
    assert (
        screen["source_chronology_quality"]["source_profile"]["eligibility_changed"]
        is False
    )
    series = build_neotoma_candidate_series(evidence, ["neotoma:sample:100"]).as_dict()
    assert (
        "source_chronology_model_unavailable"
        in series["series"][0]["chronology"]["source_quality"]["flags"]
    )
    assert series["lra_accepted_samples"] == 0


def test_screen_covers_every_sample_and_keeps_refusal_only_status(
    tmp_path: Path,
) -> None:
    raw, normalized = authorities(tmp_path)
    result = assess_neotoma_pollen_screen(read_neotoma_evidence(raw, normalized))
    payload = result.as_dict()

    assert payload["source_denominators"]["available_samples"] == 9
    assert payload["source_denominators"]["available_observations"] == 45
    assert payload["screen_denominators"]["count_candidate_observations"] == 18
    assert payload["screen_denominators"]["pollen_count_observations"] == 18
    assert payload["screen_denominators"]["samples_with_count_and_comparable_age"] == 9
    assert payload["screen_denominators"]["necessary_candidate_samples"] == 9
    assert payload["screen_denominators"]["refused_samples"] == 0
    assert len(payload["sample_decisions"]) == 9
    assert len(payload["candidate_sample_ids"]) == 9
    assert all(
        decision["screen_status"] == "necessary_candidate"
        and decision["lra_admission_status"] == "refused"
        and decision["source_locator"]["row_sha256"]
        for decision in payload["sample_decisions"]
    )
    assert payload["lra_accepted_samples"] == 0
    assert payload["executable_request"] is None
    assert hashlib.sha256(result.canonical_json).hexdigest() == result.result_digest
    assert (
        sum(
            country["screen_candidate_samples"]
            for country in payload["country_denominators"].values()
        )
        == 9
    )


def test_context_only_age_refuses_a_pollen_count_sample(tmp_path: Path) -> None:
    raw, normalized = authorities(tmp_path, context_only_sample=100)
    payload = assess_neotoma_pollen_screen(
        read_neotoma_evidence(raw, normalized)
    ).as_dict()

    assert payload["screen_denominators"]["samples_with_count_and_comparable_age"] == 8
    assert payload["screen_denominators"]["necessary_candidate_samples"] == 8
    assert payload["screen_denominators"]["refused_samples"] == 1
    sample = next(
        row
        for row in payload["sample_decisions"]
        if row["sample_id"] == "neotoma:sample:100"
    )
    assert sample["pollen_count_observations"] == 2
    assert sample["owned_comparable_age_claim_ids"] == []
    assert sample["reason_codes"] == ["no_sample_owned_comparable_typed_age"]
    assert sample["sample_id"] not in payload["candidate_sample_ids"]


def test_comparable_claim_requires_owner_type_and_ordered_numeric_bounds() -> None:
    source_claim: dict[str, object] = {
        "comparability_status": "comparable",
        "source_age_type": "Calendar years BP",
        "younger_bp": 100,
        "older_bp": 200,
    }
    claim = {"source_claim": source_claim, "ownership_mismatches": []}
    assert _comparable_owned_claim(claim)
    assert not _comparable_owned_claim({**claim, "ownership_mismatches": ["site_id"]})
    assert not _comparable_owned_claim(
        {**claim, "source_claim": {**source_claim, "source_age_type": None}}
    )
    assert not _comparable_owned_claim(
        {**claim, "source_claim": {**source_claim, "younger_bp": 300}}
    )
    assert not _comparable_owned_claim(
        {**claim, "source_claim": {**source_claim, "older_bp": True}}
    )
