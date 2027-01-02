"""Unavailable source rows must not be converted into observed negatives."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.design.reporting_status import (
    reporting_masses,
)


def test_measured_and_unavailable_records_remain_distinct() -> None:
    rows = (
        (True, "measured_positive", F(1, 4)),
        (False, "measured_zero", F(1, 4)),
        (False, "not_measured", F(1, 4)),
        (True, "unavailable", F(1, 4)),
    )
    mass, unavailable_presence = reporting_masses(rows)
    assert mass == {
        "measured_positive": F(1, 4),
        "measured_zero": F(1, 4),
        "not_measured": F(1, 4),
        "unavailable": F(1, 4),
    }
    assert unavailable_presence == 1
    assert reporting_masses(((True, "measured_zero", F(1)),))[1] is None


def test_invalid_status_and_mass_are_refused() -> None:
    with pytest.raises(ValueError, match="normalized"):
        reporting_masses(((True, "unavailable", F(1, 2)),))
    with pytest.raises(ValueError, match="normalized"):
        reporting_masses(((True, "missing", F(1)),))  # type: ignore[arg-type]
