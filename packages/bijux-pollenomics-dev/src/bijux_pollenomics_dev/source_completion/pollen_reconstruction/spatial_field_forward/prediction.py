"""Predict a held place from two other count panels and count-free geometry."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict
from decimal import Decimal
from fractions import Fraction
import math
from numbers import Real
from typing import Any, cast

import numpy as np

from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)
from bijux_pollenomics_lra.reconstruction.forward import forward_deposition

from .inputs import SourcePanel, TargetGeometry
from .sources import FAMILIES, require


def close(values: list[float]) -> list[float]:
    """Close finite nonnegative deposition without replacing an absent axis."""
    require(
        all(math.isfinite(x) and x >= 0 for x in values) and math.fsum(values) > 0,
        "Invalid deposition composition",
    )
    total = math.fsum(values)
    return [x / total for x in values]


def _represented(value: object) -> Fraction:
    """Read one finite nonnegative represented number without rounding it."""
    if isinstance(value, bool):
        raise ValueError("Invalid mass interval")
    try:
        if isinstance(value, (int, np.integer)):
            number = Fraction(int(value))
        elif isinstance(value, (Real, Decimal)):
            numerator, denominator = cast(Any, value).as_integer_ratio()
            number = Fraction(int(numerator), int(denominator))
        else:
            raise ValueError("Invalid mass interval")
    except (
        AttributeError,
        TypeError,
        ValueError,
        OverflowError,
        ZeroDivisionError,
    ) as error:
        raise ValueError("Invalid mass interval") from error
    require(number >= 0, "Invalid mass interval")
    return number


def _outward(value: Fraction, *, upper: bool) -> float:
    """Round an exact unit-interval rational in the requested direction."""
    rounded = float(value)
    represented = Fraction.from_float(rounded)
    if (upper and represented < value) or (not upper and represented > value):
        rounded = math.nextafter(rounded, math.inf if upper else -math.inf)
    return rounded


def normalized_bounds(mass: Sequence[Sequence[object]]) -> list[list[float]]:
    """Enclose exact ratios of represented mass; refuse any possible zero total."""
    try:
        shape_valid = len(mass) == 2 and all(len(interval) == 2 for interval in mass)
    except TypeError as error:
        raise ValueError("Invalid mass interval") from error
    require(shape_valid, "Invalid mass interval")
    exact = [[_represented(value) for value in interval] for interval in mass]
    require(all(low <= high for low, high in exact), "Invalid mass interval")
    require(exact[0][0] + exact[1][0] > 0, "Undefined zero-total realization")
    first_low = exact[0][0] / (exact[0][0] + exact[1][1])
    first_high = exact[0][1] / (exact[0][1] + exact[1][0])
    second_low = exact[1][0] / (exact[1][0] + exact[0][1])
    second_high = exact[1][1] / (exact[1][1] + exact[0][0])
    return [
        [_outward(first_low, upper=False), _outward(first_high, upper=True)],
        [_outward(second_low, upper=False), _outward(second_high, upper=True)],
    ]


def predict(
    target: TargetGeometry,
    anchors: tuple[SourcePanel, SourcePanel],
    geometry: dict[str, Any],
    homogeneous: dict[str, list[float]],
    ppe: list[float],
    *,
    forward_model: Callable[..., Any] = forward_deposition,
    structured_refusals: bool = False,
) -> dict[str, Any]:
    """Predict without accepting target outcomes at this boundary."""
    require(
        target.core == geometry["core"]
        and [a.core for a in anchors] == geometry["anchor_order"],
        "Geometry/anchor identities differ",
    )
    require(
        all(a.site_id != target.site_id and a.window == target.window for a in anchors)
        and len({a.site_id for a in anchors}) == 2,
        "Held place entered its own training set",
    )
    training = []
    pollen = [close(list(a.counts)) for a in anchors]
    for anchor, fraction in zip(anchors, pollen, strict=True):
        training.append({**asdict(anchor), "pollen_fraction": fraction})
    weights = geometry["centre_weights"]
    direct = [math.fsum(weights[s] * pollen[s][i] for s in range(2)) for i in range(2)]
    families: dict[str, Any] = {
        FAMILIES[0]: {
            "status": "predicted",
            "pollen_fraction": direct,
            "prediction_bounds": [[v, v] for v in direct],
        }
    }
    try:
        require(
            target.core in homogeneous and all(a.core in homogeneous for a in anchors),
            "A required homogeneous receiver geometry was refused",
        )
        covers = []
        for anchor, record in zip(anchors, training, strict=True):
            factors = homogeneous[anchor.core]
            cover = fixed_site_cover_covariance(
                np.array([anchor.counts]),
                np.array([factors]),
                np.array(ppe),
                np.zeros((2, 2)),
                taxon_measured=np.ones((1, 2), dtype=bool),
            ).cover.tolist()
            covers.append(cover)
            record.update(cover=cover, homogeneous_factors=factors)
        target_k = homogeneous[target.core]
        centre_cover = [
            math.fsum(weights[s] * covers[s][i] for s in range(2)) for i in range(2)
        ]
        centre = forward_model(
            centre_cover, [0.0, 0.0], [target_k], [1.0], ppe
        ).pollen_fraction.tolist()
        families[FAMILIES[1]] = {
            "status": "predicted",
            "pollen_fraction": centre,
            "prediction_bounds": [[v, v] for v in centre],
        }
        require(
            geometry["status"] == "qualified", "Weighted spatial geometry was refused"
        )
        weighted_factors = [t["primary"]["anchor_factors"] for t in geometry["taxa"]]
        deposition = [
            forward_model(
                covers[s],
                [0.0, 0.0],
                [[weighted_factors[i][s] for i in range(2)]],
                [1.0],
                ppe,
            ).total_deposition.tolist()
            for s in range(2)
        ]
        spatial = close([math.fsum(d[i] for d in deposition) for i in range(2)])
        intervals = []
        point_factors_within_bounds = True
        for i, taxon in enumerate(geometry["taxa"]):
            bounds = taxon["step_bounds"]["anchor_factor_bounds"]
            require(
                len(bounds) == 2 and all(len(pair) == 2 for pair in bounds),
                "Invalid anchor factor bounds",
            )
            require(
                all(_represented(pair[0]) <= _represented(pair[1]) for pair in bounds),
                "Invalid anchor factor bounds",
            )
            require(len(weighted_factors[i]) == 2, "Invalid point anchor factors")
            point_factors_within_bounds &= all(
                _represented(bounds[s][0])
                <= _represented(weighted_factors[i][s])
                <= _represented(bounds[s][1])
                for s in range(2)
            )
            intervals.append(
                [
                    _represented(ppe[i])
                    * sum(
                        _represented(bounds[s][end]) * _represented(covers[s][i])
                        for s in range(2)
                    )
                    for end in range(2)
                ]
            )
        bounds = normalized_bounds(intervals)
        # Include the independently rounded forward point as well as exact extrema.
        for interval, point in zip(bounds, spatial, strict=True):
            interval[0] = min(interval[0], point)
            interval[1] = max(interval[1], point)
        families[FAMILIES[2]] = {
            "status": "predicted",
            "pollen_fraction": spatial,
            "prediction_bounds": bounds,
            "point_factors_within_bounds": point_factors_within_bounds,
        }
    except (ValueError, ArithmeticError) as error:
        for family in FAMILIES[1:]:
            refusal = {
                "status": "refused_prediction",
                "reason": f"{type(error).__name__}: {error}",
            }
            if structured_refusals:
                code = getattr(error, "reason_code", "prediction_refused")
                refusal["reason_code"] = (
                    code if type(code) is str and code else "prediction_refused"
                )
            families.setdefault(family, refusal)
    return {
        "context_id": f"{target.core}:{target.window[0]}:{target.window[1]}",
        "target": asdict(target),
        "training": training,
        "geometry_core": target.core,
        "families": families,
    }
