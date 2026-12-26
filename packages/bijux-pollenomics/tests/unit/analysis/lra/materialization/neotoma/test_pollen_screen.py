"""Full-source Neotoma prerequisite screen retains refusals and source identity."""

from __future__ import annotations

from collections.abc import Iterator
import hashlib
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.analysis.lra.materialization.models import (
    SourceRow,
    canonical_bytes,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma import swedish_occurrences
from bijux_pollenomics.analysis.lra.materialization.neotoma.accounting import (
    source_accounting,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
    _comparable_owned_claim,
    assess_neotoma_pollen_screen,
    validate_observation_projection,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.series import (
    build_neotoma_candidate_series,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.swedish_occurrences import (
    swedish_native_occurrences,
)
from bijux_pollenomics.analysis.lra.materialization.reading import (
    NeotomaEvidence,
    read_neotoma_evidence,
)
from bijux_pollenomics.collection.sources.neotoma.production import (
    load_validated_neotoma_raw_archive,
)

from ..support import authorities


def test_unassigned_source_totals_remain_separate_and_exact(tmp_path: Path) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    expected, totals, _ages, _models = swedish_native_occurrences(
        evidence, source_accounting(evidence, None).indexes["samples"]
    )
    assert sum(expected.values()) == 45
    assert totals[("UNASSIGNED", "samples")] == 9
    assert totals[("UNASSIGNED", "observation_rows")] == 45
    assert totals[("UNASSIGNED", "NISP_integer_rows")] == 18
    assert totals[("UNASSIGNED", "NISP_integer_sum")] == 9 * 9007199254740993
    assert totals[("SE", "samples")] == 0


def test_identical_native_occurrences_keep_distinct_ordinals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    rows, snapshot = load_validated_neotoma_raw_archive(raw)
    native = cast(Any, rows[0])["site"]["collectionunit"]["dataset"]["samples"][0]
    native["datum"].append(dict(native["datum"][0]))
    monkeypatch.setattr(
        swedish_occurrences,
        "load_validated_neotoma_raw_archive",
        lambda _root: (rows, snapshot),
    )
    expected, totals, _ages, _models = swedish_native_occurrences(
        evidence, source_accounting(evidence, None).indexes["samples"]
    )
    assert max(expected.values()) == 2
    assert totals[("UNASSIGNED", "observation_rows")] == 46
    row = next(
        source.payload()
        for source in evidence.rows("observations")
        if source.payload()["sample_id"] == "neotoma:sample:100"
        and source.payload()["source_value"] == 0
    )
    seen: set[str] = set()
    validate_observation_projection(row, seen)
    row["observation_id"] = row["observation_id"].rsplit(":", 1)[0] + ":2"
    validate_observation_projection(row, seen)
    assert len(seen) == 2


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
        ("source_element", "stomata"),
        ("source_element_type", "spores"),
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


@pytest.mark.parametrize(
    ("field", "changed", "reason"),
    [
        ("source_unit", "%", "inconsistent_source_projection"),
        ("source_value", 999, "inconsistent_source_projection"),
        ("unit_family", "percent", "inconsistent_unit_family"),
    ],
)
def test_screen_retains_count_projection_refusal_reason(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    changed: object,
    reason: str,
) -> None:
    from bijux_pollenomics.analysis.lra.materialization.counts import assess_count

    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    original_rows = NeotomaEvidence.rows

    def altered_rows(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        altered = False
        for source in original_rows(self, surface):
            row = source.payload()
            if (
                surface == "observations"
                and not altered
                and assess_count(row).reason is None
            ):
                altered = True
                row[field] = changed
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )
            else:
                yield source

    monkeypatch.setattr(NeotomaEvidence, "rows", altered_rows)
    result = assess_neotoma_pollen_screen(evidence).as_dict()
    assert (
        result["screen_denominators"]["count_refusal_reason_occurrences"][reason] == 1
    )
    assert result["screen_denominators"]["count_candidate_observations"] == 17


def test_screen_refuses_missing_native_occurrence_ordinal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    original_rows = NeotomaEvidence.rows

    def altered_rows(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        for index, source in enumerate(original_rows(self, surface)):
            if surface == "observations" and index == 0:
                row = source.payload()
                row["observation_id"] = row["observation_id"].rsplit(":", 1)[0] + ":999"
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )
            else:
                yield source

    monkeypatch.setattr(NeotomaEvidence, "rows", altered_rows)
    with pytest.raises(ValueError, match="ordinals differ"):
        assess_neotoma_pollen_screen(evidence)


def test_screen_refuses_self_consistent_swapped_native_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    original_rows = NeotomaEvidence.rows

    def altered_rows(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        for index, source in enumerate(original_rows(self, surface)):
            row = source.payload()
            if "country_code" in row:
                row["country_code"] = "SE"
            if surface == "observations" and index == 0:
                row["sample_id"] = "neotoma:sample:200"
                row["site_id"] = "neotoma:site:2"
                row["collection_unit_id"] = "neotoma:collection-unit:2"
                row["dataset_id"] = "neotoma:dataset:2"
                _, _, _, checksum, _ = row["observation_id"].split(":")
                row["observation_id"] = f"neotoma:observation:200:{checksum}:999"
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )
            else:
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )

    monkeypatch.setattr(NeotomaEvidence, "rows", altered_rows)
    with pytest.raises(ValueError, match="source observation occurrences differ"):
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


def test_sample_decision_matches_full_screen_and_preserves_refusals(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
        sample_screen_decision,
    )

    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    screen = assess_neotoma_pollen_screen(evidence).as_dict()
    accounting = source_accounting(evidence, None)
    for source in evidence.rows("observations"):
        accounting.observation(source)
    for expected in screen["sample_decisions"]:
        source = accounting.indexes["samples"][expected["sample_id"]]
        decision = sample_screen_decision(
            accounting.sample(source),
            observation_counts={
                "observations": expected["observation_count"],
                "count_candidate_observations": expected[
                    "count_candidate_observations"
                ],
                "pollen_count_observations": expected["pollen_count_observations"],
            },
            source_locator=source.locator(),
            source_owner_status=None,
            require_source_owner=False,
        )
        assert decision == expected
        refused = sample_screen_decision(
            accounting.sample(source),
            observation_counts={},
            source_locator=source.locator(),
            source_owner_status="quarantined",
            require_source_owner=True,
        )
        assert refused["reason_codes"][:2] == [
            "selected_source_owner_not_accepted",
            "no_numeric_count_candidate",
        ]
        assert refused["lra_admission_status"] == "refused"


def test_scoped_quality_matches_complete_units_and_rejects_partial_units(
    tmp_path: Path,
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    full = source_accounting(evidence, None)
    samples = full.indexes["samples"]
    first_id = next(iter(samples))
    unit = samples[first_id].payload()["collection_unit_id"]
    unit_ids = [
        key
        for key, source in samples.items()
        if source.payload()["collection_unit_id"] == unit
    ]
    scoped = source_accounting(evidence, unit_ids, quality_sample_ids=unit_ids)
    assert set(scoped.chronology_quality["sample_flags"]) == set(unit_ids)
    for sample_id in unit_ids:
        assert (
            scoped.sample(samples[sample_id])["chronology"]["source_quality"]
            == full.sample(samples[sample_id])["chronology"]["source_quality"]
        )
    if len(unit_ids) > 1:
        with pytest.raises(ValueError, match="every sample"):
            source_accounting(evidence, unit_ids[:1], quality_sample_ids=unit_ids[:1])
    with pytest.raises(ValueError, match="included in the quality scope"):
        source_accounting(evidence, unit_ids, quality_sample_ids=[])


def test_scoped_quality_refuses_partial_shared_unit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    original_rows = NeotomaEvidence.rows
    first: dict[str, Any] = {}

    def shared_unit(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        for index, source in enumerate(original_rows(self, surface)):
            if surface == "samples" and index == 0:
                first.update(source.payload())
            if surface == "samples" and index == 1:
                row = source.payload()
                row["collection_unit_id"] = first["collection_unit_id"]
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )
            else:
                yield source

    monkeypatch.setattr(NeotomaEvidence, "rows", shared_unit)
    sample_id = next(original_rows(evidence, "samples")).payload()["sample_id"]
    with pytest.raises(ValueError, match="every sample"):
        source_accounting(evidence, [sample_id], quality_sample_ids=[sample_id])
