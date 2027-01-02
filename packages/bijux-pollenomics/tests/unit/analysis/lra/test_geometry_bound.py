"""Exact controls for finite-cell conditional transport bounds."""

from dataclasses import replace
from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.midpoint_transport import (
    midpoint_deposition,
)
from bijux_pollenomics.analysis.lra.transport_sensitivity.geometry_bound import (
    Cell,
    assess,
)
from bijux_pollenomics.analysis.lra.transport_sensitivity.geometry_check import check


def run(cells, distance=F(1), **overrides):
    axes = {
        "crs_a": "synthetic-cartesian",
        "crs_b": "synthetic-cartesian",
        "area_unit_a": "unit²",
        "area_unit_b": "unit²",
        "distance_unit": "unit",
    }
    axes.update(overrides)
    return assess(tuple(cells), distance, **axes)


def test_constant_strip_has_exact_symmetric_difference_bound():
    common = Cell("common", F(1), F(1), F(2), F(2), F(0), True, True)
    strip = replace(common, name="strip", area=F(1, 10), in_a=False)
    out = run([common, strip])
    assert out.discrepancy == out.geometry == out.combined == F(1, 5)


def test_equal_area_does_not_imply_equal_deposition():
    a = Cell("a", F(1), F(1), F(1), F(1), F(0), True, False)
    b = Cell("b", F(1), F(1), F(2), F(2), F(0), False, True)
    out = run([a, b])
    assert out.discrepancy == 1
    assert out.geometry == 4


def test_shared_receiver_and_geometry_bounds_and_overlap():
    common = Cell("common", F(2), F(1, 2), F(2), F(3), F(1), True, True)
    old = Cell("old", F(1), F(1), F(2), F(1), F(1), True, False)
    new = Cell("new", F(1), F(1), F(1), F(2), F(1), False, True)
    out = run([common, old, new])
    assert out.discrepancy == 1
    assert out.receiver == 2
    assert out.geometry == 4
    assert out.combined == 6
    same = run([replace(common, at_v=common.at_u, lipschitz=F(0))])
    assert same.discrepancy == same.combined == 0


def test_missing_regularity_withholds_combined_bound():
    c = Cell("a", F(1), F(1), F(1), F(2), None, True, True)
    out = run([c])
    assert out.discrepancy == 1 and out.receiver is None and out.combined is None


def test_refuse_incomparable_or_contradictory_inputs():
    c = Cell("a", F(1), F(1), F(1), F(2), F(1), True, True)
    with pytest.raises(ValueError):
        run([c], crs_b="other")
    with pytest.raises(ValueError):
        run([c], area_unit_b="other")
    with pytest.raises(ValueError):
        run([c], distance_unit="km")
    with pytest.raises(ValueError):
        run([c], crs_a="EPSG:4326", crs_b="EPSG:4326")
    with pytest.raises(ValueError):
        run([replace(c, lipschitz=F(0))])
    with pytest.raises(ValueError):
        run([c, c])


def test_all_small_exact_cases_obey_declared_bounds():
    for area_a in (F(1, 2), F(1)):
        for vegetation in (F(0), F(1, 2), F(1)):
            for first in (F(0), F(1), F(2)):
                for second in (F(0), F(1), F(2)):
                    for in_a in (False, True):
                        for in_b in (False, True):
                            c = Cell(
                                "c",
                                area_a,
                                vegetation,
                                first,
                                second,
                                abs(first - second),
                                in_a,
                                in_b,
                            )
                            out = run([c])
                            assert out.combined is not None
                            assert out.discrepancy <= out.combined


def test_maintained_midpoint_receiver_on_synthetic_support():
    cells = (
        Cell("left", F(1, 2), F(1), F(1, 16), F(1, 16), F(0), True, True),
        Cell("right", F(1, 2), F(1), F(9, 16), F(9, 16), F(0), True, False),
    )
    full = midpoint_deposition(2, "smooth")
    retained = F(1, 2) * F(1, 16)
    out = run(cells, F(0))
    assert full == F(5, 16)
    assert out.discrepancy == full - retained == F(9, 32)
    assert out.geometry == F(9, 32)
    assert check(cells, F(0), out)
    assert not check(cells, F(0), replace(out, geometry=F(0)))


def test_bounded_receiver_location_family():
    # k(x,z)=1+z on the declared interval; L=1 is valid throughout it.
    for position in (F(0), F(1, 4), F(1, 2)):
        c = Cell("cell", F(1), F(1), F(1), 1 + position, F(1), True, True)
        out = run([c], F(1, 2))
        assert out.discrepancy == position
        assert out.receiver == F(1, 2)
        assert out.discrepancy <= out.combined
