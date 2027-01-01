from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.directional_agreement import (
    compare,
    direction,
)


def test_separate_pollen_cover_and_scenario_directions():
    assert compare(
        (Q(1, 10), Q(1, 5)),
        (Q(1, 5), Q(3, 10)),
        (Q(1, 2), Q(2, 5)),
        matched_support=True,
    ) == ("increase", "increase", "decrease")
    assert direction((Q(1, 10), Q(1, 10))) == "unchanged"
    assert direction((Q(1, 10), None)) == "unavailable"


def test_incompatible_support_or_invalid_fraction_is_refused():
    with pytest.raises(ValueError):
        compare((Q(0), Q(1)), (Q(0), Q(1)), (Q(0), Q(1)), matched_support=False)
    with pytest.raises(ValueError):
        direction((Q(0), Q(2)))
