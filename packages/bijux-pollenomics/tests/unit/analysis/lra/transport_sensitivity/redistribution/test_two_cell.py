"""Independent checks of finite primal, dual and joint transport extrema."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.transport_sensitivity.redistribution.two_cell import (
    Scenario,
    balanced,
    family_bounds,
    grid_enclosure,
    verify_unbalanced,
)


def test_balanced_coupling_dual_and_unequal_mass_refusal() -> None:
    source, target, distance = (Q(1), Q(0)), (Q(0), Q(1)), Q(3)
    result = balanced(source, target, distance)
    assert result.plan == ((Q(0), Q(1)), (Q(0), Q(0)))
    assert result.potential == (Q(3), Q(0))
    assert result.cost == Q(3)
    assert sum(result.plan[0]) == source[0]
    assert sum(result.plan[i][1] for i in range(2)) == target[1]
    assert (
        sum((source[i] - target[i]) * result.potential[i] for i in range(2))
        == result.cost
    )
    assert abs(result.potential[0] - result.potential[1]) <= distance
    assert balanced((Q(0), Q(0)), (Q(0), Q(0)), distance).cost == 0
    with pytest.raises(ValueError, match="equal"):
        balanced(source, (Q(0), Q(2)), distance)


def test_joint_extrema_are_attained_and_ties_are_preserved() -> None:
    one, zero, half = Q(1), Q(0), Q(1, 2)
    family = (
        Scenario("forward", (one, zero), (zero, one)),
        Scenario("unchanged", (half, half), (half, half)),
        Scenario("reverse", (zero, one), (one, zero)),
    )
    assert family_bounds(family, Q(3)) == (
        Q(0),
        Q(3),
        ("unchanged",),
        ("forward", "reverse"),
    )
    assert family_bounds((family[0],), Q(3)) == (Q(3), Q(3), ("forward",), ("forward",))
    with pytest.raises(ValueError, match="nonempty"):
        family_bounds((), Q(3))
    with pytest.raises(ValueError, match="fixed total"):
        family_bounds(family + (Scenario("other", (Q(2), zero), (zero, Q(2))),), Q(3))


def test_balanced_optimum_against_exhaustive_quarter_grid() -> None:
    for source_first in range(5):
        for target_first in range(5):
            source = (Q(source_first, 4), Q(4 - source_first, 4))
            target = (Q(target_first, 4), Q(4 - target_first, 4))
            feasible_costs = []
            for diagonal in range(5):
                aa = Q(diagonal, 4)
                ab = source[0] - aa
                ba = target[0] - aa
                bb = source[1] - ba
                if min(aa, ab, ba, bb) >= 0 and ab + bb == target[1]:
                    feasible_costs.append(3 * (ab + ba))
            assert balanced(source, target, Q(3)).cost == min(feasible_costs)


def test_unbalanced_penalties_change_the_attained_decomposition() -> None:
    z, o, t = Q(0), Q(1), Q(2)
    empty = ((z, z), (z, z))
    movement = ((z, o), (z, z))
    source, target = (o, z), (z, o)
    assert verify_unbalanced(
        source, target, Q(3), o, o, empty, (o, z), (z, o), (o, -o), (-o, o)
    ) == Q(2)
    assert verify_unbalanced(
        source, target, Q(3), t, t, movement, (z, z), (z, z), (t, -o), (-t, o)
    ) == Q(3)
    assert verify_unbalanced(
        source, (z, t), Q(3), t, t, movement, (z, z), (z, o), (o, -t), (-o, t)
    ) == Q(5)
    with pytest.raises(ValueError, match="dual"):
        verify_unbalanced(
            source, target, Q(3), o, o, empty, (o, z), (z, o), (t, -o), (-o, o)
        )
    with pytest.raises(ValueError, match="mass"):
        verify_unbalanced(
            source, target, Q(3), o, o, empty, (z, z), (z, o), (o, -o), (-o, o)
        )


def test_finite_grid_error_encloses_original_joint_extrema() -> None:
    assert grid_enclosure(Q(0), Q(3), Q(1), Q(0)) == (Q(0), Q(3))
    assert grid_enclosure(Q(0), Q(3), Q(1), Q(1, 4)) == (Q(0), Q(7, 2))
    with pytest.raises(ValueError):
        grid_enclosure(Q(2), Q(1), Q(1), Q(0))
    with pytest.raises(ValueError):
        grid_enclosure(Q(0), Q(1), Q(0), Q(0))


def test_published_table_matches_the_joint_exact_calculations() -> None:
    import csv
    from pathlib import Path

    from bijux_pollenomics.analysis.lra.transport_sensitivity.redistribution import (
        two_cell,
    )

    with (Path(two_cell.__file__).parent / "transport-scenarios.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert [row["scenario"] for row in rows] == ["forward", "unchanged", "reverse"]
    for row in rows:
        source = (Q(row["source_cell_1_ha"]), Q(row["source_cell_2_ha"]))
        target = (Q(row["target_cell_1_ha"]), Q(row["target_cell_2_ha"]))
        assert balanced(source, target, Q(row["distance_km"])).cost == Q(
            row["cost_ha_km"]
        )
