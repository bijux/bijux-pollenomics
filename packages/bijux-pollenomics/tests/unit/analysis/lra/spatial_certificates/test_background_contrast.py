from dataclasses import replace
from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.background_contrast import (
    Background,
    Local,
    Support,
    decompose,
)


def test_background_decomposition_and_missing_donor_pool():
    support = Support("site", "window", "cereal", "lake-radius", "draw", "fraction")
    local = Local("excluded", support, F(1, 2))
    excluded = Background("excluded", support, F(1, 3))
    full = Background("full", support, F(1, 4))
    assert decompose(local, excluded, full) == (F(1, 6), F(1, 12), F(1, 4))
    assert decompose(replace(local, value=F(1, 3)), excluded, full)[0] == 0
    assert decompose(local, None, full) is None
    with pytest.raises(ValueError):
        decompose(local, full, full)
    with pytest.raises(ValueError):
        decompose(
            local, replace(excluded, support=replace(support, footprint="other")), full
        )
