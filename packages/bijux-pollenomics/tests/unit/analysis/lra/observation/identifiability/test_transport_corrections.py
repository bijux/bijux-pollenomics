"""Exact shared-PPE and coupled correction controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.identifiability.transport_corrections import (
    CoupledResponse,
    identify_from_calibration,
)


def test_two_global_symmetries_and_calibrated_recovery() -> None:
    initial = CoupledResponse(F(1, 2), F(1), F(1), F(2))
    assert initial.fractions() == (F(1, 2), F(2, 3))
    changed_cover = initial.transform(F(2), F(1))
    assert changed_cover.cover == F(2, 3)
    assert changed_cover.fractions() == initial.fractions()
    changed_ppe = initial.transform(F(1), F(3))
    assert changed_ppe.ppe == 3 and changed_ppe.fractions() == initial.fractions()
    assert identify_from_calibration(*initial.fractions(), F(1), F(1)) == initial


def test_positive_interior_and_valid_calibration_are_required() -> None:
    for cover in (F(0), F(1)):
        with pytest.raises(ValueError):
            CoupledResponse(cover, F(1), F(1), F(1))
    with pytest.raises(ValueError):
        CoupledResponse(F(1, 2), F(1), F(0), F(1))
    with pytest.raises(ValueError):
        identify_from_calibration(F(1, 2), F(0), F(1), F(1))
