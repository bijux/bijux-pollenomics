"""Scalar checks of the literal historical lake coefficient and cover.

The public Petr Kuneš LRA 0.1.2 KPf source at commit
d29075692ed730e3934bc461eb9081c404aef59b states the lake expression still
needs checking:
https://github.com/petrkunes/LRA/blob/d29075692ed730e3934bc461eb9081c404aef59b/R/KPf.R
The retained comparison records shared lineage with the 2016 author release
and unresolved GPL-2/MIT license declarations. This test independently
evaluates the literal expression; it does not establish lake physics, field
validity, historical reproduction, or live R parity.
"""

from __future__ import annotations

from decimal import Decimal, localcontext
from math import factorial

import numpy as np
import pytest

from bijux_pollenomics_lra.dispersal.publication import publication_deposition
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.publication import individual_cover_variance


def _lower_gamma_eight(x: Decimal) -> Decimal:
    """Evaluate the unregularized integer-shape integral in scalar arithmetic."""
    series = sum(
        (x**index / Decimal(factorial(index)) for index in range(8)), Decimal(0)
    )
    return Decimal(factorial(7)) * (1 - (-x).exp() * series)


def test_lake_coefficient_and_cover_against_decimal() -> None:
    """Check unregularized gamma scale and independently closed cover."""
    with localcontext() as context:
        context.prec = 70
        pi = Decimal(
            "3.141592653589793238462643383279502884197169399375105820974944592307816"
        )
        radius, extent = Decimal(256), Decimal(65536)
        eighth_roots = tuple(
            value.sqrt().sqrt().sqrt()
            for value in (extent - radius, extent + radius, 2 * radius)
        )
        coefficients = []
        for speed in map(Decimal, ("0.01", "0.03", "0.08")):
            decay = Decimal("75.2") * speed / Decimal(3)
            integrals = tuple(_lower_gamma_eight(decay * root) for root in eighth_roots)
            coefficients.append(
                4
                * pi
                * radius
                / decay**8
                * (integrals[0] - integrals[1] + integrals[2])
            )
        weights = tuple(
            Decimal(count) / (Decimal(ppe) * coefficient)
            for count, ppe, coefficient in zip(
                (20, 30, 50), (1, 2, 3), coefficients, strict=True
            )
        )
        expected_cover = [float(weight / sum(weights)) for weight in weights]

    expected = np.array([float(value) for value in coefficients])
    np.testing.assert_allclose(
        expected,
        [51294.2758445408, 38440.81188227899, 4678.258528150273],
        rtol=1e-15,
        atol=0,
    )
    actual = publication_deposition(np.array([0.01, 0.03, 0.08]), 256, "lake", 3, 65536)
    np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=0)
    # A regularized gamma differs by 7!; that common scale cancels in cover.
    assert np.max(np.abs(actual - expected / factorial(7))) > 1000
    cover, _variance = individual_cover_variance(
        np.array([20.0, 30.0, 50.0]),
        np.array([1.0, 2.0, 3.0]),
        np.zeros((3, 3)),
        actual,
    )
    np.testing.assert_allclose(cover, expected_cover, rtol=0, atol=1e-12)
    assert sum(expected_cover) == pytest.approx(1, rel=0, abs=1e-15)


def test_sugita_lake_parameters_against_decimal() -> None:
    """Check the paper's declared inputs, without claiming its simulation output."""
    speeds = ("0.035", "0.056", "0.024", "0.035", "0.057")
    with localcontext() as context:
        context.prec = 70
        pi = Decimal(
            "3.141592653589793238462643383279502884197169399375105820974944592307816"
        )

        def coefficient(speed: str, radius: int) -> Decimal:
            r, extent = Decimal(radius), Decimal(400000)
            decay = Decimal("75.2") * Decimal(speed) / Decimal(3)
            integrals = tuple(
                _lower_gamma_eight(decay * value.sqrt().sqrt().sqrt())
                for value in (extent - r, extent + r, 2 * r)
            )
            return 4 * pi * r / decay**8 * (integrals[0] - integrals[1] + integrals[2])

        expected = np.array([float(coefficient(speed, 750)) for speed in speeds])
        wrong_radius = float(coefficient(speeds[0], 375))

    actual = publication_deposition(
        np.array([float(speed) for speed in speeds]), 750, "lake", 3, 400000
    )
    np.testing.assert_allclose(actual, expected, rtol=0, atol=3e-8)
    assert expected[0] == pytest.approx(237594.73368644534, rel=0, abs=1e-8)
    assert wrong_radius == pytest.approx(70424.40055981129, rel=0, abs=1e-8)
    alternative = publication_deposition(np.array([0.035]), 375, "lake", 3, 400000)
    assert alternative[0] == pytest.approx(wrong_radius, rel=0, abs=3e-8)
    assert abs(actual[0] - alternative[0]) > 160000


@pytest.mark.parametrize("radius,extent", [(0, 65536), (256, 256), (257, 256)])
def test_lake_support_requires_positive_ordered_radii(radius: int, extent: int) -> None:
    """Refuse an empty or invalid regional interval."""
    with pytest.raises(ValidationError, match="radius"):
        publication_deposition(np.array([0.03]), radius, "lake", 3, extent)


def test_unsupported_basin_is_refused() -> None:
    """A different basin cannot silently select this lake expression."""
    with pytest.raises(ValidationError, match="basin type"):
        publication_deposition(np.array([0.03]), 256, "lagoon", 3, 65536)
