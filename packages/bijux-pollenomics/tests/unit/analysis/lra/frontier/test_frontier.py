"""Finite synthetic frontier controls; no historical adoption is inferred."""

from dataclasses import replace
from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.frontier.checker import check
from bijux_pollenomics.analysis.lra.frontier.codec import check_document
from bijux_pollenomics.analysis.lra.frontier.model import (
    Cell,
    Detection,
    Edge,
    Introduction,
    Problem,
    detection_witness,
    feasible,
    optimize,
    schedules,
)


def chain() -> Problem:
    return Problem(
        cells=(Cell("A", 1, 0, 0), Cell("B", 9, 1, 0), Cell("C", 1, 2, 0)),
        edges=(Edge("A", "B", 1, F(1), F(1)), Edge("B", "C", 1, F(1), F(1))),
        introductions=(Introduction("external-C", 2, ("C",)),),
        possible_initial=(("A",),),
        detections=(Detection("C", 2, 2, 0, 0),),
        last_tick=2,
        ticks_per_period=2,
        allow_abandonment=False,
    )


def test_independent_checker_certifies_separate_introduction_and_area_objectives() -> (
    None
):
    problem = chain()
    result = optimize(problem)
    assert check(problem, result)
    assert result.minimum_introductions == 0
    assert result.minimum_new_area == 1
    first, second = result.introduction_witness, result.area_witness
    assert first is not None and second is not None
    assert first.starts == (0, 1, 2) and first.introductions == ()
    assert second.starts == (0, None, 2) and second.introductions == ("external-C",)
    assert detection_witness(problem, first) == (("C", 2, 0),)
    # A and B are distinct ticks in the same coarse period, not zero travel time.
    assert (
        first.starts[0] // problem.ticks_per_period
        == first.starts[1] // problem.ticks_per_period
    )
    assert not check(problem, replace(result, minimum_introductions=1))
    assert not check(problem, replace(result, feasible_count=result.feasible_count + 1))
    assert not check(problem, replace(result, area_witness=first))
    assert not check(problem, replace(result, minimum_new_area=True))
    assert not check(problem, replace(result, introduction_witness=None))
    assert not check(
        problem,
        replace(result, introduction_witness=replace(first, starts=(0, True, 2))),
    )
    no_introductions = optimize(replace(problem, maximum_introductions=0))
    assert check(replace(problem, maximum_introductions=0), no_introductions)
    assert no_introductions.minimum_new_area == 10
    one_area = optimize(replace(problem, maximum_new_area=1))
    assert check(replace(problem, maximum_new_area=1), one_area)
    assert one_area.minimum_introductions == 1
    conflict = replace(problem, maximum_new_area=1, maximum_introductions=0)
    assert optimize(conflict).feasible_count == 0
    assert check(conflict, optimize(conflict))


def test_disconnected_cells_can_require_two_or_one_group_event() -> None:
    base = Problem(
        cells=(Cell("A", 1, 0, 0), Cell("B", 1, 1, 0)),
        edges=(),
        introductions=(
            Introduction("event-A", 1, ("A",)),
            Introduction("event-B", 1, ("B",)),
        ),
        possible_initial=((),),
        detections=(Detection("A", 1, 1, 0, 0), Detection("B", 1, 1, 0, 0)),
        last_tick=1,
        ticks_per_period=1,
        allow_abandonment=False,
    )
    two = optimize(base)
    assert (
        check(base, two)
        and two.minimum_introductions == 2
        and two.minimum_new_area == 2
    )
    assert two.introduction_witness is not None
    reversed_witness = replace(
        two.introduction_witness,
        introductions=tuple(reversed(two.introduction_witness.introductions)),
    )
    assert check(base, replace(two, introduction_witness=reversed_witness))
    group = replace(base, introductions=(Introduction("one-event", 1, ("A", "B")),))
    one = optimize(group)
    assert (
        check(group, one)
        and one.minimum_introductions == 1
        and one.minimum_new_area == 2
    )


def test_abandonment_and_transport_from_an_earlier_active_tick() -> None:
    base = replace(chain(), allow_abandonment=True)
    result = optimize(base)
    assert check(base, result)
    assert result.introduction_witness is not None
    assert result.introduction_witness.ends[0] == 1
    assert result.introduction_witness.starts[1] == 1
    assert any(
        history.ends[0] == 1 and feasible(base, history) for history in schedules(base)
    )


def test_speed_bounds_and_detection_lag_apply_to_the_same_history() -> None:
    base = Problem(
        cells=(Cell("A", 1, 0, 0), Cell("B", 1, 1, 0)),
        edges=(Edge("A", "B", 1, F(1, 2), F(1, 2)),),
        introductions=(),
        possible_initial=(("A",),),
        detections=(Detection("B", 3, 3, 1, 1),),
        last_tick=3,
        ticks_per_period=2,
        allow_abandonment=False,
    )
    result = optimize(base)
    assert check(base, result) and result.feasible_count == 1
    assert result.introduction_witness is not None
    assert result.introduction_witness.starts == (0, 2)
    assert detection_witness(base, result.introduction_witness) == (("B", 3, 1),)
    too_slow = replace(base, edges=(Edge("A", "B", 1, F(1, 3), F(1, 3)),))
    assert optimize(too_slow).feasible_count == 0


def test_unknown_initial_seeds_and_interval_censored_detection() -> None:
    problem = Problem(
        cells=(Cell("A", 2, 0, 0),),
        edges=(),
        introductions=(Introduction("event", 1, ("A",)),),
        possible_initial=((), ("A",)),
        detections=(Detection("A", 1, 1, 0, 1),),
        last_tick=1,
        ticks_per_period=1,
        allow_abandonment=False,
    )
    result = optimize(problem)
    assert check(problem, result) and result.feasible_count == 2
    assert result.minimum_introductions == 0 and result.minimum_new_area == 0
    assert result.introduction_witness is not None
    assert detection_witness(problem, result.introduction_witness) == (("A", 1, 1),)
    inconsistent = replace(problem, detections=(Detection("A", 2, 1, 0, 1),))
    empty = optimize(inconsistent)
    assert check(inconsistent, empty) and empty.feasible_count == 0
    assert empty.minimum_introductions is None and empty.minimum_new_area is None


def test_invalid_speed_domain_and_incomplete_universe_are_refused() -> None:
    problem = chain()
    with pytest.raises(ValueError, match="transport-time"):
        optimize(replace(problem, edges=(Edge("A", "B", 1, F(0), F(1)),)))
    with pytest.raises(ValueError, match="enumeration limit"):
        optimize(problem, max_candidates=1)
    with pytest.raises(ValueError, match="detection interval"):
        optimize(replace(problem, detections=problem.detections * 2))
    assert not check(problem, optimize(problem), max_candidates=1)


def test_checker_reconstructs_small_universes_with_distinct_conditions() -> None:
    """Cross-check complete small graphs, not a sampled subset of their histories."""
    for abandon in (False, True):
        for initial in (((),), (("A",),), ((), ("A",))):
            for maximum_events in (None, 0, 1):
                for window in ((1, 1), (1, 2), (2, 1)):
                    problem = Problem(
                        cells=(Cell("A", 1, 0, 0), Cell("B", 2, 1, 0)),
                        edges=(Edge("A", "B", 1, F(1), F(1)),),
                        introductions=(
                            Introduction("seed-A", 1, ("A",)),
                            Introduction("seed-B", 1, ("B",)),
                        ),
                        possible_initial=initial,
                        detections=(Detection("B", window[0], window[1], 0, 1),),
                        last_tick=2,
                        ticks_per_period=2,
                        allow_abandonment=abandon,
                        maximum_introductions=maximum_events,
                    )
                    result = optimize(problem)
                    assert check(problem, result)


def test_synthetic_figure_reproduces_the_checked_objective_witnesses() -> None:
    import json
    from importlib.resources import files
    from xml.etree import ElementTree

    from bijux_pollenomics.analysis.lra.frontier.example import (
        example_problem,
        synthetic_certificate_json,
        synthetic_map_svg,
    )

    output = synthetic_map_svg()
    svg = ElementTree.fromstring(output)
    assert svg.tag == "{http://www.w3.org/2000/svg}svg"
    assert "no historical inference" in output
    assert "Minimum introductions: 0" in output
    assert "Minimum new area: 1" in output
    assert (
        files("bijux_pollenomics.analysis.lra.frontier")
        .joinpath("synthetic-frontier.svg")
        .read_text(encoding="utf-8")
        == output
    )
    assert check(example_problem(), optimize(example_problem()))
    certificate = json.loads(synthetic_certificate_json())
    assert certificate["independent_checker_passed"] is True
    assert check_document(certificate)
    assert certificate["certificate"]["candidate_count"] == 18
    assert certificate["certificate"]["feasible_count"] == 4
    assert certificate["certificate"]["minimum_introductions"] == 0
    assert certificate["certificate"]["minimum_new_area"] == 1
    assert certificate["problem"]["edges"][0]["minimum_speed"] == {
        "numerator": 1,
        "denominator": 1,
    }
    certificate["certificate"]["minimum_introductions"] = 1
    assert not check_document(certificate)


def test_serialized_checker_refuses_duplicate_json_fields() -> None:
    import subprocess
    import sys

    from bijux_pollenomics.analysis.lra.frontier.example import (
        synthetic_certificate_json,
    )

    good = subprocess.run(
        [sys.executable, "-m", "bijux_pollenomics.analysis.lra.frontier.codec"],
        input=synthetic_certificate_json(),
        text=True,
        capture_output=True,
        check=False,
    )
    assert good.returncode == 0 and good.stdout == "frontier-certificate-accepted\n"
    bad = subprocess.run(
        [sys.executable, "-m", "bijux_pollenomics.analysis.lra.frontier.codec"],
        input='{"schema_version":"one","schema_version":"two"}',
        text=True,
        capture_output=True,
        check=False,
    )
    assert bad.returncode == 1 and bad.stdout == "frontier-certificate-refused\n"
