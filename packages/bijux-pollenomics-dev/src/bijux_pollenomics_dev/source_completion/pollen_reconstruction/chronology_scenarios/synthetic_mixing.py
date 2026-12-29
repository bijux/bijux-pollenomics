"""Exercise a hypothetical depth-mixing kernel without estimating real cores."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import math
from typing import Any


def mix_layers(
    depths_cm: Sequence[float],
    values: Sequence[float],
    radius_cm: float,
    *,
    hiatus_after: Sequence[int] = (),
    surface_depth_cm: float | None = None,
) -> tuple[float, ...]:
    """Apply an equal-layer triangular kernel inside declared hiatus segments.

    Depths are strictly increasing layer centres. This discrete exercise is not
    a mass-conserving sediment-transport model and supplies no evidence for a
    real core. Row normalization does not preserve the sum at boundaries.
    """
    if len(depths_cm) != len(values) or not depths_cm:
        raise ValueError("Synthetic depth and value rosters must be equal and nonempty")
    if (
        type(radius_cm) not in (int, float)
        or not math.isfinite(radius_cm)
        or radius_cm < 0
    ):
        raise ValueError("Synthetic mixing radius must be finite and nonnegative")
    if surface_depth_cm is not None and (
        type(surface_depth_cm) not in (int, float)
        or not math.isfinite(surface_depth_cm)
        or surface_depth_cm < 0
    ):
        raise ValueError("Synthetic surface-layer depth must be finite and nonnegative")
    if any(
        type(depth) not in (int, float) or not math.isfinite(depth) or depth < 0
        for depth in depths_cm
    ) or any(
        right <= left for left, right in zip(depths_cm, depths_cm[1:], strict=False)
    ):
        raise ValueError(
            "Synthetic layer depths must be finite and strictly increasing"
        )
    if any(
        type(value) not in (int, float)
        or not math.isfinite(value)
        or not 0 <= value <= 1
        for value in values
    ):
        raise ValueError("Synthetic indicator values must be finite fractions")
    if len(set(hiatus_after)) != len(hiatus_after) or any(
        type(index) is not int or index < 0 or index >= len(values) - 1
        for index in hiatus_after
    ):
        raise ValueError("Synthetic hiatuses must identify distinct layer boundaries")
    if radius_cm == 0:
        return tuple(values)
    segments = [
        sum(boundary < index for boundary in hiatus_after)
        for index in range(len(values))
    ]
    result = []
    for index, depth in enumerate(depths_cm):
        if surface_depth_cm is not None and depth > surface_depth_cm:
            result.append(values[index])
            continue
        weighted = [
            (max(0.0, 1.0 - abs(depth - other) / radius_cm), value)
            for other, value, segment in zip(depths_cm, values, segments, strict=True)
            if segment == segments[index]
            and (surface_depth_cm is None or other <= surface_depth_cm)
        ]
        total = sum(weight for weight, _value in weighted)
        result.append(sum(weight * value for weight, value in weighted) / total)
    return tuple(result)


def synthetic_control() -> dict[str, Any]:
    """Contrast two invented accumulation rates and one blocking hiatus."""
    ages_years = tuple(range(9))
    source = (0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0, 1.0)
    radius = 0.25
    scenarios = []
    for label, accumulation in (("slower", 0.1), ("faster", 0.2)):
        depths = tuple(age * accumulation for age in ages_years)
        zero = mix_layers(depths, source, 0.0)
        mixed = mix_layers(depths, source, radius, surface_depth_cm=1.0)
        blocked = mix_layers(
            depths, source, radius, hiatus_after=(3,), surface_depth_cm=1.0
        )
        scenarios.append(
            {
                "synthetic_core": label,
                "accumulation_cm_per_year": accumulation,
                "depth_centres_cm": list(depths),
                "zero_mixing": list(zero),
                "mixed_surface_layer": list(mixed),
                "hiatus_after_layer": 3,
                "mixed_with_hiatus": list(blocked),
                "transition_jump_before": source[4] - source[3],
                "transition_jump_after": mixed[4] - mixed[3],
            }
        )
    return {
        "status": "synthetic_control_not_real_core_evidence",
        "method": "equal-layer discrete triangular depth kernel; normalization within hiatus-separated segments",
        "mixing_radius_cm": radius,
        "surface_layer_depth_cm": 1.0,
        "synthetic_source": list(source),
        "synthetic_ages_years": list(ages_years),
        "scenarios": scenarios,
        "limits": "invented depth-age relationship and values; not mass-conserving sediment transport; no source calibration, measured mixing or ecological reconstruction",
    }


def physical_evidence_refusals(
    samples: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Account for sample-bearing dataset owners without inventing evidence."""
    owners: dict[str, tuple[str, str, str]] = {}
    for row in samples:
        dataset = row["dataset_id"]
        owner = (row["site_id"], row["collection_unit_id"], row["country_code"])
        if dataset in owners and owners[dataset] != owner:
            raise ValueError("Synthetic-control source dataset has inconsistent owners")
        owners[dataset] = owner
    return [
        {
            "dataset_id": dataset,
            "site_id": site,
            "collection_unit_id": unit,
            "country_code": country,
            "status": "not_assessed_no_qualified_physical_inputs_supplied",
            "required_evidence": [
                "same physical core and sampled depth interval",
                "surface datum and dated accumulation relation",
                "independent mixing or preservation and hiatus evidence",
            ],
        }
        for dataset, (site, unit, country) in sorted(owners.items())
    ]
