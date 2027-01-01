"""Material offsets and termini are conditional on qualified relationships."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.common_horizon import MaterialSupport
from bijux_pollenomics.analysis.chronology.coordinates.archaeological_bounds import (
    event_support_with_termini,
)
from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


def interval(lower: int, upper: int) -> Interval:
    return Interval(F(lower), F(upper))


def test_material_offsets_and_calendar_termini_are_jointly_applied() -> None:
    # Calendar time increases forwards; measured time = event + material offset.
    samples = (
        MaterialSupport((interval(98, 100),), interval(-2, 0)),
        MaterialSupport((interval(101, 103),), interval(1, 2)),
    )
    assert event_support_with_termini(samples) == (interval(99, 102),)
    assert event_support_with_termini(
        samples, terminus_post_quem=F(100), terminus_ante_quem=F(101)
    ) == (interval(100, 101),)
    assert event_support_with_termini(
        samples, terminus_post_quem=F(50), terminus_ante_quem=F(150)
    ) == (interval(99, 102),)
    assert event_support_with_termini(samples, terminus_post_quem=F(102)) == (
        interval(102, 102),
    )
    assert event_support_with_termini(samples, terminus_ante_quem=F(98)) == ()
    assert (
        event_support_with_termini(
            samples, terminus_post_quem=F(101), terminus_ante_quem=F(100)
        )
        == ()
    )


def test_disjoint_support_and_invalid_inputs_are_not_filled_or_inferred() -> None:
    material = MaterialSupport((interval(1, 2), interval(5, 6)), interval(0, 0))
    assert event_support_with_termini(
        (material,), terminus_post_quem=F(2), terminus_ante_quem=F(5)
    ) == (interval(2, 2), interval(5, 5))
    with pytest.raises(ValueError):
        event_support_with_termini((), terminus_post_quem=F(2))
    with pytest.raises(ValueError):
        event_support_with_termini((material,), terminus_post_quem=True)  # type: ignore[arg-type]
