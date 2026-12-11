"""Independent continuous and controlled-grid checks of the source lake kernel.

The same source-fitted Hermite curve is held fixed. This module does not call
its lake-integral implementation: it integrates the curve derivative over
receiver and travel radii with Gauss-Legendre nodes.
"""

from functools import lru_cache

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.interpolate import CubicHermiteSpline

from bijux_pollenomics_lra.dispersal.kernels import _distance_model


@lru_cache(maxsize=16)
def _nodes(count: int) -> tuple[np.ndarray, np.ndarray]:
    return leggauss(count)


def _inner_integral(
    spline: CubicHermiteSpline, radius: float, receiver: np.ndarray, nodes: int
) -> np.ndarray:
    """Integrate geometry-weighted absolute curve derivative at receiver radii."""
    points, weights = _nodes(nodes)
    r = receiver[:, None]
    distances = radius - r + r * (points[None, :] + 1)
    cosine = (distances**2 + r**2 - radius**2) / (2 * distances * r)
    outside = 1 - np.arccos(np.clip(cosine, -1, 1)) / np.pi
    derivative = spline.derivative()
    inner = np.sum(
        r * weights[None, :] * np.abs(derivative(distances)) * outside, axis=1
    )
    tail_start = radius + r
    tail = tail_start + (radius - r) * (points[None, :] + 1) / 2
    inner += np.sum(
        (radius - r) * weights[None, :] / 2 * np.abs(derivative(tail)), axis=1
    )
    return np.asarray(inner, dtype=float)


@lru_cache(maxsize=32)
def continuous_reference(
    speed: float, diameter: float, *, radial_nodes: int, distance_nodes: int
) -> float:
    """Integrate the declared fitted curve over the complete lake radius."""
    model = _distance_model(speed, "gpm neutral", 3.0)
    spline = CubicHermiteSpline(model.vertices, model.values, model.derivatives)
    radius = diameter / 2
    nodes, weights = _nodes(radial_nodes)
    receiver = radius * (nodes + 1) / 2
    inner = _inner_integral(spline, radius, receiver, distance_nodes)
    inner += float(spline(2 * radius) - spline(100_000))
    return float(np.sum(weights * receiver * inner) / radius)


def controlled_grid(
    speed: float,
    diameter: float,
    *,
    outer_step: float,
    continuous_inner_nodes: int | None,
) -> tuple[float, float]:
    """Evaluate a declared radial grid and return last-radius and full-area values."""
    model = _distance_model(speed, "gpm neutral", 3.0)
    spline = CubicHermiteSpline(model.vertices, model.values, model.derivatives)
    radius = diameter / 2
    receiver = np.arange(outer_step, radius - 1 + 1e-10, outer_step, dtype=float)
    if receiver.size == 0:
        raise ValueError("No radial grid points")
    if continuous_inner_nodes is None:
        totals = []
        for r in receiver:
            distance = np.arange(radius - r, 2 * radius + 1e-10, 2.0)
            clipped = np.minimum(distance, radius + r)
            cosine = (clipped**2 + r**2 - radius**2) / (2 * clipped * r)
            outside = 1 - np.arccos(np.clip(cosine, -1, 1)) / np.pi
            airborne = spline(distance)
            totals.append(
                np.sum(np.abs(np.diff(airborne)) * (outside[:-1] + outside[1:]) / 2)
            )
        inner = np.asarray(totals)
    else:
        inner = _inner_integral(spline, radius, receiver, continuous_inner_nodes)
    inner += float(spline(2 * radius) - spline(100_000))
    area_weights = receiver**2 - (receiver - outer_step) ** 2
    weighted = float(np.sum(inner * area_weights))
    return weighted / receiver[-1] ** 2, weighted / radius**2


def main() -> None:
    from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK

    for diameter in (1999.0, 2000.0, 2001.0):
        source_factors = []
        reference_factors = []
        for speed in (0.01, 0.03, 0.06):
            step = 10.0 if diameter >= 2000 else 2.0
            source = DispersalFactorK(speed, "lake", diameter, "gpm neutral", 100_000)
            replay, full_area = controlled_grid(
                speed, diameter, outer_step=step, continuous_inner_nodes=None
            )
            _, fine_outer = controlled_grid(
                speed, diameter, outer_step=1.0, continuous_inner_nodes=None
            )
            _, fine_inner = controlled_grid(
                speed, diameter, outer_step=1.0, continuous_inner_nodes=2048
            )
            low = continuous_reference(
                speed, diameter, radial_nodes=512, distance_nodes=1024
            )
            high = continuous_reference(
                speed, diameter, radial_nodes=1024, distance_nodes=2048
            )
            source_factors.append(source)
            reference_factors.append(high)
            print(
                f"{diameter:g},{speed:g},{source:.12g},{replay:.12g},{full_area:.12g},{fine_outer:.12g},{fine_inner:.12g},{low:.12g},{high:.12g}",
                flush=True,
            )
        for name, factors in (
            ("source", source_factors),
            ("continuous", reference_factors),
        ):
            weights = np.array([30.0, 40.0, 30.0]) / np.asarray(factors)
            cover = 100 * weights / weights.sum()
            print(
                f"cover,{diameter:g},{name},"
                + ",".join(f"{value:.12g}" for value in cover),
                flush=True,
            )
    for diameter in (500.0, 10000.0):
        for speed in (0.01, 0.03, 0.06):
            source = DispersalFactorK(speed, "lake", diameter, "gpm neutral", 100_000)
            lower = continuous_reference(
                speed, diameter, radial_nodes=512, distance_nodes=1024
            )
            higher = continuous_reference(
                speed, diameter, radial_nodes=1024, distance_nodes=2048
            )
            print(
                f"representative,{diameter:g},{speed:g},{source:.12g},{lower:.12g},{higher:.12g}",
                flush=True,
            )


if __name__ == "__main__":
    main()
