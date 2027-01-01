"""Exact feasible witnesses for synthetic land transition networks."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.land_cover.transitions.cost_flow import Arc, verify


def test_direct_indirect_and_equal_cost_paths() -> None:
    supplies = {"old": Q(1), "middle": Q(0), "new": Q(-1)}
    arcs = (
        Arc("direct", "old", "new", Q(1), Q(2)),
        Arc("first", "old", "middle", Q(1), Q(1)),
        Arc("second", "middle", "new", Q(1), Q(1)),
    )
    potentials = {"old": Q(2), "middle": Q(1), "new": Q(0)}
    penalties = {arc.identity: Q(0) for arc in arcs}
    direct = verify(
        supplies,
        arcs,
        {"direct": Q(1), "first": Q(0), "second": Q(0)},
        potentials,
        penalties,
    )
    indirect = verify(
        supplies,
        arcs,
        {"direct": Q(0), "first": Q(1), "second": Q(1)},
        potentials,
        penalties,
    )
    assert direct.primal == direct.dual == indirect.primal == indirect.dual == 2
    assert direct.optimal and indirect.optimal
    expensive_direct = (Arc("direct", "old", "new", Q(1), Q(3)), *arcs[1:])
    assert verify(
        supplies,
        expensive_direct,
        {"direct": Q(0), "first": Q(1), "second": Q(1)},
        potentials,
        penalties,
    ).optimal
    assert not verify(
        supplies,
        expensive_direct,
        {"direct": Q(1), "first": Q(0), "second": Q(0)},
        potentials,
        penalties,
    ).optimal
    with pytest.raises(ValueError, match="margins"):
        verify(
            supplies,
            arcs,
            {"direct": Q(0), "first": Q(1), "second": Q(0)},
            potentials,
            penalties,
        )


def test_multiple_transport_couplings_and_forced_flows() -> None:
    arcs = tuple(Arc(a + b, a, b, Q(1), Q(0)) for a in ("a", "b") for b in ("c", "d"))
    potentials = {key: Q(0) for key in ("a", "b", "c", "d")}
    penalties = {arc.identity: Q(0) for arc in arcs}
    supplies = {"a": Q(1, 2), "b": Q(1, 2), "c": Q(-1, 2), "d": Q(-1, 2)}
    for t in (Q(0), Q(1, 4), Q(1, 2)):
        flow = {"ac": t, "ad": Q(1, 2) - t, "bc": Q(1, 2) - t, "bd": t}
        assert verify(supplies, arcs, flow, potentials, penalties).optimal
    forced = {"a": Q(1), "b": Q(0), "c": Q(-1, 2), "d": Q(-1, 2)}
    assert verify(
        forced,
        arcs,
        {"ac": Q(1, 2), "ad": Q(1, 2), "bc": Q(0), "bd": Q(0)},
        potentials,
        penalties,
    ).optimal
    with pytest.raises(ValueError):
        verify(
            {"a": Q(1), "b": Q(0), "c": Q(-1, 2), "d": Q(0)},
            arcs,
            {},
            potentials,
            penalties,
        )


def test_dual_infeasibility_and_capacity_penalty() -> None:
    arcs = (Arc("x", "a", "b", Q(1), Q(1)),)
    with pytest.raises(ValueError, match="dual"):
        verify(
            {"a": Q(1), "b": Q(-1)},
            arcs,
            {"x": Q(1)},
            {"a": Q(2), "b": Q(0)},
            {"x": Q(0)},
        )
    result = verify(
        {"a": Q(1), "b": Q(-1)}, arcs, {"x": Q(1)}, {"a": Q(2), "b": Q(0)}, {"x": Q(1)}
    )
    assert result.primal == result.dual == 1


def test_arc_identity_validation() -> None:
    with pytest.raises(ValueError):
        Arc("", "a", "b", Q(1), Q(1))
    with pytest.raises(ValueError):
        Arc("x", "a", "a", Q(1), Q(1))
    with pytest.raises(ValueError):
        Arc("x", "a", "b", Q(-1), Q(1))


def test_exact_optimal_face_bounds_identify_invariant_flows() -> None:
    from bijux_pollenomics.analysis.land_cover.transitions.cost_flow import (
        transport_2x2,
    )

    half = Q(1, 2)
    ambiguous = transport_2x2((half, half), (half, half), (Q(0), Q(0), Q(0), Q(0)))
    assert ambiguous == ((Q(0), half),) * 4
    unique = transport_2x2((half, half), (half, half), (Q(0), Q(1), Q(1), Q(0)))
    assert unique == ((half, half), (Q(0), Q(0)), (Q(0), Q(0)), (half, half))
    reverse = transport_2x2((half, half), (half, half), (Q(1), Q(0), Q(0), Q(1)))
    assert reverse == ((Q(0), Q(0)), (half, half), (half, half), (Q(0), Q(0)))
    assert transport_2x2((Q(1), Q(0)), (half, half), (Q(0), Q(0), Q(0), Q(0))) == (
        (half, half),
        (half, half),
        (Q(0), Q(0)),
        (Q(0), Q(0)),
    )
    with pytest.raises(ValueError, match="equal totals"):
        transport_2x2((Q(1), Q(0)), (half, Q(0)), (Q(0), Q(0), Q(0), Q(0)))
