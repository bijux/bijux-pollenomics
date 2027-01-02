"""Exact finite basin-exclusion controls, not Swedish estimates."""

from dataclasses import replace
from fractions import Fraction as Q
from importlib.resources import files
from xml.etree import ElementTree

import pytest

from bijux_pollenomics.analysis.uncertainty.regional.basin_exclusion.checker import (
    check,
)
from bijux_pollenomics.analysis.uncertainty.regional.basin_exclusion.example import (
    synthetic_csv,
    synthetic_inputs,
    synthetic_svg,
)
from bijux_pollenomics.analysis.uncertainty.regional.basin_exclusion.model import (
    assess,
)
from bijux_pollenomics.analysis.uncertainty.regional.basin_exclusion.weighted_mean import (
    WeightedRecord,
    delete_basin,
)


def test_complete_one_basin_universe_and_sign_reversal() -> None:
    observations, states = synthetic_inputs()
    certificate = assess(observations, states, 1)
    assert check(observations, states, certificate)
    assert (
        certificate.status,
        certificate.subset_count,
        certificate.candidate_pairs,
    ) == ("bounded", 4, 8)
    assert (
        certificate.minimum,
        certificate.witness_excluded,
        certificate.witness_state,
    ) == (Q(-1, 5), ("A",), "decrease")
    rows = {row.excluded: row for row in certificate.results}
    assert rows[()].minimum == Q(1, 5)
    assert rows[("A",)].compatible == ("decrease", "increase")
    assert rows[("B",)].minimum == rows[("C",)].minimum == Q(1, 5)
    # Both A records belong to one physical owner and are excluded together.
    assert len([row for row in observations if row.basin == "A"]) == 2


def test_k_bound_empty_evidence_and_model_conflict() -> None:
    observations, states = synthetic_inputs()
    zero = assess(observations, states, 0)
    assert check(observations, states, zero) and zero.minimum == Q(1, 5)
    two = assess(observations, states, 2)
    assert (
        check(observations, states, two)
        and two.subset_count == 7
        and two.minimum == Q(-1, 5)
    )
    all_removed = assess(observations, states, 3)
    assert check(observations, states, all_removed)
    assert all_removed.status == "unresolved" and all_removed.minimum is None
    assert all_removed.results[-1].status == "no_retained_evidence"
    beyond = assess(observations, states, 10)
    assert check(observations, states, beyond)
    assert beyond.status == "unresolved" and beyond.subset_count == 8
    contradictory = (
        replace(observations[0], lower=Q(1, 3), upper=Q(2, 3)),
        *observations[1:],
    )
    conflict = assess(contradictory, states, 0)
    assert check(contradictory, states, conflict)
    assert conflict.status == "conflict" and conflict.minimum is None


def test_robust_positive_and_shared_systematic_counterexample() -> None:
    observations, states = synthetic_inputs()
    robust = assess(observations, states[:1], 2)
    assert check(observations, states[:1], robust) and robust.minimum == Q(1, 5)
    # A shared systematic alternative fits all source records; omitting one
    # basin cannot be treated as removing this common model uncertainty.
    shared = replace(
        states[0],
        identity="shared-shift",
        before=Q(3, 5),
        after=Q(2, 5),
        target_cells=states[1].target_cells,
    )
    result = assess(observations, (states[0], shared), 1)
    assert check(observations, (states[0], shared), result)
    assert result.results[0].minimum == Q(-1, 5)
    assert result.minimum == Q(-1, 5)


def test_rejects_altered_certificate_and_incomplete_joint_states() -> None:
    observations, states = synthetic_inputs()
    result = assess(observations, states, 1)
    assert not check(observations, states, replace(result, subset_count=3))
    assert not check(observations, states, replace(result, candidate_pairs=True))
    assert not check(observations, states, replace(result, minimum=Q(1, 5)))
    assert not check(observations, states, replace(result, results=result.results[:-1]))
    altered = replace(result.results[1], compatible=("increase",))
    assert not check(
        observations,
        states,
        replace(result, results=(result.results[0], altered, *result.results[2:])),
    )
    with pytest.raises(ValueError, match="complete observation axis"):
        assess(
            observations,
            (replace(states[0], predictions=states[0].predictions[:-1]),),
            1,
        )
    with pytest.raises(ValueError, match="fixed target support"):
        assess(
            observations,
            (states[0], replace(states[1], target_cells=states[1].target_cells[:1])),
            1,
        )
    with pytest.raises(ValueError, match="target means"):
        assess(observations, (replace(states[0], after=Q(1)),), 0)
    with pytest.raises(ValueError, match="distinct"):
        assess((observations[0], observations[0]), states, 0)
    # An observed exact zero is a constraint; absent bounds are not zero.
    assert observations[0].lower == observations[0].upper == Q(0)
    with pytest.raises(ValueError, match="source observation"):
        assess((replace(observations[0], lower=None), *observations[1:]), states, 0)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="nonnegative k"):
        assess(observations, states, True)


def test_basin_weighted_deletion_influence_and_sharp_envelope() -> None:
    records = (
        WeightedRecord("a1", "A", Q(1), Q(1)),
        WeightedRecord("a2", "A", Q(1), Q(1)),
        WeightedRecord("b", "B", Q(3), Q(0)),
    )
    result = delete_basin(records, "A")
    assert (result.full_mean, result.remaining_mean, result.influence) == (
        Q(2, 5),
        Q(0),
        Q(-2, 5),
    )
    assert (
        result.absolute_bound == result.removed_weight / result.total_weight == Q(2, 5)
    )
    assert abs(result.influence) == result.absolute_bound
    reversed_values = tuple(replace(row, value=1 - row.value) for row in records)
    reverse = delete_basin(reversed_values, "A")
    assert reverse.influence == Q(2, 5) and reverse.absolute_bound == Q(2, 5)
    with pytest.raises(ValueError, match="remaining"):
        delete_basin(records[:2], "A")
    with pytest.raises(ValueError, match="distinct"):
        delete_basin((records[0], records[0], records[2]), "A")
    with pytest.raises(ValueError, match="unit values"):
        delete_basin((replace(records[0], value=Q(3, 2)), *records[1:]), "A")


def test_checked_synthetic_artifacts_are_reproducible() -> None:
    package = files("bijux_pollenomics.analysis.uncertainty.regional.basin_exclusion")
    table, figure = synthetic_csv(), synthetic_svg()
    assert (
        package.joinpath("synthetic-exclusions.csv").read_text(encoding="utf-8")
        == table
    )
    assert (
        package.joinpath("synthetic-exclusions.svg").read_text(encoding="utf-8")
        == figure
    )
    assert ElementTree.fromstring(figure).tag.endswith("svg")
    assert "not Swedish estimates" in figure
    assert "A,2,2,2,1,supported,decrease;increase,-1/5,decrease" in table
