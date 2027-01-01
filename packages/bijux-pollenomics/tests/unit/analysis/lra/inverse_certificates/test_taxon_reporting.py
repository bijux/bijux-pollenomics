from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.taxon_reporting import (
    observed_count_law,
    reported_composition,
    reporting_svg,
)


def test_equal_selective_and_nonidentified_reporting() -> None:
    p = (Q(1, 2), Q(1, 2))
    assert reported_composition(p, (Q(1, 2), Q(1, 2))) == p
    selected = reported_composition(p, (Q(1), Q(1, 2)))
    assert selected == (Q(2, 3), Q(1, 3))
    assert selected == reported_composition((Q(2, 3), Q(1, 3)), (Q(1), Q(1)))
    assert reported_composition(p, (Q(1), Q(0))) == (Q(1), Q(0))
    assert "rect" in reporting_svg()
    with pytest.raises(ValueError, match="support"):
        reported_composition(p, (Q(0), Q(0)))


def test_count_dependent_observed_law_and_missing_zero_distinction() -> None:
    recorded, missing = observed_count_law(1, Q(1, 2), (Q(1), Q(1, 2)))
    assert recorded == (Q(1, 2), Q(1, 4))
    assert missing == Q(1, 4)
    assert observed_count_law(0, Q(1, 2), (Q(1),)) == ((Q(1),), Q(0))
    with pytest.raises(ValueError):
        observed_count_law(1, Q(1, 2), (Q(1),))


def test_composition_dependent_reporting_on_both_sides_of_threshold() -> None:
    for first, expected in (
        (Q(1, 2), (Q(2, 3), Q(1, 3))),
        (Q(3, 4), (Q(3, 4), Q(1, 4))),
    ):
        latent = (first, 1 - first)
        q_second = Q(1, 2) if first <= Q(1, 2) else Q(1)
        assert reported_composition(latent, (Q(1), q_second)) == expected
