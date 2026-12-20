"""Bound the represented-sample historical lake-annulus functional."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from fractions import Fraction
from hashlib import sha256
import json
import math
from typing import Protocol

import numpy as np
from numpy.typing import NDArray


class DistanceModel(Protocol):
    """A caller-supplied curve with the maintained prediction interface."""

    def predict(self, distance: object) -> object:
        """Evaluate the supplied represented distance or distance vector."""
        ...


@dataclass(frozen=True)
class Geometry:
    """Declared historical lake quadrature geometry in metres."""

    point_radius: float
    basin_diameter: float
    step: float
    cutoff: float


@dataclass(frozen=True)
class CurveReceipt:
    """Captured samples and separately evaluated endpoint values."""

    label: str
    geometry: Geometry
    radii: tuple[float, ...]
    values: tuple[float, ...]
    midpoint_weights: tuple[float, ...]
    area: float
    outer_distance: float
    outer_value: float
    cutoff_distance: float
    cutoff_value: float
    sha256: str


@dataclass(frozen=True)
class AnnulusBound:
    """Exact-real bound on captured values, excluding float execution error."""

    reference_sha256: str
    candidate_sha256: str
    reference: Fraction
    candidate: Fraction
    absolute_difference: Fraction
    upper_bound: Fraction
    area: Fraction


def _geometry(
    geometry: Geometry,
) -> tuple[NDArray[np.float64], NDArray[np.float64], float]:
    if type(geometry) is not Geometry or any(
        type(x) is not float or not math.isfinite(x)
        for x in (
            geometry.point_radius,
            geometry.basin_diameter,
            geometry.step,
            geometry.cutoff,
        )
    ):
        raise ValueError("Require finite binary64 geometry")
    r, radius, step = geometry.point_radius, geometry.basin_diameter / 2, geometry.step
    if not 0 < step <= r < radius or geometry.cutoff < 0:
        raise ValueError(
            "Require 0 < step <= point radius < basin radius and nonnegative cutoff"
        )
    if radius + r > 9990:
        raise ValueError("Historical grid exceeds the admitted bound")
    radii = np.arange(radius - r, 2 * radius + 1e-10, 2.0)
    if not 2 <= len(radii) <= 5000:
        raise ValueError("Historical grid exceeds the admitted bound")
    clipped = np.minimum(radii, radius + r)
    cosine = (clipped**2 + r**2 - radius**2) / (2 * clipped * r)
    outside = 1 - np.arccos(np.clip(cosine, -1, 1)) / np.pi
    weights = (outside[:-1] + outside[1:]) / 2
    area = float(np.pi * (r**2 - (r - step) ** 2))
    if not np.isfinite(weights).all() or not math.isfinite(area) or area <= 0:
        raise ValueError("Historical geometry is numerically unresolved")
    return radii, weights, area


def _payload(receipt: CurveReceipt) -> dict[str, object]:
    payload = asdict(receipt)
    del payload["sha256"]
    return payload


def _digest(payload: dict[str, object]) -> str:
    return sha256(
        json.dumps(
            payload, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def capture_curve(
    model: DistanceModel, geometry: Geometry, *, label: str
) -> CurveReceipt:
    """Capture one supplied curve on the maintained grid and endpoint calls."""
    if type(label) is not str or not label or label != label.strip():
        raise ValueError("Require a nonempty canonical curve label")
    radii, weights, area = _geometry(geometry)
    values = np.array(model.predict(radii.copy()), dtype=float, copy=True)
    outer_distance = geometry.basin_diameter
    outer_value = float(model.predict(outer_distance))  # type: ignore[arg-type]
    cutoff_value = float(model.predict(geometry.cutoff))  # type: ignore[arg-type]
    if (
        values.shape != radii.shape
        or not np.isfinite(values).all()
        or not all(math.isfinite(x) for x in (outer_value, cutoff_value))
    ):
        raise ValueError("Curve evaluation is nonfinite or has the wrong grid shape")
    receipt = CurveReceipt(
        label,
        geometry,
        tuple(map(float, radii)),
        tuple(map(float, values)),
        tuple(map(float, weights)),
        area,
        outer_distance,
        outer_value,
        geometry.cutoff,
        cutoff_value,
        "",
    )
    return replace(receipt, sha256=_digest(_payload(receipt)))


def compare(reference: CurveReceipt, candidate: CurveReceipt) -> AnnulusBound:
    """Bound the historical functional of two captured represented curves."""
    if (
        type(reference) is not CurveReceipt
        or type(candidate) is not CurveReceipt
        or reference.geometry != candidate.geometry
    ):
        raise ValueError("Curve geometry differs")
    radii, weights, area = _geometry(reference.geometry)
    for receipt in (reference, candidate):
        _geometry(receipt.geometry)
        if (
            type(receipt.label) is not str
            or not receipt.label
            or receipt.label != receipt.label.strip()
            or type(receipt.values) is not tuple
            or receipt.sha256 != _digest(_payload(receipt))
            or type(receipt.radii) is not tuple
            or any(type(x) is not float for x in receipt.radii)
            or receipt.radii != tuple(map(float, radii))
            or len(receipt.values) != len(radii)
            or type(receipt.midpoint_weights) is not tuple
            or any(type(x) is not float for x in receipt.midpoint_weights)
            or receipt.midpoint_weights != tuple(map(float, weights))
            or type(receipt.area) is not float
            or receipt.area != area
            or type(receipt.outer_distance) is not float
            or type(receipt.cutoff_distance) is not float
            or receipt.outer_distance != receipt.geometry.basin_diameter
            or receipt.cutoff_distance != receipt.geometry.cutoff
            or any(
                type(x) is not float or not math.isfinite(x)
                for x in (*receipt.values, receipt.outer_value, receipt.cutoff_value)
            )
        ):
            raise ValueError("Curve digest, grid or endpoint identity differs")
    f = tuple(Fraction.from_float(x) for x in reference.values)
    g = tuple(Fraction.from_float(x) for x in candidate.values)
    w = tuple(Fraction.from_float(x) for x in reference.midpoint_weights)
    area_q = Fraction.from_float(reference.area)
    end_f, end_g = map(
        Fraction.from_float, (reference.outer_value, candidate.outer_value)
    )
    cut_f, cut_g = map(
        Fraction.from_float, (reference.cutoff_value, candidate.cutoff_value)
    )

    def functional(
        values: tuple[Fraction, ...], end: Fraction, cutoff: Fraction
    ) -> Fraction:
        return area_q * (
            sum(
                (
                    abs(b - a) * weight
                    for a, b, weight in zip(values, values[1:], w, strict=False)
                ),
                Fraction(),
            )
            + end
            - cutoff
        )

    first, second = functional(f, end_f, cut_f), functional(g, end_g, cut_g)
    errors = tuple(abs(a - b) for a, b in zip(f, g, strict=True))
    bound = area_q * (
        sum(
            (
                abs(weight) * (left + right)
                for weight, left, right in zip(w, errors, errors[1:], strict=False)
            ),
            Fraction(),
        )
        + abs(end_f - end_g)
        + abs(cut_f - cut_g)
    )
    difference = abs(first - second)
    if difference > bound:
        raise ValueError("Internal represented-sample bound failed")
    return AnnulusBound(
        reference.sha256, candidate.sha256, first, second, difference, bound, area_q
    )
