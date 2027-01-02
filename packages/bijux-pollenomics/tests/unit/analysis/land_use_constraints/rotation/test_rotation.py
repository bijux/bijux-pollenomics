"""Exact controls for synthetic hidden and hybrid land-use histories."""

from fractions import Fraction as F
from itertools import combinations, product
import json

import pytest

from bijux_pollenomics.analysis.land_use_constraints.rotation.certificate import (
    encode,
    verify,
)
from bijux_pollenomics.analysis.land_use_constraints.rotation.checker import check
from bijux_pollenomics.analysis.land_use_constraints.rotation.control import report
from bijux_pollenomics.analysis.land_use_constraints.rotation.hidden import (
    HiddenModel,
    identify,
    summarize,
)
from bijux_pollenomics.analysis.land_use_constraints.rotation.hybrid import (
    RotationFrame,
    outer_count_status,
    reachable,
)
from bijux_pollenomics.analysis.land_use_constraints.soil_rotation import (
    Cell,
    feasible_plans,
)

ZERO, ONE, HALF = F(0), F(1), F(1, 2)


def test_full_aggregate_law_hides_occupancy_and_transition() -> None:
    permanent = HiddenModel(
        ("C", "F"), (ONE, ZERO), ((ONE, ZERO), (ZERO, ONE)), (HALF, HALF)
    )
    alternating = HiddenModel(
        ("C", "F"), (ONE, ZERO), ((ZERO, ONE), (ONE, ZERO)), (HALF, HALF)
    )
    p = summarize(permanent, 2)
    a = summarize(alternating, 2)
    assert p.aggregate_law == a.aggregate_law == (F(1, 4), HALF, F(1, 4))
    assert p.occupancy == (F(2), ZERO)
    assert a.occupancy == (ONE, ONE)
    assert p.transitions != a.transitions
    group = identify((permanent, alternating), 2)
    assert len(group) == 1
    assert group[0].candidates == (0, 1)
    assert not group[0].occupancy_identified
    assert not group[0].transition_counts_identified
    assert not group[0].transition_matrix_identified
    first_year = identify((permanent, alternating), 1)[0]
    assert first_year.transition_counts_identified
    assert not first_year.transition_matrix_identified


def test_label_symmetry_and_observation_that_identifies_the_finite_pair() -> None:
    common = ("C", "F")
    permanent = HiddenModel(
        common, (ONE, ZERO), ((ONE, ZERO), (ZERO, ONE)), (ONE, ZERO)
    )
    alternating = HiddenModel(
        common, (ONE, ZERO), ((ZERO, ONE), (ONE, ZERO)), (ONE, ZERO)
    )
    swapped = HiddenModel(
        ("F", "C"), (ZERO, ONE), ((ONE, ZERO), (ZERO, ONE)), (ZERO, ONE)
    )
    assert summarize(permanent, 2).aggregate_law == (ZERO, ZERO, ONE)
    assert summarize(alternating, 2).aggregate_law == (ZERO, ONE, ZERO)
    assert all(
        g.occupancy_identified
        and g.transition_counts_identified
        and g.transition_matrix_identified
        for g in identify((permanent, alternating), 2)
    )
    assert summarize(swapped, 2).aggregate_law == summarize(permanent, 2).aggregate_law
    assert summarize(swapped, 2).occupancy == (ZERO, F(2))
    with pytest.raises(ValueError, match="identical labelled"):
        identify((permanent, swapped), 2)


def test_exact_hybrid_histories_and_independent_checker() -> None:
    frame = RotationFrame((1, 2, 3, 4), (("C", "F", "A"),) * 4, 2, 2)
    histories = reachable(frame)
    check(frame, histories)
    for modes in (("C", "C", "A", "A"), ("C", "F", "C", "F")):
        assert any(h.modes == modes for h in histories)
    with pytest.raises(ValueError, match="does not exactly match"):
        check(frame, histories[:-1])
    with pytest.raises(ValueError, match="does not exactly match"):
        check(frame, histories + histories[:1])


def test_empty_certificate_and_inconclusive_outer_approximation() -> None:
    frame = RotationFrame((1, 2, 3, 4), (("C",),) * 4, 4, 4)
    assert outer_count_status(frame) == "unresolved"
    assert reachable(frame) == ()
    check(frame, ())
    feasible = RotationFrame((1, 2, 3, 4), (("C",), ("F",), ("C",), ("F",)), 2, 2)
    with pytest.raises(ValueError, match="does not exactly match"):
        check(feasible, ())
    assert reachable(feasible)


def test_checker_agrees_over_every_two_year_allowed_mode_frame() -> None:
    modes = ("C", "F", "A")
    subsets = tuple(group for size in (1, 2, 3) for group in combinations(modes, size))
    for allowed in product(subsets, repeat=2):
        for minimum in range(3):
            for maximum in range(minimum, 3):
                frame = RotationFrame((1, 2), allowed, minimum, maximum)
                histories = reachable(frame)
                check(frame, histories)
                if outer_count_status(frame) == "excluded-by-outer-bound":
                    assert not histories


def test_two_declared_histories_need_one_annual_observation() -> None:
    candidates = (("C", "C", "A", "A"), ("C", "F", "C", "F"))
    assert [row.count("C") for row in candidates] == [2, 2]
    identifying = []
    for size in range(5):
        for indices in combinations(range(4), size):
            views = {tuple(row[i] == "C" for i in indices) for row in candidates}
            if len(views) == len(candidates):
                identifying.append(indices)
        if identifying:
            break
    assert identifying == [(1,), (2,)]


def test_witness_matches_existing_soil_schedule_consumer() -> None:
    frame = RotationFrame((1, 2, 3, 4), (("C",), ("F",), ("C",), ("F",)), 2, 2)
    assert any(h.climate == (1, 1, 1, 1) for h in reachable(frame))
    plans = feasible_plans(
        (Cell(2, True),),
        depletion=1,
        recovery=1,
        max_state=2,
        yield_by_state=(ZERO,) * 3,
        targets=(ZERO,) * 4,
        imports=(ZERO,) * 4,
    )
    assert any(
        p.actions == (("cultivate",), ("fallow",), ("cultivate",), ("fallow",))
        for p in plans
    )


def test_invalid_probabilities_axes_and_frame_are_refused() -> None:
    with pytest.raises(ValueError):
        HiddenModel(("C",), (ONE,), ((ONE,),), (F(2),))
    with pytest.raises(ValueError):
        HiddenModel(("C",), (1,), ((ONE,),), (ONE,))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        RotationFrame((1, 3), (("C",), ("F",)), 0, 1)
    with pytest.raises(ValueError):
        summarize(HiddenModel(("C",), (ONE,), ((ONE,),), (ONE,)), 8)


def test_checked_control_report() -> None:
    result = report()
    assert (
        result["scope"]
        == "synthetic finite model; no historical annual states inferred"
    )
    assert result["hybrid"]["exact_four_consecutive_cultivation"] == "infeasible"


def test_serialized_certificate_is_independently_checked() -> None:
    frame = RotationFrame((1, 2), (("C",), ("F",)), 1, 1)
    payload = json.loads(json.dumps(encode(frame, reachable(frame))))
    verify(payload)
    payload["histories"].pop()
    with pytest.raises(ValueError, match="does not exactly match"):
        verify(payload)
    payload = json.loads(json.dumps(encode(frame, reachable(frame))))
    payload["histories"][0]["climate"][0] = True
    with pytest.raises(ValueError, match="Invalid history axes"):
        verify(payload)
