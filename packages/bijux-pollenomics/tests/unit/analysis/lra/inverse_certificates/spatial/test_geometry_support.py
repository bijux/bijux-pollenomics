from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spatial.geometry_support import (
    Geometry,
    select_geometry,
)


def test_unique_transition_missing_and_owner_trace() -> None:
    a = Geometry("lake", "source-a", "g1", Q(0), Q(5), Q(80))
    b = Geometry("lake", "source-b", "g2", Q(5), Q(10), Q(239))
    other = Geometry("other", "source-c", "g3", Q(0), Q(20), Q(70))
    assert select_geometry((a, b, other), "lake", Q(1), Q(4)).status == "unique"
    transition = select_geometry((a, b, other), "lake", Q(4), Q(6))
    assert transition.status == "ambiguous"
    assert transition.witnesses == (
        ("source-a", "g1", Q(80), Q(0), Q(5)),
        ("source-b", "g2", Q(239), Q(5), Q(10)),
    )
    assert select_geometry((a, b, other), "lake", Q(9), Q(11)).status == "missing"


def test_overlapping_sources_and_invalid_radius() -> None:
    a = Geometry("lake", "a", "g", Q(0), Q(5), Q(80))
    same = Geometry("lake", "b", "g", Q(0), Q(5), Q(80))
    conflict = Geometry("lake", "b", "g", Q(0), Q(5), Q(70))
    assert select_geometry((a, same), "lake", Q(0), Q(5)).status == "unique"
    assert select_geometry((a, conflict), "lake", Q(0), Q(5)).status == "ambiguous"
    with pytest.raises(ValueError):
        Geometry("lake", "a", "g", Q(0), Q(1), Q(0))


def test_conflicting_claims_from_same_source_retain_each_radius_and_interval() -> None:
    a = Geometry("lake", "owner", "g", Q(0), Q(5), Q(80))
    b = Geometry("lake", "owner", "g", Q(0), Q(5), Q(70))
    result = select_geometry((a, b), "lake", Q(1), Q(4))
    assert result.status == "ambiguous"
    assert result.witnesses == (
        ("owner", "g", Q(70), Q(0), Q(5)),
        ("owner", "g", Q(80), Q(0), Q(5)),
    )
