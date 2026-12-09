"""Conditional local likelihood fits with one PPE vector shared across regions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.dispersal.rounding import r_round
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    _reject_masked_values,
    integer,
    matrix,
    vector,
)
from bijux_pollenomics_lra.reconstruction.draws import rnorm_reveals
from bijux_pollenomics_lra.reconstruction.forward import forward_deposition
from bijux_pollenomics_lra.reconstruction.likelihood.homogeneous_likelihood import (
    DEFAULT_MAX_MATRIX_BYTES,
    HomogeneousLikelihoodFit,
    _admit_matrix,
    _refuse_lost_source_support,
    fit_homogeneous_likelihood,
)


@dataclass(frozen=True, slots=True)
class SharedPpeLikelihoodResult:
    """Nominal row followed by stochastic rows on one fixed taxon axis."""

    ppe_draws: np.ndarray
    regional_cover: np.ndarray
    local_cover: np.ndarray
    fits: tuple[HomogeneousLikelihoodFit, ...]
    forward_max_abs: np.ndarray


def _vector(value: object, name: str, size: int | None = None) -> np.ndarray:
    result = vector(value, name)
    if size is not None and result.size != size:
        raise ValidationError(f"{name} differs from the taxon axis")
    return result.copy()


def _snapshot_uncertainty(value: object, shape: tuple[int, ...]) -> tuple[object, bool]:
    """Detach known containers within a bounded, cycle-aware traversal."""
    known = (
        list,
        tuple,
        np.ndarray,
        np.ma.MaskedArray,
        pd.Series,
        pd.DataFrame,
        pd.Index,
        pd.arrays.NumpyExtensionArray,
    )
    if type(value) not in known:
        return value, False
    if type(value) in (list, tuple):
        if len(cast(Any, value)) != shape[0]:
            return value, False
    elif getattr(value, "shape", None) != shape:
        return value, False

    remaining = max(1024, int(np.prod(shape)) * 64)
    remaining_bytes = remaining * 8
    active: set[int] = set()

    def detach(item: object, depth: int) -> object:
        nonlocal remaining, remaining_bytes
        remaining -= 1
        if remaining < 0 or depth > 64:
            raise ValidationError(
                "Uncertainty source exceeds snapshot traversal budget"
            )
        if type(item) not in known:
            return item
        identity = id(item)
        if identity in active:
            raise ValidationError("Uncertainty source contains a cycle")
        active.add(identity)
        known_item = cast(Any, item)
        try:
            if type(item) in (list, tuple):
                children = [detach(child, depth + 1) for child in known_item]
                return children if type(item) is list else tuple(children)
            if type(item) in (pd.Series, pd.DataFrame):
                usage = known_item.memory_usage(index=False, deep=False)
                byte_count = (
                    int(usage.sum()) if isinstance(usage, pd.Series) else int(usage)
                )
            else:
                byte_count = int(known_item.nbytes)
            remaining_bytes -= byte_count
            if remaining_bytes < 0:
                raise ValidationError(
                    "Uncertainty source exceeds snapshot traversal budget"
                )
            if type(item) in (
                pd.Series,
                pd.DataFrame,
                pd.Index,
                pd.arrays.NumpyExtensionArray,
            ):
                array = known_item.to_numpy(copy=True)
            else:
                array = known_item.copy()
            if array.dtype.kind == "O":
                cells = array.data if type(array) is np.ma.MaskedArray else array
                for index in np.ndindex(array.shape):
                    cells[index] = detach(cells[index], depth + 1)
            return array
        finally:
            active.remove(identity)

    return detach(value, 0), True


def _axis_hint(value: object) -> int | None:
    """Read the size of recognized containers without coercing their elements."""
    if isinstance(
        value,
        (
            list,
            tuple,
            np.ndarray,
            pd.Series,
            pd.DataFrame,
            pd.Index,
            pd.arrays.NumpyExtensionArray,
        ),
    ) and type(value) in (
        list,
        tuple,
        np.ndarray,
        np.ma.MaskedArray,
        pd.Series,
        pd.DataFrame,
        pd.Index,
        pd.arrays.NumpyExtensionArray,
    ):
        try:
            return len(value)
        except TypeError:
            return None
    return None


def _inspect_uncertainty(value: object, name: str) -> None:
    """Refuse masked and detectable underflow before opaque conversion."""
    _reject_masked_values(value, name)
    try:
        _refuse_lost_source_support(value, name)
    except (TypeError, ValueError, OverflowError) as error:
        if isinstance(error, ValidationError):
            raise
        raise ValidationError(
            f"{name} must contain numeric values representable as floats"
        ) from error


def fit_shared_ppe_likelihood(
    regional_counts: object,
    local_counts: object,
    ppe_mean: object,
    ppe_sd: object,
    ppe_covariance: object,
    regional_kernel: object,
    local_kernels: object,
    terrestrial_fractions: object,
    *,
    draws: int,
    seed: int,
    max_attempts: int = 100_000,
    gap_tolerance: float = 1e-7,
    max_steps: int = 10_000,
    max_condition_number: float = 1e12,
    max_matrix_bytes: int = DEFAULT_MAX_MATRIX_BYTES,
) -> SharedPpeLikelihoodResult:
    """Propagate diagonal PPE uncertainty through fixed regional and local inputs.

    The first row is the nominal mean, never a random draw. Stochastic rows use
    source-compatible whole-vector normal rejection under a declared diagonal
    covariance. The supplied SD must agree with that diagonal; this function
    cannot represent cross-taxon PPE covariance. Regional percentages use three
    decimal places before conversion to fractions, so their row sums may differ
    slightly from one. Every draw uses its own PPE vector for both regional
    cover and local/background deposition. The first local kernel row defines
    the homogeneous local domain; all remaining rows define background. The
    caller owns source identity, time support, geometry and taxon alignment.

    Regional and local counts are nonnegative integer-valued numbers, each
    with positive aggregate mass below 2**53. This numerical domain preserves
    exact integer counts and their denominators in binary64; it is separate
    from the homogeneous point estimator's broader fractional-weight domain.
    Detectable nonzero uncertainty rounded to zero is refused before sampling;
    precision of opaque float-convertible values is not source-certified.
    ``max_matrix_bytes`` limits each constructed dense matrix from taxon,
    draw and background-ring axes. It excludes input conversion, solver
    workspace and total memory and does not impose a biological limit.
    """
    max_matrix_bytes = integer(max_matrix_bytes, "max_matrix_bytes", minimum=1)
    if (
        type(draws) is not int
        or not 2 <= draws <= 10_000
        or type(seed) is not int
        or seed < 0
        or type(max_attempts) is not int
        or not 1 <= max_attempts <= 100_000
    ):
        raise ValidationError(
            "Shared-PPE draws, nonnegative seed and positive capped attempts "
            "must be explicit integers"
        )
    # Snapshot each recognizable uncertainty input before any opaque scalar
    # in the nominal axis can mutate it. Bound each candidate by the same
    # covariance and draw limits before allocating copies.
    sd_hint = _axis_hint(ppe_sd)
    covariance_hint = _axis_hint(ppe_covariance)
    sd_source, sd_inspectable = ppe_sd, False
    covariance_source, covariance_inspectable = ppe_covariance, False
    if (
        sd_hint is not None
        and sd_hint >= 2
        and sd_hint * sd_hint * 8 <= max_matrix_bytes
        and draws * sd_hint * 8 <= max_matrix_bytes
    ):
        sd_source, sd_inspectable = _snapshot_uncertainty(ppe_sd, (sd_hint,))
    if (
        covariance_hint is not None
        and covariance_hint >= 2
        and covariance_hint * covariance_hint * 8 <= max_matrix_bytes
        and draws * covariance_hint * 8 <= max_matrix_bytes
    ):
        covariance_source, covariance_inspectable = _snapshot_uncertainty(
            ppe_covariance, (covariance_hint, covariance_hint)
        )
    means = _vector(ppe_mean, "ppe_mean")
    size = means.size
    if size < 2 or np.any(means <= 0):
        raise ValidationError("Nominal PPE must be positive on at least two taxa")
    _admit_matrix(size, size, max_matrix_bytes, "Shared-PPE covariance")
    _admit_matrix(draws, size, max_matrix_bytes, "Shared-PPE draws")
    if sd_hint != size:
        sd_source, sd_inspectable = ppe_sd, False
    if covariance_hint != size:
        covariance_source, covariance_inspectable = ppe_covariance, False
    if sd_inspectable:
        _inspect_uncertainty(sd_source, "ppe_sd")
    sds = _vector(sd_source, "ppe_sd", size)
    if np.any(sds < 0):
        raise ValidationError("PPE standard deviations cannot be negative")
    with np.errstate(over="ignore", invalid="ignore"):
        variances = sds * sds
    if not np.isfinite(variances).all():
        raise ValidationError("PPE variances must be finite")
    if np.any((sds > 0) & (variances == 0)):
        raise ValidationError(
            "Positive PPE variance underflows; rescale PPE and covariance units",
            reason_code="ppe_variance_not_representable",
        )
    if covariance_inspectable:
        _inspect_uncertainty(covariance_source, "ppe_covariance")
    covariance = matrix(covariance_source, "ppe_covariance")
    if (
        covariance.shape != (size, size)
        or not np.isfinite(covariance).all()
        or not np.array_equal(covariance, covariance.T)
        or np.any(np.diag(covariance) < 0)
        or np.count_nonzero(covariance - np.diag(np.diag(covariance))) != 0
        or not np.allclose(np.diag(covariance), variances, rtol=1e-12, atol=0)
    ):
        raise ValidationError("Shared-PPE helper requires declared diagonal covariance")
    regional_n = _vector(regional_counts, "regional_counts", size)
    local_n = _vector(local_counts, "local_counts", size)
    for name, counts in (("regional_counts", regional_n), ("local_counts", local_n)):
        with np.errstate(over="ignore", invalid="ignore"):
            mass = float(counts.sum())
        if (
            np.any(counts < 0)
            or not np.array_equal(counts, np.floor(counts))
            or not np.isfinite(mass)
            or mass <= 0
        ):
            raise ValidationError(f"{name} must have finite positive integer mass")
        if np.any(counts >= 2**53) or mass >= 2**53:
            raise ValidationError(
                f"{name} integer counts and aggregate mass must be below 2**53",
                reason_code="count_precision_exceeded",
            )
    regional_k = _vector(regional_kernel, "regional_kernel", size)
    local_k = matrix(local_kernels, "local_kernels")
    fractions = _vector(terrestrial_fractions, "terrestrial_fractions")
    if (
        np.any(regional_k <= 0)
        or local_k.ndim != 2
        or local_k.shape != (fractions.size, size)
        or fractions.size < 2
        or not np.isfinite(local_k).all()
        or np.any(local_k < 0)
        or np.any(fractions < 0)
        or np.any(fractions > 1)
    ):
        raise ValidationError("Shared-PPE kernels or terrestrial fractions differ")
    _admit_matrix(fractions.size - 1, size, max_matrix_bytes, "Shared-PPE background")
    local_weight = np.sum(local_k[:1] * fractions[:1, None], axis=0)
    background_weight = np.sum(local_k[1:] * fractions[1:, None], axis=0)
    if (
        not np.isfinite(local_weight).all()
        or not np.isfinite(background_weight).all()
        or np.any(local_weight <= 0)
        or np.any(background_weight < 0)
    ):
        raise ValidationError("Shared-PPE local/background kernel sums are invalid")

    generator = np.random.default_rng(seed)
    ppe = np.empty((draws, size), dtype=float)
    ppe[0] = means
    for index in range(1, draws):
        ppe[index] = rnorm_reveals(
            size, mean=means, sds=sds, rng=generator, max_attempts=max_attempts
        )
    if not np.isfinite(ppe).all() or np.any(ppe <= 0):
        raise ValidationError("A shared-PPE vector is not strictly positive")

    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        raw_regional = regional_n[None, :] / (ppe * regional_k[None, :])
        raw_mass = raw_regional.sum(axis=1)
        regional = (
            np.asarray(r_round(100 * raw_regional / raw_mass[:, None], 3), dtype=float)
            / 100
        )
    if (
        not np.isfinite(raw_regional).all()
        or not np.isfinite(raw_mass).all()
        or np.any(raw_mass <= 0)
        or not np.isfinite(regional).all()
        or np.any(regional < 0)
        or np.any(regional.sum(axis=1) <= 0)
    ):
        raise ValidationError("Shared-PPE regional cover is invalid")

    local_cover = np.empty_like(ppe)
    residual = np.empty(draws, dtype=float)
    fits: list[HomogeneousLikelihoodFit] = []
    for index, draw in enumerate(ppe):
        a = draw * local_weight
        b = draw * regional[index] * background_weight
        if not np.isfinite(a).all() or not np.isfinite(b).all():
            raise ValidationError("Shared-PPE local/background deposition is nonfinite")
        fit = fit_homogeneous_likelihood(
            local_n,
            a,
            b,
            gap_tolerance=gap_tolerance,
            max_steps=max_steps,
            max_condition_number=max_condition_number,
            max_matrix_bytes=max_matrix_bytes,
        )
        if not fit.converged or fit.optimality_gap > gap_tolerance:
            raise ValidationError(f"Shared-PPE draw {index} did not converge")
        forward = forward_deposition(fit.cover, b, local_k[:1], fractions[:1], draw)
        error = float(np.max(np.abs(forward.pollen_fraction - fit.predicted)))
        if not np.isfinite(error) or error > 1e-12:
            raise ValidationError(f"Shared-PPE draw {index} failed forward equality")
        local_cover[index] = fit.cover
        residual[index] = error
        fits.append(fit)
    for array in (ppe, regional, local_cover, residual):
        array.setflags(write=False)
    return SharedPpeLikelihoodResult(
        ppe_draws=ppe,
        regional_cover=regional,
        local_cover=local_cover,
        fits=tuple(fits),
        forward_max_abs=residual,
    )
