"""Forward pollen deposition with homogeneous local vegetation across rings."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.results import ForwardResult
from bijux_pollenomics_lra.models.validation import (
    _refuse_lost_pollen_support,
    _reject_masked_values,
    matrix,
    vector,
)


def _inspectable_cover_source(value: object) -> np.ndarray:
    """Freeze unknown conversions once and refuse ambiguous zero support."""
    _reject_masked_values(value, "local_cover")
    trusted_container = type(value) in (
        list,
        tuple,
        np.ndarray,
        np.ma.MaskedArray,
        pd.Series,
        pd.Index,
        pd.RangeIndex,
        pd.arrays.NumpyExtensionArray,
    )
    try:
        if type(value) in (list, tuple):
            source = np.asarray(value, dtype=object)
        else:
            source = np.asarray(np.asarray(value), dtype=object)
        if (
            (
                isinstance(value, np.ndarray)
                and type(value).__array__ is np.ndarray.__array__
            )
            or (
                isinstance(value, pd.Series)
                and type(value).__array__ is pd.Series.__array__
            )
            or (
                isinstance(value, pd.Index)
                and type(value).__array__ is pd.Index.__array__
            )
        ):
            trusted_container = True
    except (TypeError, ValueError, OverflowError) as error:
        raise ValidationError("local_cover must contain numeric values") from error
    if source.ndim != 1 or source.size == 0:
        raise ValidationError("local_cover must be a non-empty one-dimensional vector")
    _refuse_lost_pollen_support(source, "local_cover")
    source = source.copy()
    for index, item in enumerate(source):
        if type(item) in (int, float, bool, str, bytes, Decimal, Fraction) or (
            isinstance(item, np.generic) and type(item) is item.dtype.type
        ):
            continue
        try:
            frozen = float(item)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValidationError("local_cover must contain numeric values") from error
        if frozen == 0:
            raise ValidationError("local_cover has uninspectable zero support")
        source[index] = frozen
    result = vector(source, "local_cover", nonnegative=True)
    if not trusted_container and np.any(result == 0):
        raise ValidationError("local_cover container has uninspectable zero support")
    return result


def _refuse_inexact_subnormal_products(
    first: np.ndarray,
    second: np.ndarray,
    product: np.ndarray,
    active: np.ndarray,
    *,
    label: str = "Forward deposition",
) -> None:
    """Refuse lost precision only where a nonzero product is used downstream."""
    first, second, active = np.broadcast_arrays(first, second, active)
    candidate = (
        active & np.isfinite(product) & (np.abs(product) <= np.finfo(float).tiny)
    )
    for index in zip(*np.nonzero(candidate), strict=True):
        exact = Fraction.from_float(float(first[index])) * Fraction.from_float(
            float(second[index])
        )
        if exact != Fraction.from_float(float(product[index])):
            raise ValidationError(f"{label} has inexact underflow")


def _refuse_lost_quotient_support(
    numerators: np.ndarray, denominator: float, quotients: np.ndarray
) -> None:
    """Refuse a nonzero finite numerator that normalization rounds to zero."""
    if not np.isfinite(denominator) or denominator == 0:
        return
    candidate = (
        (numerators != 0)
        & np.isfinite(numerators)
        & np.isfinite(quotients)
        & (quotients == 0)
    )
    if np.any(candidate):
        raise ValidationError("Forward pollen normalization has inexact underflow")


def _divide_checked(numerators: np.ndarray, denominator: float) -> np.ndarray:
    """Preserve ordinary division and inspect an inexact underflow if signaled."""
    try:
        with np.errstate(under="raise"):
            return np.asarray(numerators / denominator)
    except FloatingPointError:
        with np.errstate(under="ignore"):
            result = np.asarray(numerators / denominator)
        _refuse_lost_quotient_support(numerators, denominator, result)
        return result


def _normalize_overflowing_positive(values: np.ndarray) -> np.ndarray:
    """Normalize finite nonnegative masses whose binary64 sum overflows."""
    try:
        with np.errstate(under="raise"):
            scaled = values / values.max()
            return np.asarray(scaled / scaled.sum())
    except FloatingPointError:
        exact = [Fraction.from_float(float(value)) for value in values]
        exact_mass = sum(exact, Fraction())
        normalized = np.array([float(value / exact_mass) for value in exact])
        if any(
            value > 0 and result == 0
            for value, result in zip(exact, normalized, strict=True)
        ):
            raise ValidationError(
                "Forward pollen normalization has inexact underflow"
            ) from None
        return normalized


def _deposition_components(
    cover: np.ndarray,
    regional: np.ndarray,
    kernels: np.ndarray,
    fractions: np.ndarray,
    productivity: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Shared equation after the profile-specific caller validates its inputs."""
    try:
        with np.errstate(under="raise"):
            weights = cover * productivity
            weighted = kernels * weights[None, :]
            contributions = weighted * fractions[:, None]
    except FloatingPointError:
        with np.errstate(under="ignore"):
            weights = cover * productivity
            weighted = kernels * weights[None, :]
            contributions = weighted * fractions[:, None]
        active = (
            (kernels != 0)
            & np.isfinite(kernels)
            & (fractions[:, None] != 0)
            & np.isfinite(fractions[:, None])
            & (cover[None, :] != 0)
            & np.isfinite(cover[None, :])
            & (productivity[None, :] != 0)
            & np.isfinite(productivity[None, :])
        )
        _refuse_inexact_subnormal_products(
            cover, productivity, weights, active.any(axis=0)
        )
        _refuse_inexact_subnormal_products(kernels, weights[None, :], weighted, active)
        _refuse_inexact_subnormal_products(
            weighted, fractions[:, None], contributions, active
        )
    local = np.sum(contributions, axis=0)
    return local, local + regional


def forward_deposition(
    local_cover: object,
    regional_deposition: object,
    local_k: object,
    terrestrial_fraction: object,
    ppe: object,
) -> ForwardResult:
    """Predict pollen fractions using the explicit DISQOVER homogeneous profile.

    Cover is a closed taxon fraction vector, never percentages. Its source
    values must retain an inspectable zero/nonzero identity. Opaque values that
    convert to zero, and opaque containers with zero entries, are refused.
    Other custom values are converted once. Regional input
    is already PPE-weighted pollen deposition, in the same arbitrary deposition
    units as the local kernel. Every ring uses the same local cover vector.
    Inputs are not mutated; result arrays have independent immutable backing.
    The host retains the taxon order, time support and source identities.
    """
    cover = _inspectable_cover_source(local_cover)
    regional = vector(regional_deposition, "regional_deposition", nonnegative=True)
    productivity = vector(ppe, "ppe", positive=True)
    kernels = matrix(local_k, "local_k", nonnegative=True)
    fractions = vector(terrestrial_fraction, "terrestrial_fraction", nonnegative=True)
    if regional.shape != cover.shape or productivity.shape != cover.shape:
        raise ValidationError(
            "Forward cover, regional deposition and PPE taxon dimensions must match"
        )
    if kernels.shape != (fractions.size, cover.size):
        raise ValidationError("Forward local_k must have exactly (rings, taxa) shape")
    if np.any(fractions > 1):
        raise ValidationError("terrestrial_fraction must lie in [0, 1]")
    if not np.isclose(cover.sum(), 1.0, rtol=0, atol=1e-12):
        raise ValidationError("local_cover must sum to one as fractions")
    local, total = _deposition_components(
        cover, regional, kernels, fractions, productivity
    )
    if not np.isfinite(total).all():
        raise ValidationError("Forward deposition has nonfinite or zero total mass")
    with np.errstate(over="ignore"):
        mass = total.sum()
    if mass <= 0:
        raise ValidationError("Forward deposition has nonfinite or zero total mass")
    if np.isfinite(mass):
        pollen_fraction = _divide_checked(total, float(mass))
    else:
        # Finite taxon masses can overflow only their aggregate. A common unit
        # change preserves composition and the inspectable original masses.
        pollen_fraction = _normalize_overflowing_positive(total)
    return ForwardResult(
        pollen_fraction=pollen_fraction,
        local_deposition=local,
        regional_deposition=regional,
        total_deposition=total,
    )
