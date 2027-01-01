"""Exact synthetic joint-feasibility controls for two age sources."""

from dataclasses import replace
from fractions import Fraction as F
from itertools import product

import pytest

from bijux_pollenomics.analysis.chronology.lead210.joint_controls import (
    History,
    JointDesign,
    Observation,
    Source,
    compare_controls,
)


def history(
    *, slope: int = 1, hiatus_depth: F | None = None, hiatus: int = 0, offset: int = 0
) -> History:
    return History(F(0), F(slope), hiatus_depth, F(hiatus), F(offset))


def observation(source: Source, depth: int, age: int) -> Observation:
    return Observation(source.value, source, F(depth), F(age))


def design() -> JointDesign:
    return JointDesign(
        observations=(
            observation(Source.LEAD_210, 1, 1),
            observation(Source.RADIOCARBON, 2, 2),
        ),
        histories=(history(),),
        error_scenarios=((F(0), F(0)),),
        uncertainty_description="Synthetic exact joint residual alternatives; no sampling law",
    )


def test_matching_controls_retain_a_common_witness_and_assumption_ledger() -> None:
    request = design()
    result = compare_controls(request)
    assert result.status == "common_scenario"
    assert result.pairs_checked == result.compatible_pairs == 1
    assert result.witness_history == request.histories[0]
    assert result.witness_errors == request.error_scenarios[0]
    assert result.design == request
    assert result.lead210_feasible and result.radiocarbon_feasible


def test_individually_feasible_controls_can_have_no_common_history() -> None:
    request = replace(
        design(),
        observations=(
            observation(Source.LEAD_210, 1, 1),
            observation(Source.RADIOCARBON, 2, 4),
        ),
        histories=(history(slope=1), history(slope=2)),
    )
    result = compare_controls(request)
    assert result.lead210_feasible and result.radiocarbon_feasible
    assert result.status == "no_common_scenario"
    assert result.pairs_checked == 2 and result.compatible_pairs == 0
    assert result.witness_history is None and result.witness_errors is None


def test_correlated_error_alternatives_cannot_be_mixed_between_sources() -> None:
    request = replace(
        design(),
        observations=(
            observation(Source.LEAD_210, 1, 2),
            observation(Source.RADIOCARBON, 2, 2),
        ),
        error_scenarios=((F(0), F(0)), (F(1), F(1))),
    )
    result = compare_controls(request)
    assert result.lead210_feasible and result.radiocarbon_feasible
    assert result.status == "no_common_scenario"
    assert result.pairs_checked == 2
    assert (F(1), F(0)) not in request.error_scenarios
    # Independent marginal substitution would invent (1, 0), a forbidden pair.
    assert (F(1), F(0)) in set(product((F(0), F(1)), repeat=2))


def test_correlated_uncertainty_can_supply_a_common_witness() -> None:
    request = replace(
        design(),
        observations=(
            observation(Source.LEAD_210, 1, 2),
            observation(Source.RADIOCARBON, 2, 3),
        ),
        error_scenarios=((F(0), F(0)), (F(1), F(1))),
    )
    result = compare_controls(request)
    assert result.status == "common_scenario"
    assert result.witness_errors == (F(1), F(1))


def test_hiatus_and_reservoir_offset_can_be_observationally_equivalent() -> None:
    no_change = history()
    with_hiatus = history(hiatus_depth=F(3, 2), hiatus=2)
    with_offset = history(offset=2)
    request = replace(
        design(),
        observations=(
            observation(Source.LEAD_210, 1, 1),
            observation(Source.RADIOCARBON, 2, 4),
        ),
        histories=(no_change, with_hiatus, with_offset),
    )
    result = compare_controls(request)
    assert result.status == "common_scenario"
    assert result.pairs_checked == 3 and result.compatible_pairs == 2
    assert result.witness_history == with_hiatus
    assert (
        with_hiatus.expected(request.observations[1])
        == with_offset.expected(request.observations[1])
        == 4
    )
    # A control exactly at the declared jump uses its older-side age.
    at_jump = Observation("jump", Source.LEAD_210, F(3, 2), F(7, 2))
    assert with_hiatus.expected(at_jump) == F(7, 2)


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (
            {
                "observations": (observation(Source.LEAD_210, 1, 1),),
                "error_scenarios": ((F(0),),),
            },
            "source_unavailable",
        ),
        ({"histories": ()}, "chronology_family_unavailable"),
        ({"error_scenarios": ()}, "joint_uncertainty_unavailable"),
    ],
)
def test_missing_source_history_or_uncertainty_is_unavailable(change, expected) -> None:
    result = compare_controls(replace(design(), **change))
    assert result.status == expected
    assert result.lead210_feasible is None and result.radiocarbon_feasible is None
    assert result.pairs_checked == 0 and result.witness_history is None


def test_exhaustive_count_and_independent_witness_recalculation() -> None:
    request = replace(
        design(),
        histories=(history(), history(slope=2)),
        error_scenarios=((F(0), F(0)), (F(1), F(1)), (F(-1), F(-1))),
    )
    independent = []
    for model, errors in product(request.histories, request.error_scenarios):
        expectations = (
            model.top_age_bp + model.years_per_cm * request.observations[0].depth_cm,
            model.top_age_bp
            + model.years_per_cm * request.observations[1].depth_cm
            + model.radiocarbon_offset_years,
        )
        if all(
            c.age_bp == mean + error
            for c, mean, error in zip(
                request.observations, expectations, errors, strict=True
            )
        ):
            independent.append((model, errors))
    result = compare_controls(request)
    assert result.pairs_checked == 6
    assert result.compatible_pairs == len(independent)
    assert (result.witness_history, result.witness_errors) in independent


def test_invalid_source_roster_or_physical_history_refuses() -> None:
    with pytest.raises(ValueError, match="distinct"):
        replace(
            design(), observations=(design().observations[0], design().observations[0])
        )
    with pytest.raises(ValueError, match="cover every control"):
        replace(design(), error_scenarios=((F(0),),))
    with pytest.raises(ValueError, match="positive slope"):
        history(slope=0)
    with pytest.raises(ValueError, match="coherent hiatus"):
        history(hiatus=2)
    with pytest.raises(ValueError, match="coherent hiatus"):
        history(hiatus_depth=F(0), hiatus=2)


def test_comparison_report_preserves_exact_assumptions_and_witness() -> None:
    import json

    from bijux_pollenomics.analysis.chronology.lead210.joint_report import (
        build_joint_report,
    )

    request = design()
    report = build_joint_report(request)
    assert json.loads(json.dumps(report)) == report
    assert report["scope"] == "finite_synthetic_only"
    assert report["reference_epoch"] == "1950_CE"
    assumptions = report["assumptions"]
    assert assumptions["source_qualification"] == "not_established"
    assert assumptions["controls"][0] == {
        "control_id": Source.LEAD_210.value,
        "source": Source.LEAD_210.value,
        "depth_cm": "1",
        "observed_age_bp": "1",
    }
    comparison = report["comparison"]
    assert comparison["status"] == "common_scenario"
    assert comparison["witness"]["controls"][1] == {
        "control_id": Source.RADIOCARBON.value,
        "observed_age_bp": "2",
        "expected_age_bp": "2",
        "additive_error_years": "0",
    }


def test_unavailable_source_report_does_not_claim_disjointness() -> None:
    from bijux_pollenomics.analysis.chronology.lead210.joint_report import (
        build_joint_report,
    )

    request = replace(
        design(),
        observations=(observation(Source.LEAD_210, 1, 1),),
        error_scenarios=((F(0),),),
    )
    comparison = build_joint_report(request)["comparison"]
    assert comparison["status"] == "source_unavailable"
    assert comparison["witness"] is None
    assert comparison["lead210_feasible"] is None
