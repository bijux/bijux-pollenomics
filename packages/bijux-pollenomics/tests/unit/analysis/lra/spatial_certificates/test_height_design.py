"""Check finite height selection against proportional and confounded controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.height_design import (
    Height,
    SourceState,
    minimum_heights,
)


def test_proportional_heights_add_no_contrast_but_a_distinct_height_does() -> None:
    states = (SourceState((F(1), F(0)), F(1)), SourceState((F(0), F(1)), F(1)))
    heights = (
        Height("low", (F(1), F(1))),
        Height("high", (F(2), F(2))),
        Height("directional", (F(1), F(0))),
    )
    assert minimum_heights(states, heights, (F(1), F(0)), F(0)) == (("directional",),)
    with pytest.raises(ValueError, match="No declared height"):
        minimum_heights(states, heights[:2], (F(1), F(0)), F(0))


def test_shared_calibration_confounding_and_bad_geometry_are_refused() -> None:
    states = (SourceState((F(1, 2), F(0)), F(2)), SourceState((F(1), F(0)), F(1)))
    with pytest.raises(ValueError, match="No declared height"):
        minimum_heights(states, (Height("one", (F(1), F(0))),), (F(1), F(0)), F(0))
    with pytest.raises(ValueError, match="nonnegative"):
        minimum_heights(states, (Height("bad", (F(-1), F(0))),), (F(1), F(0)), F(0))
