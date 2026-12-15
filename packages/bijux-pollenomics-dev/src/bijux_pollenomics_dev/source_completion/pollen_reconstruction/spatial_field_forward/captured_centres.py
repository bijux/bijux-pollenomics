"""Bind captured centre weights to exact checker-verified planar fractions."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import Any

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.pointwise_field import (
    checked_pointwise_residual,
)


@dataclass(frozen=True)
class CentreWeightEvidence:
    """Exact differences from the saved binary floating-point centre weights."""

    source_sha256: str
    core: str
    taxon: str
    anchor_order: tuple[str, str]
    checked_weights: tuple[Fraction, Fraction]
    reported_weights: tuple[Fraction, Fraction]
    absolute_errors: tuple[Fraction, Fraction]


def _number(value: object) -> Fraction:
    if type(value) is int:
        return Fraction(value)
    if type(value) is float and math.isfinite(value):
        return Fraction.from_float(value)
    raise ValueError("Captured geometry values must be finite JSON numbers")


def captured_centre_evidence(
    raw: bytes,
    expected_sha256: str,
    cores: tuple[str, ...],
    taxa: tuple[str, ...],
    checker: Path,
) -> tuple[CentreWeightEvidence, ...]:
    """Compare saved weights with exact checked fractions from the same bytes.

    The caller supplies the source digest and expected population from its
    authority. This reports exact residuals; it sets no scientific tolerance
    and does not validate the coordinate projection or the float computation.
    """
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Captured result digest differs")
    if (
        len(cores) != 3
        or not taxa
        or any(type(name) is not str or not name for name in (*cores, *taxa))
        or len(set(cores)) != len(cores)
        or len(set(taxa)) != len(taxa)
    ):
        raise ValueError("Expected three unique cores and nonempty unique taxa")
    document: Any = json.loads(raw)
    if not isinstance(document, dict) or not isinstance(document.get("geometry"), list):
        raise ValueError("Captured geometry is missing")
    expected = {(core, taxon) for core in cores for taxon in taxa}
    seen: set[tuple[str, str]] = set()
    identities: dict[
        str, tuple[tuple[str, str], tuple[Fraction, ...], tuple[Fraction, ...]]
    ] = {}
    checked_by_core: dict[
        str, tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]
    ] = {}
    result: list[CentreWeightEvidence] = []
    for row in document["geometry"]:
        if not isinstance(row, dict):
            raise ValueError("Captured geometry row is invalid")
        core, taxon, order, points, weights = (
            row.get("core"),
            row.get("taxon"),
            row.get("anchor_order"),
            row.get("anchor_xy_m"),
            row.get("centre_weights"),
        )
        if type(core) is not str or type(taxon) is not str:
            raise ValueError("Captured core and taxon must be names")
        if (core, taxon) not in expected or (core, taxon) in seen:
            raise ValueError("Captured geometry population differs")
        if (
            not isinstance(order, list)
            or len(order) != 2
            or any(type(name) is not str for name in order)
            or order != [name for name in cores if name != core]
        ):
            raise ValueError("Captured anchor order differs")
        if (
            not isinstance(points, list)
            or len(points) != 2
            or any(not isinstance(point, list) or len(point) != 2 for point in points)
            or not isinstance(weights, list)
            or len(weights) != 2
        ):
            raise ValueError("Captured anchor coordinates or weights differ")
        coords = tuple(_number(value) for point in points for value in point)
        saved = tuple(_number(value) for value in weights)
        if any(value < 0 or value > 1 for value in saved):
            raise ValueError("Captured weights are outside the unit interval")
        key = (tuple(order), coords, saved)
        if core in identities and identities[core] != key:
            raise ValueError("Captured geometry differs between taxa")
        identities[core] = key
        if core not in checked_by_core:
            unit = math.lcm(*(value.denominator for value in coords))
            a = (int(coords[0] * unit), int(coords[1] * unit))
            b = (int(coords[2] * unit), int(coords[3] * unit))
            left, left_error = checked_pointwise_residual(
                a, b, (0, 0), 1, saved[0], checker
            )
            right, right_error = checked_pointwise_residual(
                b, a, (0, 0), 1, saved[1], checker
            )
            if left + right != 1:
                raise ValueError("Checked anchor weights do not partition unity")
            checked_by_core[core] = ((left, right), (left_error, right_error))
        checked, errors = checked_by_core[core]
        observed = (saved[0], saved[1])
        result.append(
            CentreWeightEvidence(
                source_sha256=expected_sha256,
                core=core,
                taxon=taxon,
                anchor_order=(order[0], order[1]),
                checked_weights=checked,
                reported_weights=observed,
                absolute_errors=errors,
            )
        )
        seen.add((core, taxon))
    if seen != expected:
        raise ValueError("Captured geometry population is incomplete")
    return tuple(result)
