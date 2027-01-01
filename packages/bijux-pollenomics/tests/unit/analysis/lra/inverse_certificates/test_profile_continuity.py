"""Exact boundary controls for the profile-value correspondence."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.profile_continuity import (
    profile_minimum,
)


def test_compact_fibers_can_have_discontinuous_minimum() -> None:
    assert profile_minimum(F(0), "jump") == 0
    for n in (1, 2, 10, 10_000):
        assert profile_minimum(F(1, n), "jump") == 1


def test_continuous_correspondence_and_boundaries() -> None:
    for z in (F(0), F(1, 1000), F(1, 2), F(1)):
        assert profile_minimum(z, "continuous") == z


def test_outside_domain_and_unknown_case_refuse() -> None:
    with pytest.raises(ValueError):
        profile_minimum(F(-1), "jump")
    with pytest.raises(ValueError):
        profile_minimum(F(2), "continuous")
    with pytest.raises(ValueError, match="profile infeasible: empty fiber"):
        profile_minimum(F(0), "empty")
    with pytest.raises(ValueError):
        profile_minimum(F(0), "missing")  # type: ignore[arg-type]
