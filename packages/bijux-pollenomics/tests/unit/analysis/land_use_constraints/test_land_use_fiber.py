"""Finite joint land-use fibers and pollen substitution controls."""

from fractions import Fraction as Q
from math import comb
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics.analysis.land_use_constraints import land_use_fiber
from bijux_pollenomics.analysis.land_use_constraints.land_use_fiber import (
    History,
    bounds,
    cereal_share,
)


def model() -> tuple[History, ...]:
    """Supply three compatible histories with one shared observation error."""
    old = (Q(2, 8), Q(1, 8), Q(2, 8), Q(1, 8), Q(2, 8))
    return (
        History(
            "natural", old, (Q(2, 8), Q(1, 8), Q(1, 8), Q(1, 8), Q(3, 8)), Q(1, 16)
        ),
        History(
            "pasture", old, (Q(2, 8), Q(1, 8), Q(3, 8), Q(1, 8), Q(1, 8)), Q(1, 16)
        ),
        History(
            "other-crop", old, (Q(2, 8), Q(2, 8), Q(2, 8), Q(0), Q(2, 8)), Q(1, 16)
        ),
    )


def test_joint_fiber_and_independent_proxy() -> None:
    obs = (Q(5, 16), Q(9, 16))
    result = bounds(model(), obs, obs)
    assert result is not None
    assert result.abandonment == (-Q(1, 8), Q(1, 8))
    assert result.substitution == (Q(0), Q(1, 8))
    assert result.cultivation == (Q(0), Q(1, 8))
    assert result.witnesses[0] == ("pasture",)
    assert result.witnesses[1] == ("natural",)
    resolved = bounds(model(), obs, obs, natural_proxy=(Q(2, 8), Q(3, 8)))
    assert resolved is not None and resolved.abandonment == (Q(1, 8), Q(1, 8))
    cultivation = bounds(model(), obs, obs, other_crop_proxy=(Q(1, 8), Q(2, 8)))
    assert cultivation is not None and cultivation.cultivation == (Q(1, 8), Q(1, 8))
    assert cultivation.witnesses[-2:] == (("other-crop",), ("other-crop",))
    assert bounds(model(), obs, obs, natural_proxy=(Q(2, 8), Q(0))) is None


def test_missing_invalid_and_streaming_input() -> None:
    obs = (Q(5, 16), Q(9, 16))
    with pytest.raises(ValueError):
        bounds(iter(model()), obs, obs)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        bounds(model() + (model()[0],), obs, obs)
    with pytest.raises(ValueError):
        cereal_share(Q(1, 2), Q(0))
    with pytest.raises(ValueError, match="unit interval"):
        bounds(model(), obs, obs, natural_proxy=(Q(0), Q(2)))


def test_nonlinear_pollen_law_and_cultivation_alternatives() -> None:
    old = cereal_share(Q(1, 4), Q(2))
    changed = cereal_share(Q(1, 2), Q(2, 3))
    assert old == changed == Q(2, 5)
    assert tuple(comb(4, k) * old**k * (1 - old) ** (4 - k) for k in range(5)) == tuple(
        comb(4, k) * changed**k * (1 - changed) ** (4 - k) for k in range(5)
    )
    assert (Q(1, 2) + Q(1, 4)) - (Q(1, 4) + Q(1, 2)) == 0
    assert (Q(1, 2) + Q(0)) - (Q(1, 4) + Q(1, 2)) == -Q(1, 4)


def test_figure_reports_each_history_change() -> None:
    figure = Path(land_use_fiber.__file__).parent / "land-use-fiber.svg"
    root = ET.parse(figure).getroot()
    marks = [element for element in root if "data-history" in element.attrib]
    shown = {
        mark.attrib["data-history"]: Q(mark.attrib["data-delta"]) for mark in marks
    }
    assert shown == {h.identity: h.new[4] - h.old[4] for h in model()}
    for mark in marks:
        delta = Q(mark.attrib["data-delta"])
        if "x2" in mark.attrib:
            assert Q(mark.attrib["x2"]) == 240 + 800 * delta
        else:
            assert Q(mark.attrib["cx"]) == 240 + 800 * delta
