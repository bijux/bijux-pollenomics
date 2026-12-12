"""Conditional density ambiguity against the actual homogeneous forward consumer."""

from fractions import Fraction as F
from typing import cast

import numpy as np
import pytest

from bijux_pollenomics_dev.essd_reproduction.relative_density import compatible_cover
from bijux_pollenomics_lra.reconstruction.forward import forward_deposition


def test_two_exact_covers_have_the_same_closed_forward_pollen() -> None:
    pollen = (F(1, 2), F(1, 2))
    response = (F(1), F(2))
    regional = (F(1, 4), F(0))
    covers = [compatible_cover(pollen, response, regional, F(d)) for d in (1, 2)]
    assert covers == [(F(7, 12), F(5, 12)), (F(1, 2), F(1, 2))]
    for density, cover in zip((1, 2), covers, strict=True):
        # One ring with unit PPE and terrestrial fraction realizes response.
        result = forward_deposition(
            [float(x) for x in cover],
            [float(density * x) for x in regional],
            [[float(x) for x in response]],
            [1.0],
            [1.0, 1.0],
        )
        np.testing.assert_allclose(
            result.pollen_fraction, [0.5, 0.5], rtol=0, atol=1e-15
        )


def test_density_boundary_and_no_regional_contribution() -> None:
    pollen = (F(1, 2), F(1, 2))
    response = (F(1), F(2))
    regional = (F(1, 4), F(0))
    assert compatible_cover(pollen, response, regional, F(8)) == (F(0), F(1))
    with pytest.raises(ValueError, match="infeasible"):
        compatible_cover(pollen, response, regional, F(9))
    assert compatible_cover(pollen, response, (F(0), F(0)), F(0)) == compatible_cover(
        pollen, response, (F(0), F(0)), F(9)
    )
    assert compatible_cover(pollen, response, pollen, F(1)) == compatible_cover(
        pollen, response, pollen, F(2)
    )
    assert compatible_cover(pollen, response[::-1], regional, F(1)) != compatible_cover(
        pollen, response, regional, F(1)
    )


@pytest.mark.parametrize(
    ("pollen", "response", "regional", "density", "error"),
    [
        ((F(1),), (F(1), F(1)), (F(0),), F(1), ValueError),
        ((F(1, 2), F(1, 3)), (F(1), F(1)), (F(0), F(0)), F(1), ValueError),
        ((F(1),), (F(0),), (F(0),), F(1), ValueError),
        ((F(1),), (F(1),), (F(-1),), F(1), ValueError),
        ((F(1),), (F(1),), (F(0),), F(-1), ValueError),
        ((F(1),), (F(1),), (F(0),), 1.0, TypeError),
    ],
)
def test_reject_invalid_inputs(
    pollen: tuple[F, ...],
    response: tuple[F, ...],
    regional: tuple[F, ...],
    density: F | float,
    error: type[Exception],
) -> None:
    with pytest.raises(error):
        compatible_cover(pollen, response, regional, cast(F, density))


def test_sharp_strength_and_density_bounds_match_forward_consumer() -> None:
    from bijux_pollenomics_dev.essd_reproduction.relative_density import (
        density_cover_bounds,
        normalized_strength_limit,
    )

    pollen, response, regional = (F(1, 2), F(1, 2)), (F(1), F(2)), (F(1, 4), F(0))
    q = compatible_cover(pollen, response, regional, F(0))
    assert normalized_strength_limit(q, (F(1), F(0))) == F(2)
    limit, bounds = density_cover_bounds(pollen, response, regional, F(8))
    assert limit == F(8)
    assert bounds == ((F(0), F(2, 3)), (F(1, 3), F(1)))
    for density in (F(0), F(4), F(8)):
        cover = compatible_cover(pollen, response, regional, density)
        assert all(lo <= x <= hi for x, (lo, hi) in zip(cover, bounds, strict=True))
        result = forward_deposition(
            [float(x) for x in cover],
            [float(density * x) for x in regional],
            [[float(x) for x in response]],
            [1.0],
            [1.0, 1.0],
        )
        np.testing.assert_allclose(
            result.pollen_fraction, [0.5, 0.5], rtol=0, atol=1e-15
        )
    with pytest.raises(ValueError, match="infeasible"):
        density_cover_bounds(pollen, response, regional, F(9))


def test_strength_degeneracies_and_axis_admission() -> None:
    from bijux_pollenomics_dev.essd_reproduction.relative_density import (
        density_cover_bounds,
        normalized_strength_limit,
    )

    q = (F(1, 2), F(1, 2))
    assert normalized_strength_limit(q, q) is None
    assert normalized_strength_limit((F(0), F(1)), q) == 0
    assert density_cover_bounds(q, (F(1), F(2)), (F(0), F(0)), F(100)) == (
        None,
        ((F(2, 3), F(2, 3)), (F(1, 3), F(1, 3))),
    )
    with pytest.raises(ValueError, match="taxon axis"):
        normalized_strength_limit(q, (F(1),))
    with pytest.raises(ValueError, match="closed"):
        normalized_strength_limit(q, (F(0), F(0)))
    with pytest.raises(TypeError, match="Fraction"):
        normalized_strength_limit(q, cast(tuple[F, ...], (0.5, 0.5)))
    with pytest.raises(ValueError, match="nonnegative"):
        density_cover_bounds(q, (F(1), F(2)), (F(1), F(0)), F(-1))


def test_density_bounds_depend_on_response_axis_and_include_degenerate_family() -> None:
    from bijux_pollenomics_dev.essd_reproduction.relative_density import (
        density_cover_bounds,
    )

    pollen = (F(1, 2), F(1, 2))
    regional = (F(1, 4), F(0))
    limit, bounds = density_cover_bounds(pollen, (F(2), F(1)), regional, F(4))
    assert limit == F(4)
    assert bounds == ((F(0), F(1, 3)), (F(2, 3), F(1)))
    limit, bounds = density_cover_bounds(pollen, (F(1), F(2)), pollen, F(100))
    assert limit is None
    assert bounds == ((F(2, 3), F(2, 3)), (F(1, 3), F(1, 3)))


def test_zero_component_forces_zero_density_in_forward_model() -> None:
    from bijux_pollenomics_dev.essd_reproduction.relative_density import (
        density_cover_bounds,
    )

    pollen = (F(0), F(1))
    response = (F(1), F(2))
    regional = (F(1), F(0))
    limit, bounds = density_cover_bounds(pollen, response, regional, F(0))
    assert limit == 0
    assert bounds == ((F(0), F(0)), (F(1), F(1)))
    cover = compatible_cover(pollen, response, regional, F(0))
    result = forward_deposition(
        [float(x) for x in cover], [0.0, 0.0], [[1.0, 2.0]], [1.0], [1.0, 1.0]
    )
    np.testing.assert_array_equal(result.pollen_fraction, [0.0, 1.0])
    with pytest.raises(ValueError, match="infeasible"):
        density_cover_bounds(pollen, response, regional, F(1, 10**12))
