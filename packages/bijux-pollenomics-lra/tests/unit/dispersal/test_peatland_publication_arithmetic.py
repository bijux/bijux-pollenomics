"""Scalar controls for the published-profile peatland coefficient and closure.

The relation is public in Petr Kuneš LRA 0.1.2, KPf.R, at commit
d29075692ed730e3934bc461eb9081c404aef59b:
https://github.com/petrkunes/LRA/blob/d29075692ed730e3934bc461eb9081c404aef59b/R/KPf.R
The retained source comparison identifies shared lineage with the 2016 author
release; its package GPL-2 and repository MIT declarations are unresolved.
This independently written arithmetic does not execute either R source or test
the physical validity of the profile.
"""

from __future__ import annotations

from decimal import Decimal, localcontext
import math

import numpy as np
import pytest

from bijux_pollenomics_lra.dispersal.publication import publication_deposition
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.publication import individual_cover_variance
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover


def test_peatland_coefficient_and_closed_cover_against_decimal() -> None:
    """Retain radius, rounded transport constant, and taxon-specific support."""
    with localcontext() as context:
        context.prec = 60
        speeds = tuple(map(Decimal, ("0.01", "0.03", "0.08")))
        # 256 and 65536 metres have exact eighth roots 2 and 4.
        decay = tuple(Decimal("75.2") * speed / Decimal(3) for speed in speeds)
        coefficients = tuple((-2 * value).exp() - (-4 * value).exp() for value in decay)
        weights = tuple(
            Decimal(count) / (Decimal(ppe) * coefficient)
            for count, ppe, coefficient in zip(
                (20, 30, 50), (1, 2, 3), coefficients, strict=True
            )
        )
        percentages = [float(100 * weight / sum(weights)) for weight in weights]

    expected = [float(value) for value in coefficients]
    np.testing.assert_allclose(
        expected,
        [0.23882275488297358, 0.1728490614043447, 0.017792928447119705],
        rtol=0,
        atol=1e-16,
    )
    actual = publication_deposition(
        np.array([0.01, 0.03, 0.08]), 256, "peatland", 3, 65536
    )
    np.testing.assert_allclose(actual, expected, rtol=1e-14, atol=0)
    np.testing.assert_allclose(
        reveals_cover([20, 30, 50], [1, 2, 3], actual, round_digits=None),
        percentages,
        rtol=0,
        atol=1e-12,
    )
    publication_cover, _variance = individual_cover_variance(
        np.array([20.0, 30.0, 50.0]),
        np.array([1.0, 2.0, 3.0]),
        np.zeros((3, 3)),
        actual,
    )
    # This checks cover only; zero PPE covariance does not certify variance.
    np.testing.assert_allclose(
        publication_cover, np.array(percentages) / 100, rtol=0, atol=1e-14
    )
    assert sum(percentages) == pytest.approx(100, rel=0, abs=1e-12)

    wrong_radius = publication_deposition(
        np.array([0.01, 0.03, 0.08]), 128, "peatland", 3, 65536
    )
    assert np.max(np.abs(actual - wrong_radius)) > 0.01
    unrounded_b = 4 * 0.03 / (0.25 * 3 * math.sqrt(math.pi) * 0.12)
    unrounded_k = math.exp(-2 * unrounded_b) - math.exp(-4 * unrounded_b)
    assert abs(actual[1] - unrounded_k) > 1e-5


@pytest.mark.parametrize("radius,extent", [(0, 65536), (256, 256), (257, 256)])
def test_peatland_support_requires_positive_ordered_radii(
    radius: int, extent: int
) -> None:
    """A nonpositive or empty regional interval cannot provide this coefficient."""
    with pytest.raises(ValidationError, match="radius"):
        publication_deposition(np.array([0.03]), radius, "peatland", 3, extent)
