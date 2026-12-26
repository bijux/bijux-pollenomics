"""Source-qualified first-observed refusal using authenticated Neotoma rows."""

from __future__ import annotations

from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
from typing import cast

import pytest

from bijux_pollenomics_dev.lra_validation.neotoma_first_observed import (
    _reader_snapshot,
    _screen_inventory,
    build_neotoma_first_observed,
)
from bijux_pollenomics_dev.source_completion.propagation.neotoma_exports import (
    EXPECTED_EXPORTS,
    validate_retained_readiness,
)

JsonObject = dict[str, object]
ROOT = next(
    parent
    for parent in Path(__file__).parents
    if (parent / "configs/pytest.ini").is_file()
)


@pytest.fixture(scope="module")
def report() -> JsonObject:
    return build_neotoma_first_observed(ROOT)


def test_native_reader_and_export_identities_are_bound(report: JsonObject) -> None:
    identity = cast(JsonObject, report["source_identity"])
    assert identity["source_family"] == "neotoma"
    assert cast(str, identity["source_snapshot_id"]).startswith("sha256:")
    surfaces = cast(list[JsonObject], identity["verified_native_surfaces"])
    assert {row["surface"] for row in surfaces} == {
        "sites",
        "samples",
        "age_claims",
        "observations",
        "variables",
        "collection_units",
        "datasets",
    }
    assert (
        next(row for row in surfaces if row["surface"] == "observations")[
            "selected_native_rows"
        ]
        == 3103
    )
    assert (
        len(
            cast(
                list[JsonObject],
                next(row for row in surfaces if row["surface"] == "observations")[
                    "verified_parts"
                ],
            )
        )
        == 8
    )


def test_native_site_closure_rejects_an_omitted_export_observation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_read_text = Path.read_text

    def omitted_observation(
        path: Path, encoding: str | None = None, errors: str | None = None
    ) -> str:
        content = original_read_text(path, encoding=encoding, errors=errors)
        if path.name == "neotoma-site-12.pollen-series.json":
            export = json.loads(content)
            export["pollen_observations"]["records"].pop()
            return json.dumps(export)
        return content

    monkeypatch.setattr(Path, "read_text", omitted_observation)
    with pytest.raises(
        ValueError, match="Export/native observation_id identity mismatch"
    ):
        _reader_snapshot(ROOT)


def test_complete_feature_profile_denominators_and_refusals(report: JsonObject) -> None:
    counts = cast(JsonObject, report["denominators"])
    assert {
        key: counts[key]
        for key in (
            "sites",
            "variables",
            "attempts",
            "full_coverage_attempts",
            "refused",
            "events",
            "estimator_invocations",
        )
    } == {
        "sites": 2,
        "variables": 128,
        "attempts": 256,
        "full_coverage_attempts": 14,
        "refused": 256,
        "events": 0,
        "estimator_invocations": 0,
    }
    attempts = cast(list[JsonObject], report["attempts"])
    assert Counter(row["chronology_profile"] for row in attempts) == {
        "native_default": 128,
        "named_calibrated_alternative": 128,
    }
    assert all(row["status"] == "refused" and row["event"] is None for row in attempts)
    assert all(
        "accepted_taxon_mapping_not_available" in cast(list[str], row["blocker_codes"])
        for row in attempts
    )


def test_all_sample_cells_and_literal_native_units_remain_visible(
    report: JsonObject,
) -> None:
    for site in cast(list[JsonObject], report["sites"]):
        universe = cast(list[JsonObject], site["sample_universe"])
        assert len(universe) == site["sample_count"]
        expected = {row["sample_id"] for row in universe}
        inventories = cast(list[JsonObject], site["feature_sample_inventories"])
        assert len(inventories) == site["variable_count"]
        for inventory in inventories:
            rows = cast(list[JsonObject], inventory["rows"])
            assert {row["sample_id"] for row in rows} == expected
            assert len(rows) == len(universe)
            for row in rows:
                observation = row["observation"]
                if observation is None:
                    continue
                o = cast(JsonObject, observation)
                assert cast(float, o["source_value"]) > 0
                assert o["source_unit"] == "NISP" and o["unit_family"] == "count"
                assert o["source_denominator"] is None


def test_both_real_chronology_profiles_keep_missingness_and_overlap(
    report: JsonObject,
) -> None:
    sites = {row["site_id"]: row for row in cast(list[JsonObject], report["sites"])}
    assert sites["neotoma:site:12"]["default_claim_statuses"] == {"context_only": 135}
    assert sites["neotoma:site:12"]["alternative_claim_statuses"] == {
        "comparable": 131,
        "refused": 4,
    }
    assert sites["neotoma:site:3009"]["alternative_claim_statuses"] == {
        "comparable": 28
    }
    attempts = cast(list[JsonObject], report["attempts"])
    full = [row for row in attempts if row["complete_sample_observation_coverage"]]
    assert len(full) == 14
    assert all(
        row["governed_sample_inputs_count"] == 131
        for row in full
        if row["site_id"] == "neotoma:site:12"
        and row["chronology_profile"] == "named_calibrated_alternative"
    )
    assert all(
        row["governed_sample_inputs_count"] == 28
        for row in full
        if row["site_id"] == "neotoma:site:3009"
        and row["chronology_profile"] == "named_calibrated_alternative"
    )
    assert all(
        "selected_chronology_not_comparable" in cast(list[str], row["blocker_codes"])
        for row in full
        if row["chronology_profile"] == "native_default"
    )
    assert all(
        "chronology_order_indeterminate" in cast(list[str], row["blocker_codes"])
        for row in full
        if row["chronology_profile"] == "named_calibrated_alternative"
    )
    default_first = next(
        row
        for row in cast(
            list[JsonObject], sites["neotoma:site:12"]["chronology_claim_ledger"]
        )
        if cast(JsonObject, row["claim"])["is_default_chronology"]
        and cast(JsonObject, row["claim"])["source_age_value"] == 0
    )
    assert (
        cast(JsonObject, default_first["claim"])["comparability_status"]
        == "context_only"
    )
    assert cast(JsonObject, default_first["claim"])["younger_bp"] is None


def test_retained_betula_inventory_rejects_mutated_units_and_foreign_owner() -> None:
    manifest, exports, _ = _reader_snapshot(ROOT)
    export = exports["3009"]
    samples = cast(list[JsonObject], cast(JsonObject, export["samples"])["records"])
    observations = cast(
        list[JsonObject], cast(JsonObject, export["pollen_observations"])["records"]
    )
    variables = cast(
        list[JsonObject], cast(JsonObject, export["source_variables"])["records"]
    )
    claims = cast(
        list[JsonObject], cast(JsonObject, export["chronology_claims"])["records"]
    )
    variable = next(
        row for row in variables if row["variable_id"] == "neotoma:variable:29"
    )
    by_sample: dict[str, list[JsonObject]] = defaultdict(list)
    for claim in claims:
        by_sample[cast(str, claim["subject_id"])].append(claim)

    def screen(rows: list[JsonObject]) -> JsonObject:
        return _screen_inventory(
            "3009",
            variable,
            samples,
            rows,
            by_sample,
            "named_calibrated_alternative",
            cast(str, manifest["source_snapshot_id"]),
        )

    baseline = screen(observations)
    assert baseline["reported_observation_count"] == 28
    assert baseline["governed_sample_inputs_count"] == 28
    assert baseline["complete_sample_observation_coverage"] is True
    duplicated_samples = [*samples, deepcopy(samples[0])]
    duplicate_roster = _screen_inventory(
        "3009",
        variable,
        duplicated_samples,
        observations,
        by_sample,
        "named_calibrated_alternative",
        cast(str, manifest["source_snapshot_id"]),
    )
    assert duplicate_roster["sample_universe_count"] == 29
    assert duplicate_roster["reported_observation_count"] == 28
    assert duplicate_roster["governed_sample_inputs_count"] == 27
    assert duplicate_roster["complete_sample_observation_coverage"] is False
    assert "duplicate_source_sample_identity" in cast(
        list[str], duplicate_roster["blocker_codes"]
    )
    for damage in (
        "percent",
        "fractional_percent",
        "fractional_count",
        "denominator",
        "foreign",
        "deleted",
        "duplicate_first",
        "duplicate_last",
    ):
        altered = deepcopy(observations)
        row = next(
            row for row in altered if row["variable_id"] == variable["variable_id"]
        )
        old_id = row["sample_id"]
        if damage == "foreign":
            row["sample_id"] = "controlled:foreign-sample"
        elif damage == "deleted":
            altered.remove(row)
        elif damage == "fractional_count":
            row["source_value"] = 0.5
        elif damage == "denominator":
            row["source_denominator"] = 100
        elif damage.startswith("duplicate_"):
            duplicate = deepcopy(row)
            duplicate["source_value"] = 9
            altered.insert(
                0 if damage == "duplicate_first" else len(altered), duplicate
            )
        else:
            row["source_unit"] = "percent"
            row["unit_family"] = "percentage"
            row["source_value"] = 0.5 if damage == "fractional_percent" else 5
        actual = screen(altered)
        assert actual["governed_sample_inputs_count"] == 27
        if damage in {"foreign", "deleted"}:
            assert actual["complete_sample_observation_coverage"] is False
            assert actual["reported_observation_count"] == 27
            assert actual["missing_sample_ids"] == [old_id]
            assert actual.get("unmatched_observation_sample_ids", []) == (
                ["controlled:foreign-sample"] if damage == "foreign" else []
            )
        elif damage.startswith("duplicate_"):
            assert "duplicate_feature_sample_observation" in cast(
                list[str], actual["blocker_codes"]
            )
            inventory = cast(list[JsonObject], actual["sample_inventory"])
            changed = next(item for item in inventory if item["sample_id"] == old_id)
            assert changed["observation"] is None
            assert len(cast(list[JsonObject], changed["ambiguous_observations"])) == 2
        elif damage == "fractional_count":
            assert "native_positive_value_invalid" in cast(
                list[str], actual["blocker_codes"]
            )
        elif damage == "denominator":
            assert "unexpected_native_denominator" in cast(
                list[str], actual["blocker_codes"]
            )
            inventory = cast(list[JsonObject], actual["sample_inventory"])
            changed = next(item for item in inventory if item["sample_id"] == old_id)
            assert cast(JsonObject, changed["observation"])["source_denominator"] == 100
        else:
            assert "native_measure_not_count" in cast(
                list[str], actual["blocker_codes"]
            )
            inventory = cast(list[JsonObject], actual["sample_inventory"])
            changed = next(item for item in inventory if item["sample_id"] == old_id)
            assert (
                cast(JsonObject, changed["observation"])["source_value"]
                == row["source_value"]
            )


def test_named_export_custody_preserves_refusals_without_event_promotion(
    report: JsonObject,
) -> None:
    validate_retained_readiness(ROOT, report)
    altered = deepcopy(report)
    affected = next(
        row
        for row in cast(list[JsonObject], altered["attempts"])
        if row.get("missing_sample_ids")
    )
    cast(list[str], affected["missing_sample_ids"]).append("controlled:invented")
    with pytest.raises(ValueError, match="Native readiness science changed"):
        validate_retained_readiness(ROOT, altered)
    identity = cast(JsonObject, report["source_identity"])
    assert identity["export_sha256"] == {
        site: current for site, _historical, current in EXPECTED_EXPORTS
    }
    claims = cast(JsonObject, report["claims"])
    assert claims["real_source_rows_consumed"] is True
    assert claims["alternate_chronology_selected_for_publication"] is False
    assert claims["unreviewed_taxon_concept_promoted"] is False
    assert claims["first_observed_events_admitted"] is False
