"""Missing pairs and uncertain basin support remain explicit in site bounds."""

from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.uncertainty.site_decline import Site, declining_fraction


def test_sharp_bounds_keep_basin_uncertainty_and_ineligible_separate() -> None:
    sites = (
        tuple(Site(str(i), "decline") for i in range(3))
        + tuple(Site(str(i), "nondecline") for i in range(3, 5))
        + (
            Site("5", "unresolved"),
            Site("6", "unresolved"),
            Site("7", "basin_unresolved"),
            Site("8", "ineligible"),
        )
    )
    result = declining_fraction(sites)
    assert result is not None
    assert (
        result.eligible,
        result.decline,
        result.unresolved,
        result.basin_unresolved,
        result.ineligible,
    ) == (8, 3, 2, 1, 1)
    assert (result.lower, result.upper) == (Q(3, 8), Q(6, 8))
    assert declining_fraction(tuple(reversed(sites))) == result


def test_empty_eligible_roster_and_duplicate_id_are_not_zero() -> None:
    assert declining_fraction(()) is None
    assert declining_fraction((Site("a", "ineligible"),)) is None
    with pytest.raises(ValueError, match="unique"):
        declining_fraction((Site("a", "decline"), Site("a", "unresolved")))
    with pytest.raises(ValueError):
        Site("a", "missing")  # type: ignore[arg-type]
