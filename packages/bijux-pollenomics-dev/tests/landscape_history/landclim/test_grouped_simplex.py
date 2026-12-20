"""Construct and verify joint bounded-simplex allocations."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.classification import (
    GROUPS,
    TAXA,
    classify_means,
)
from bijux_pollenomics_dev.landscape_history.landclim.grouped_simplex import (
    construct_grouped_cover_witness,
    construct_grouped_witness,
)
from bijux_pollenomics_dev.landscape_history.landclim.simplex_intervals import Interval


def test_open_endpoints_and_shared_total() -> None:
    intervals = {
        "x": Interval(F(0), F(1), True, False),
        "y": Interval(F(0), F(1), True, False),
    }
    groups = {"x": ("x",), "y": ("y",)}
    assert construct_grouped_witness(
        intervals, groups, {"x": F(1, 2), "y": F(1, 2)}, F(1)
    ) == {"x": F(1, 2), "y": F(1, 2)}
    with pytest.raises(ValueError, match="attainable projection"):
        construct_grouped_witness(intervals, groups, {"x": F(0), "y": F(1)}, F(1))
    with pytest.raises(ValueError, match="attainable projection"):
        construct_grouped_witness(intervals, groups, {"x": F(1), "y": F(0)}, F(1))


def test_empty_full_groups_and_nonpartition_refusal() -> None:
    intervals = {"a": Interval(F(1, 4), F(3, 4)), "b": Interval(F(1, 4), F(3, 4))}
    result = construct_grouped_witness(
        intervals, {"empty": (), "all": ("a", "b")}, {"empty": F(0), "all": F(1)}, F(1)
    )
    assert result == {"a": F(1, 2), "b": F(1, 2)}
    with pytest.raises(ValueError, match="member identities"):
        construct_grouped_witness(intervals, {"all": "ab"}, {"all": F(1)}, F(1))
    with pytest.raises(ValueError, match="partition"):
        construct_grouped_witness(
            intervals,
            {"left": ("a",), "right": ("a", "b")},
            {"left": F(1, 2), "right": F(1, 2)},
            F(1),
        )
    with pytest.raises(ValueError, match="sum"):
        construct_grouped_witness(
            intervals,
            {"left": ("a",), "right": ("b",)},
            {"left": F(1, 4), "right": F(1, 4)},
            F(1),
        )
    with pytest.raises(ValueError, match="infeasible"):
        construct_grouped_witness(
            {"a": Interval(F(0), F(1, 4))}, {"all": ("a",)}, {"all": F(1)}, F(1)
        )


def test_real_grouped_cover_classifier_receives_one_joint_witness() -> None:
    intervals = {taxon: Interval(F(0), F(0)) for taxon in TAXA}
    intervals[GROUPS["conifers"][0]] = Interval(F(50), F(50))
    intervals["Calluna.vulgaris"] = Interval(F(10), F(10))
    intervals["Cerealia.t"] = Interval(F(10), F(10))
    intervals["Poaceae"] = Interval(F(10), F(30), False, False)
    intervals["Artemisia"] = Interval(F(0), F(20), False, False)
    targets = {
        "conifers": F(50),
        "broadleaved_trees": F(0),
        "shrubs_heath": F(10),
        "non_cereal_herbs": F(30),
        "cereals": F(10),
    }
    witness = construct_grouped_cover_witness(intervals, targets, F(100))
    assert witness["Poaceae"] == 20 and witness["Artemisia"] == 10
    assert sum(witness.values(), F()) == 100
    projected = classify_means(
        {
            **{key: float(value) for key, value in witness.items()},
            "OL": 50.0,
            "AL": 10.0,
        }
    )
    for group, expected in targets.items():
        assert projected[group] == float(expected)


def test_compiled_grouped_witness_binds_exact_cells() -> None:
    """The checker consumes the supplied rational witness and rejects tampering."""
    import copy
    import json
    import os
    import subprocess

    from bijux_pollenomics_dev.landscape_history.landclim.grouped_simplex import (
        grouped_witness_certificate,
    )

    checker = os.environ.get("BIJUX_LRA_GROUPED_SIMPLEX_CHECKER")
    if not checker:
        pytest.skip("Compiled grouped-simplex checker not supplied")
    intervals = {
        "x": Interval(F(0), F(1), True, False),
        "y": Interval(F(0), F(1), True, False),
    }
    groups = {"empty": (), "both": ("x", "y")}
    targets = {"empty": F(0), "both": F(1)}
    witness = {"x": F(1, 3), "y": F(2, 3)}
    request = grouped_witness_certificate(intervals, groups, targets, F(1), witness)

    def check(value: dict[str, object]) -> bool:
        result = subprocess.run(
            [checker],
            input=json.dumps(value),
            text=True,
            capture_output=True,
            check=False,
        )
        assert (result.returncode, result.stdout.strip()) in (
            (0, "accepted"),
            (1, "rejected"),
        ), result.stderr
        return result.returncode == 0

    assert check(request)
    # The values still sum to one, but the upper-open endpoint is unattained.
    open_vertex = grouped_witness_certificate(
        intervals, groups, targets, F(1), {"x": F(0), "y": F(1)}
    )
    assert not check(open_vertex)
    actual_intervals = {taxon: Interval(F(0), F(0)) for taxon in TAXA}
    actual_intervals[GROUPS["conifers"][0]] = Interval(F(50), F(50))
    actual_intervals["Calluna.vulgaris"] = Interval(F(10), F(10))
    actual_intervals["Cerealia.t"] = Interval(F(10), F(10))
    actual_intervals["Poaceae"] = Interval(F(10), F(30), False, False)
    actual_intervals["Artemisia"] = Interval(F(0), F(20), False, False)
    actual_targets = {
        "conifers": F(50),
        "broadleaved_trees": F(0),
        "shrubs_heath": F(10),
        "non_cereal_herbs": F(30),
        "cereals": F(10),
    }
    actual = construct_grouped_cover_witness(actual_intervals, actual_targets, F(100))
    assert check(
        grouped_witness_certificate(
            actual_intervals, GROUPS, actual_targets, F(100), actual
        )
    )
    changed = copy.deepcopy(request)
    changed["witnesses"][1]["cells"][0]["value"] += 1  # type: ignore[index]
    assert not check(changed)
    changed = copy.deepcopy(request)
    changed["groups"][1]["bounds"][0]["upperClosed"] = True  # type: ignore[index]
    assert not check(changed)
    changed = copy.deepcopy(request)
    changed["axis"] = [0, 0]
    assert not check(changed)
    changed = copy.deepcopy(request)
    changed["groups"][1]["groupKey"] = 0  # type: ignore[index]
    assert not check(changed)
    changed = copy.deepcopy(request)
    changed["total"] = 2
    assert not check(changed)
