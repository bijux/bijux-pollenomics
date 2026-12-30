"""Spatial uncertainty reports only supported finite-law identities."""

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.spatial import UnavailableSpatialDraw
from bijux_pollenomics.analysis.lra_validation.spatial.uncertainty.contracts import (
    CONDITIONED_SOURCES,
    UPSTREAM_SOURCES,
)

from .test_uncertainty import CONTEXT, GROUPS, ForwardResult, atom, run


def variant(ppe: tuple[float, float]) -> Any:
    draw = atom("other", Fraction(1, 2), 0.8)
    return replace(
        draw,
        forward=replace(CONTEXT, ppe=ppe, parameter_input_ids=("parameters2",)),
        input_lineage=tuple(sorted((*draw.input_lineage, ("parameters2", ())))),
        admitted_external_ids=(*draw.admitted_external_ids, "parameters2"),
    )


def test_omitted_ppe_rejects_different_represented_values() -> None:
    draws = (atom("first", Fraction(1, 2), 0.8), variant((2.0, 1.0)))
    with pytest.raises(ValidationRefusal, match="Omitted ppe"):
        run(draws, forward_model=lambda *_: pytest.fail("preflight must refuse"))


def test_same_ppe_with_different_bundled_ids_remains_admissible() -> None:
    draws = (atom("first", Fraction(1, 2), 0.8), variant((1.0, 1.0)))
    result = run(draws)
    observation = result["omission_consistency"]
    assert (
        observation["ppe_comparison"] == "no_observed_variation_among_available_atoms"
    )
    assert (
        observation["bundled_parameter_id_comparison"]
        == "observed_variation_among_available_atoms"
    )
    assert [row["status"] for row in result["rows"]] == ["success", "success"]


def test_effective_values_are_bound_without_attributing_upstream_causes() -> None:
    first = atom("first", Fraction(1, 2), 0.8)
    second = replace(
        variant((1.0, 1.0)),
        compositions=atom("other", Fraction(1, 2), 0.6).compositions,
    )
    evidence = run((first, second))["omission_consistency"]
    assert (
        evidence["source_attribution"]
        == "not_established_by_effective_input_comparisons"
    )
    values = evidence["represented_inputs"]
    assert (
        values["training_compositions"]["comparison"]
        == "observed_variation_among_available_atoms"
    )
    assert values["ppe"]["comparison"] == "no_observed_variation_among_available_atoms"
    assert [row["draw_id"] for row in values["ppe"]["per_draw"]] == ["first", "other"]
    assert (
        len({row["represented_value_sha256"] for row in values["ppe"]["per_draw"]}) == 1
    )
    assert (
        len(
            {
                row["represented_value_sha256"]
                for row in values["training_compositions"]["per_draw"]
            }
        )
        == 2
    )


def test_declared_ppe_propagation_retains_each_coupled_value() -> None:
    second = variant((2.0, 1.0))
    second = replace(
        second,
        forward=replace(
            second.forward,
            regional_input_ids=("regional2",),
            regional_deposition=(0.2, 0.1),
        ),
        input_lineage=tuple(
            sorted((*second.input_lineage, ("regional2", ("r1", "r2"))))
        ),
        admitted_external_ids=(*second.admitted_external_ids, "regional2"),
    )
    draws = (atom("first", Fraction(1, 2), 0.8), second)

    def model(
        cover: tuple[float, ...],
        regional: tuple[float, ...],
        _local: Any,
        _land: Any,
        ppe: tuple[float, ...],
    ) -> ForwardResult:
        values = [cover[i] * ppe[i] + regional[i] for i in range(len(ppe))]
        total = sum(values)
        return ForwardResult(tuple(value / total for value in values))

    sources = (
        "local_reconstruction",
        "ppe",
        "regional_reconstruction",
        "training_count",
    )
    result = run(
        draws,
        upstream_sources=sources,
        omitted_sources=tuple(
            sorted((UPSTREAM_SOURCES | CONDITIONED_SOURCES) - set(sources))
        ),
        forward_model=model,
    )
    assert (
        result["omission_consistency"]["ppe_comparison"]
        == "not_assessed_ppe_propagated"
    )
    assert "regional_reconstruction" in result["upstream_declared_sources"]
    assert (
        result["omission_consistency"]["represented_inputs"]["regional_deposition"][
            "comparison"
        ]
        == "observed_variation_among_available_atoms"
    )
    assert [row["status"] for row in result["rows"]] == ["success", "success"]
    assert result["rows"][0]["values"][2:] != result["rows"][1]["values"][2:]
    assert [row["forward_inputs"]["ppe"] for row in result["rows"]] == [
        (1.0, 1.0),
        (2.0, 1.0),
    ]


def test_all_refused_result_keeps_planned_predictor_roster() -> None:
    result = run((atom("failed", Fraction(1), 0),))
    assert result["rows"][0]["status"] == "refused"
    assert (
        result["omission_consistency"]["ppe_comparison"]
        == "no_observed_variation_among_available_atoms"
    )
    assert result["omission_consistency"]["available_atoms"] == 1
    assert result["predictor_group_ids"] == GROUPS
    assert result["schema_version"] == "lra-withheld-spatial-joint-uncertainty.v3"
    assert json.loads(result["canonical_result_json"])["predictor_group_ids"] == list(
        GROUPS
    )
    assert (
        result["result_sha256"]
        == sha256(result["canonical_result_json"].encode()).hexdigest()
    )
    legacy = json.loads(result["canonical_result_json"])
    legacy["schema_version"] = "lra-withheld-spatial-joint-uncertainty.v1"
    legacy.pop("predictor_group_ids")
    legacy.pop("omission_consistency")
    from bijux_pollenomics.analysis.lra_validation.contracts import manifest_sha256

    assert manifest_sha256(legacy) != result["result_sha256"]
    assert result["summary"]["failed_mass"] == {"numerator": 1, "denominator": 1}
    assert result["summary"]["mean"] is None


def test_unavailable_row_refuses_duplicate_nested_mass_key() -> None:
    first = atom("first", Fraction(1), 0.8)
    row = '{"draw_id":"x","bin_id":"old","mass":{"numerator":3,"numerator":1,"denominator":4},"status":"refused","reason_code":"missing_role_in_bin"}'
    with pytest.raises(ValidationRefusal, match="Duplicate JSON key"):
        UnavailableSpatialDraw(
            row,
            "c" * 64,
            "time",
            first.input_ids,
            first.input_lineage,
            first.admitted_external_ids,
        )


def test_unavailable_row_refuses_deep_json() -> None:
    first = atom("first", Fraction(1), 0.8)
    row = '{"nested":' + "[" * 2000 + "0" + "]" * 2000 + "}"
    with pytest.raises(ValidationRefusal):
        UnavailableSpatialDraw(
            row,
            "c" * 64,
            "time",
            first.input_ids,
            first.input_lineage,
            first.admitted_external_ids,
        )
