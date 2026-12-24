"""Reconstruction analytical for the LRA engine."""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
import math
from typing import NotRequired, TypedDict

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK
from bijux_pollenomics_lra.models.configuration import (
    FINITE_ANALYTICAL_DEPOSITION,
    PARTITIONED_ANALYTICAL_DEPOSITION,
    SHARED_LOCAL_DRAW_PROFILE,
    SOURCE_ANALYTICAL_DEPOSITION,
    SOURCE_LOCAL_DRAW_PROFILE,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.regional_draw_source import RegionalCoverDrawSource
from bijux_pollenomics_lra.models.validation import (
    DEFAULT_FALL_SPEED_PROFILE,
    LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
    _float_array,
    _refuse_lost_pollen_support,
    _reject_nested_taxon_labels,
    _validate_draw_taxa,
    exact_partition_diameter,
    fall_speed_bounds,
    finite_number,
    frame,
    normalise_parameters,
    parameter_value,
    rng_from,
    sample_counts,
    vector,
)
from bijux_pollenomics_lra.reconstruction.draws import (
    _multinomial_pollen_total,
    _multinomial_probabilities,
    _percentage_multinomial_denominator,
    multidraw,
    rmultinom_reveals,
    rnorm_reveals,
)
from bijux_pollenomics_lra.reconstruction.inputs import (
    _prepare_inputs,
    _regional_cover,
    _regional_cover_draws,
    _summary_frames,
)
from bijux_pollenomics_lra.reconstruction.local_draw_axes import (
    align_shared_local_draws,
)
from bijux_pollenomics_lra.reconstruction.preparation import (
    PreparedAnalyticalInputs,
    prepare_analytical_inputs,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover
from bijux_pollenomics_lra.reconstruction.regional_inputs import _pollen_float_array
from bijux_pollenomics_lra.reconstruction.ring_geometry import (
    _exact_radius,
    _validate_representable_radii,
    _validate_source_radii,
)


class AnalyticalOutput(TypedDict):
    """Validated numerical intermediates consumed by the analytical workflow."""

    Mean: pd.DataFrame
    Q10: pd.DataFrame
    Q90: pd.DataFrame
    SD: pd.DataFrame
    Outlier: pd.Series
    OutlierQant: pd.Series
    OutlierDrawAccounting: pd.DataFrame
    Kreg: pd.DataFrame
    Kloc: pd.DataFrame
    valid_ring: pd.Series
    radial_partition: NotRequired[list[dict[str, object]]]
    samples: NotRequired[np.ndarray]
    local_ppe_realizations: NotRequired[np.ndarray]
    local_count_realizations: NotRequired[np.ndarray]


def analytical_mean_status(mean: pd.DataFrame, valid_ring: pd.Series) -> pd.DataFrame:
    """Classify raw mean cells without inferring causes for numerical failures.

    The basin gate is a property of each ring. A nonfinite value in an
    admitted ring has unknown cause; it must not be treated as a basin mask.
    """
    if (
        not mean.index.equals(valid_ring.index)
        or not pd.api.types.is_bool_dtype(valid_ring.dtype)
        or valid_ring.isna().any()
    ):
        raise ValidationError("Analytical mean and valid ring axes must agree")
    values = mean.to_numpy(dtype=float)
    admitted = valid_ring.to_numpy(dtype=bool)
    if np.isfinite(values[~admitted]).any():
        raise ValidationError("Finite analytical mean contradicts a masked ring")
    status = np.full(values.shape, "basin_mask", dtype="<U18")
    selected = values[admitted]
    status[admitted] = np.where(
        ~np.isfinite(selected),
        "nonfinite_unknown",
        np.where(selected < 0, "finite_negative", "finite_nonnegative"),
    )
    return pd.DataFrame(status, index=mean.index, columns=mean.columns)


def lov(
    vSampleLoc: pd.DataFrame | np.ndarray,
    sr: object,
    lParams: Mapping[str, object],
    *,
    rng: None | int | np.random.Generator = None,
    alpha: object | None = None,
    counts: object | None = None,
    stochastic: bool | None = None,
) -> np.ndarray:
    """Evaluate analytical LOVE equation 6 for one local sample.

    As in the source, valid mathematical outputs are not clipped to ``[0, 1]``;
    negative or greater-than-one estimates are diagnostic information.
    Labelled supplied vectors require a labelled pollen table and must match
    its taxon order; unlabelled vectors are positional.
    """
    observed, taxa, _ = sample_counts(vSampleLoc, "vSampleLoc")
    source_taxa = taxa if isinstance(vSampleLoc, pd.DataFrame) else None
    _validate_draw_taxa(sr, source_taxa, "sr")
    _validate_draw_taxa(alpha, source_taxa, "alpha")
    _validate_draw_taxa(counts, source_taxa, "counts")
    if "ppes" not in lParams:
        raise ValidationError("LOVE parameters require a ppes table")
    ppe_table = normalise_parameters(frame(lParams["ppes"], "ppes"), taxa)
    generator = rng_from(rng)
    use_error = bool(parameter_value(lParams, "error", True))
    if stochastic is not None:
        use_error = use_error and bool(stochastic)

    return _lov_arrays(
        observed,
        ppe_table["ppe"].to_numpy(dtype=float),
        ppe_table["ppe.error"].to_numpy(dtype=float),
        use_error,
        sr,
        generator,
        alpha=alpha,
        counts=counts,
    )


def _lov_arrays(
    observed: np.ndarray,
    means: np.ndarray,
    errors: np.ndarray,
    use_error: bool,
    sr: object,
    generator: np.random.Generator,
    *,
    alpha: object | None,
    counts: object | None,
) -> np.ndarray:
    """Evaluate the existing local draw/equation path with prepared invariants."""
    if use_error and counts is None:
        _multinomial_probabilities(observed, _multinomial_pollen_total(observed))
    if alpha is None:
        alpha_values = (
            rnorm_reveals(
                len(means),
                means,
                errors,
                rng=generator,
            )
            if use_error
            else means
        )
    else:
        alpha_values = vector(alpha, "alpha", positive=True)

    if counts is None:
        count_values = multidraw(observed, rng=generator) if use_error else observed
    else:
        count_values = vector(counts, "counts", nonnegative=True)
        if np.any(count_values == 0):
            _refuse_lost_pollen_support(counts, "counts")
    regional_term = vector(_float_array(sr, "sr").reshape(-1), "sr", finite=False)
    if not (
        alpha_values.shape
        == count_values.shape
        == regional_term.shape
        == observed.shape
    ):
        raise ValidationError("LOVE equation vectors have inconsistent dimensions")
    if not np.any(count_values > 0):
        raise ValidationError("Local pollen total must be positive")
    if not np.isfinite(alpha_values).all() or np.any(alpha_values <= 0):
        raise ValidationError("LOVE PPE values must be finite and strictly positive")

    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        weighted = count_values / alpha_values
        relative = weighted / weighted.sum()
        background = regional_term.sum()
        multiplier = 1 + background
        result = np.asarray(relative * multiplier - regional_term)
        unresolved = (
            not np.isfinite(weighted).all()
            or not np.isfinite(result).all()
            or np.any((count_values > 0) & (weighted < np.finfo(float).tiny))
            or np.any((count_values > 0) & (relative < np.finfo(float).tiny))
            or (background != 0 and multiplier == background)
        )
    if unresolved and np.isfinite(regional_term).all():
        return _finite_local_correction(count_values, alpha_values, regional_term)
    if np.isfinite(regional_term).all() and _local_sign_uncertain(
        weighted, regional_term, result
    ):
        return _finite_local_correction(count_values, alpha_values, regional_term)
    return result


def _local_sign_uncertain(
    weighted: np.ndarray, regional: np.ndarray, result: np.ndarray
) -> bool:
    """Enclose exact represented-input signs using outward binary64 rounding.

    Under IEEE binary64 round-to-nearest arithmetic, division produced
    ``weighted`` from finite input operands. Adjacent floats enclose each exact
    quotient. Python's ``fsum`` may double-round on some platforms;
    expanding its result by two adjacent floats encloses that error. Every
    subsequent interval operation is expanded by one float. Infinities or a
    denominator interval containing zero require the exact fallback.
    """
    down, up = -math.inf, math.inf
    with np.errstate(over="ignore", under="ignore"):
        lower = np.maximum(np.nextafter(weighted, down), 0.0)
        upper = np.nextafter(weighted, up)
    try:
        total_low = math.nextafter(math.nextafter(math.fsum(lower), down), down)
        total_high = math.nextafter(math.nextafter(math.fsum(upper), up), up)
        background = math.fsum(regional)
    except (OverflowError, ValueError):
        return True
    if total_low <= 0 or not math.isfinite(total_high):
        return True
    background_low = math.nextafter(math.nextafter(background, down), down)
    background_high = math.nextafter(math.nextafter(background, up), up)
    multiplier_low = math.nextafter(1.0 + background_low, down)
    multiplier_high = math.nextafter(1.0 + background_high, up)
    with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
        relative_low = np.maximum(np.nextafter(lower / total_high, down), 0.0)
        relative_high = np.nextafter(upper / total_low, up)
        products = np.array(
            [
                relative_low * multiplier_low,
                relative_low * multiplier_high,
                relative_high * multiplier_low,
                relative_high * multiplier_high,
            ]
        )
        sign_low = np.nextafter(
            np.nextafter(products.min(axis=0), down) - regional, down
        )
        sign_high = np.nextafter(np.nextafter(products.max(axis=0), up) - regional, up)
    exact_zero = (weighted == 0) & (regional == 0)
    certified = ((sign_low > 0) & (result > 0)) | ((sign_high < 0) & (result < 0))
    return bool(np.any(~(certified | exact_zero)))


def _finite_local_correction(
    counts: np.ndarray, ppe: np.ndarray, regional_term: np.ndarray
) -> np.ndarray:
    """Round only final local cover when finite intermediates lose their scale.

    Exact binary-float ratios keep tiny weights through regional amplification
    and cancellation. This exceptional path does not clip or close analytical
    LOVE estimates, and leaves ordinary source arithmetic and draws intact.
    """
    weights = [
        Fraction.from_float(float(count)) / Fraction.from_float(float(alpha))
        for count, alpha in zip(counts, ppe, strict=True)
    ]
    total = sum(weights, Fraction())
    background = [Fraction.from_float(float(value)) for value in regional_term]
    multiplier = 1 + sum(background, Fraction())
    try:
        result = np.asarray(
            [
                float(weight / total * multiplier - correction)
                for weight, correction in zip(weights, background, strict=True)
            ]
        )
    except OverflowError as exc:
        raise ValidationError(
            "LOVE equation output is outside finite floating-point range"
        ) from exc
    if not np.isfinite(result).all():
        raise ValidationError(
            "LOVE equation output is outside finite floating-point range"
        )
    return result


def _prepared_regional_cover(
    prepared: PreparedAnalyticalInputs,
    generator: np.random.Generator,
    stochastic: bool,
) -> np.ndarray:
    """Preserve one REVEALS draw, percentage rounding, and fraction conversion."""
    if prepared.regional_counts is None or prepared.regional_deposition is None:
        raise ValidationError(
            "Regional pollen is required without supplied cover draws"
        )
    if stochastic:
        total = _multinomial_pollen_total(prepared.regional_counts)
        _multinomial_probabilities(prepared.regional_counts, total)
        _percentage_multinomial_denominator(prepared.regional_counts, total)
    alpha = (
        rnorm_reveals(
            len(prepared.ppe_means),
            prepared.ppe_means,
            prepared.ppe_errors,
            rng=generator,
        )
        if stochastic
        else prepared.ppe_means
    )
    pollen = (
        rmultinom_reveals(n=1, pollen=prepared.regional_counts, rng=generator).reshape(
            -1
        )
        if stochastic
        else prepared.regional_counts
    )
    return reveals_cover(pollen, alpha, prepared.regional_deposition) / 100


def LOVEr(
    pollenLoc: pd.DataFrame,
    pollenReg: pd.DataFrame | None,
    lParams: Mapping[str, object],
    dfRadii: pd.DataFrame,
    maxRingLove: int,
    repeats: int = 100,
    *,
    rng: None | int | np.random.Generator = None,
    stochastic: bool = True,
    regional_cover_draws: object | None = None,
    local_ppe_draws: object | None = None,
    local_count_draws: object | None = None,
    return_samples: bool = False,
    draw_source: RegionalCoverDrawSource | None = None,
    local_draw_profile: str = SOURCE_LOCAL_DRAW_PROFILE,
    deposition_profile: str = SOURCE_ANALYTICAL_DEPOSITION,
) -> AnalyticalOutput:
    """Run the complete analytical LOVE workflow.

    Local paired-draw arrays use shape ``(repeats, maxRingLove, taxa)``.
    Regional cover draws use shape ``(repeats, taxa)`` and contain fractions.  These hooks support exact R/Python wrapper comparisons.
    Labelled regional draws must name pollen taxa in order; unlabelled arrays
    are positional. Local three-dimensional tensors are positional. The shared
    profile uses two-dimensional repeat-by-taxon local inputs and shares each
    generated or supplied realization across valid rings. When both local
    inputs are DataFrames, their unique repeat identities are joined in count
    order. Two unlabelled arrays are positional; a labelled input cannot be
    paired with a positional or generated input. Regional pairing remains
    positional or governed by its separate draw source.
    Supplied regional fractions must close within the REVEALS percentage
    rounding bound; generated REVEALS values retain their source arithmetic.
    The opt-in ``finite-positive-v1`` checks evaluated-ring deposition factors
    and refuses positive correction contributions lost to zero or nonfinite
    arithmetic. This numerical guard does not establish physical support.
    """
    if type(deposition_profile) is not str or deposition_profile not in {
        SOURCE_ANALYTICAL_DEPOSITION,
        FINITE_ANALYTICAL_DEPOSITION,
        PARTITIONED_ANALYTICAL_DEPOSITION,
    }:
        raise ValidationError("Unknown analytical deposition profile")
    if type(local_draw_profile) is not str or local_draw_profile not in {
        SOURCE_LOCAL_DRAW_PROFILE,
        SHARED_LOCAL_DRAW_PROFILE,
    }:
        raise ValidationError("Unknown analytical local draw profile")
    for value, name in (
        (local_ppe_draws, "local_ppe_draws"),
        (local_count_draws, "local_count_draws"),
    ):
        if value is not None:
            _reject_nested_taxon_labels(
                value,
                name,
                allow_top_level=local_draw_profile == SHARED_LOCAL_DRAW_PROFILE,
            )
    fall_speed_profile = str(
        parameter_value(lParams, "fall_speed_profile", DEFAULT_FALL_SPEED_PROFILE)
    )
    if (
        fall_speed_profile == LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE
        and regional_cover_draws is None
    ):
        raise ValidationError(
            "The LandClim II analytical profile requires supplied regional_cover_draws"
        )
    if pollenReg is None and (
        not isinstance(draw_source, RegionalCoverDrawSource)
        or regional_cover_draws is None
        or fall_speed_profile != LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE
        or regional_cover_draws is not draw_source.values
    ):
        raise ValidationError(
            "Regional pollen is required outside draw-only analytical LOVE"
        )
    (
        local,
        regional,
        ppe_table,
        fall_speeds,
        radii,
        taxa,
        maximum_ring,
        repeat_count,
    ) = _prepare_inputs(
        pollenLoc,
        pollenReg,
        lParams,
        dfRadii,
        maxRingLove,
        repeats,
        allow_publication_profile=True,
        allow_draw_only=draw_source is not None,
    )
    regional_values = _regional_cover_draws(
        regional_cover_draws,
        repeat_count,
        taxa,
        allow_vector=fall_speed_profile
        != LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
    )
    generator = rng_from(rng)
    local_diameter = (
        exact_partition_diameter(parameter_value(lParams, "dBasinLocal"), "dBasinLocal")
        if deposition_profile == PARTITIONED_ANALYTICAL_DEPOSITION
        else finite_number(
            parameter_value(lParams, "dBasinLocal"),
            "dBasinLocal",
            minimum=0,
            strict_minimum=True,
        )
    )
    method = str(parameter_value(lParams, "dwm", "lsm unstable")).lower()
    fall_speed_bounds(fall_speed_profile, method)
    partitioned = deposition_profile == PARTITIONED_ANALYTICAL_DEPOSITION
    if partitioned:
        _validate_representable_radii(radii.iloc[:maximum_ring])
        _validate_source_radii(
            radii.iloc[:maximum_ring], contiguous_shore=local_diameter / 2
        )
        if any(
            _exact_radius(value) > 100_000
            for value in radii["outer"].iloc[:maximum_ring]
        ):
            raise ValidationError(
                "Analytical rings must end within the regional cutoff"
            )

    regional_k = np.zeros((maximum_ring, len(taxa)), dtype=float)
    local_k = np.zeros_like(regional_k)
    inner = radii["inner"].to_numpy(dtype=float)[:maximum_ring]
    valid_ring = (
        inner >= local_diameter / 2 if partitioned else inner > local_diameter / 2
    )
    for ring_index in range(maximum_ring):
        if not valid_ring[ring_index]:
            continue
        outer = float(radii["outer"].iloc[ring_index])
        # The compatibility kernel interprets GPM peatland diameter as a
        # radius; its other peatland methods use half of that argument.
        local_argument = local_diameter
        regional_argument = outer
        if partitioned:
            local_argument = (
                local_diameter / 2 if method.startswith("gpm") else local_diameter
            )
            regional_argument = outer if method.startswith("gpm") else 2 * outer
        regional_k[ring_index] = [
            DispersalFactorK(
                fall_speed,
                "peatland",
                regional_argument,
                method,
                100_000,
            )
            for fall_speed in fall_speeds
        ]
        local_k[ring_index] = [
            DispersalFactorK(
                fall_speed,
                "peatland",
                local_argument,
                method,
                outer,
            )
            for fall_speed in fall_speeds
        ]
        if deposition_profile != SOURCE_ANALYTICAL_DEPOSITION and (
            not np.isfinite(regional_k[ring_index]).all()
            or not np.isfinite(local_k[ring_index]).all()
            or np.any(regional_k[ring_index] < 0)
            or (not partitioned and np.any(regional_k[ring_index] == 0))
            or (partitioned and outer < 100_000 and np.any(regional_k[ring_index] == 0))
            or (
                partitioned and outer == 100_000 and np.any(regional_k[ring_index] != 0)
            )
            or np.any(local_k[ring_index] <= 0)
        ):
            raise ValidationError(
                "Analytical LOVE deposition factors must be finite and positive",
                reason_code="unsupported_analytical_deposition_support",
            )
        if fall_speed_profile != DEFAULT_FALL_SPEED_PROFILE and (
            not np.isfinite(regional_k[ring_index]).all()
            or not np.isfinite(local_k[ring_index]).all()
            or np.any(regional_k[ring_index] < 0)
            or (
                (not partitioned or outer < 100_000)
                and np.any(regional_k[ring_index] == 0)
            )
            or np.any(local_k[ring_index] <= 0)
        ):
            raise ValidationError(
                "LandClim II analytical deposition must be finite and positive"
            )

    samples = np.full((repeat_count, maximum_ring, len(taxa)), np.nan, dtype=float)
    if local_draw_profile == SHARED_LOCAL_DRAW_PROFILE:
        local_count_draws, local_ppe_draws = align_shared_local_draws(
            local_count_draws, local_ppe_draws
        )
    _validate_draw_taxa(local_ppe_draws, taxa, "local_ppe_draws")
    _validate_draw_taxa(local_count_draws, taxa, "local_count_draws")
    ppe_values = (
        None
        if local_ppe_draws is None
        else _float_array(local_ppe_draws, "local_ppe_draws")
    )
    count_values = (
        None
        if local_count_draws is None
        else _pollen_float_array(local_count_draws)
        if local_draw_profile == SHARED_LOCAL_DRAW_PROFILE
        else _float_array(local_count_draws, "local_count_draws")
    )
    if count_values is not None and np.any(count_values == 0):
        _refuse_lost_pollen_support(local_count_draws, "local_count_draws")
    for supplied, name in (
        (ppe_values, "local_ppe_draws"),
        (count_values, "local_count_draws"),
    ):
        expected_shape = (
            (repeat_count, len(taxa))
            if local_draw_profile == SHARED_LOCAL_DRAW_PROFILE
            else samples.shape
        )
        if supplied is not None and supplied.shape != expected_shape:
            raise ValidationError(f"{name} must have shape {expected_shape}")

    prepared = prepare_analytical_inputs(
        local,
        regional,
        ppe_table,
        lParams,
        stochastic=stochastic,
        needs_regional_deposition=regional_cover_draws is None,
    )
    if prepared.local_error and count_values is None and np.any(valid_ring):
        _multinomial_probabilities(
            prepared.local_counts, _multinomial_pollen_total(prepared.local_counts)
        )
    shared_shape = (
        (repeat_count, len(taxa))
        if local_draw_profile == SHARED_LOCAL_DRAW_PROFILE
        else (0, 0)
    )
    shared_ppe = np.empty(shared_shape, dtype=float)
    shared_count_rows: list[np.ndarray] = []
    for repeat_index in range(repeat_count):
        regional_cover = (
            _prepared_regional_cover(prepared, generator, stochastic)
            if regional_cover_draws is None
            else _regional_cover(
                regional,
                ppe_table,
                lParams,
                generator,
                stochastic,
                regional_values,
                repeat_index,
            )
        )
        if local_draw_profile == SHARED_LOCAL_DRAW_PROFILE:
            shared_ppe[repeat_index] = (
                ppe_values[repeat_index]
                if ppe_values is not None
                else rnorm_reveals(
                    len(prepared.ppe_means),
                    prepared.ppe_means,
                    prepared.ppe_errors,
                    rng=generator,
                )
                if prepared.local_error
                else prepared.ppe_means
            )
            shared_count_row = (
                count_values[repeat_index]
                if count_values is not None
                else multidraw(prepared.local_counts, rng=generator)
                if prepared.local_error
                else prepared.local_counts
            )
            shared_count_rows.append(np.array(shared_count_row, copy=True))
        for ring_index in range(maximum_ring):
            if not valid_ring[ring_index]:
                continue
            if deposition_profile != SOURCE_ANALYTICAL_DEPOSITION:
                with np.errstate(
                    over="ignore", under="ignore", invalid="ignore", divide="ignore"
                ):
                    local_terms = regional_cover * local_k[ring_index]
                    regional_terms = regional_cover * regional_k[ring_index]
                    denominator = np.sum(local_terms)
                    regional_correction = regional_terms / denominator
                active = regional_cover > 0
                if (
                    not np.isfinite(local_terms).all()
                    or not np.isfinite(regional_terms).all()
                    or np.any(active & (local_terms == 0))
                    or (
                        (not partitioned or radii["outer"].iloc[ring_index] < 100_000)
                        and np.any(active & (regional_terms == 0))
                    )
                    or not np.isfinite(denominator)
                    or denominator <= 0
                    or not np.isfinite(regional_correction).all()
                    or (
                        (not partitioned or radii["outer"].iloc[ring_index] < 100_000)
                        and np.any(active & (regional_correction == 0))
                    )
                ):
                    raise ValidationError(
                        "Analytical LOVE deposition support is numerically unresolved",
                        reason_code="unsupported_analytical_deposition_support",
                    )
            else:
                denominator = np.sum(regional_cover * local_k[ring_index])
                if not np.isfinite(denominator) or denominator == 0:
                    raise ValidationError(
                        "LOVE regional correction denominator is zero or undefined"
                    )
                regional_correction = (
                    regional_cover * regional_k[ring_index] / denominator
                )
            samples[repeat_index, ring_index] = _lov_arrays(
                prepared.local_counts,
                prepared.ppe_means,
                prepared.ppe_errors,
                prepared.local_error,
                regional_correction,
                generator,
                alpha=(
                    shared_ppe[repeat_index]
                    if local_draw_profile == SHARED_LOCAL_DRAW_PROFILE
                    else None
                    if ppe_values is None
                    else ppe_values[repeat_index, ring_index]
                ),
                counts=(
                    shared_count_rows[repeat_index]
                    if local_draw_profile == SHARED_LOCAL_DRAW_PROFILE
                    else None
                    if count_values is None
                    else count_values[repeat_index, ring_index]
                ),
            )

    ring_index_values = radii["mean"].iloc[:maximum_ring].to_numpy(dtype=float)
    summary = _summary_frames(
        samples,
        ring_index_values,
        taxa,
        include_sd=True,
        mean_na_rm=True,
    )
    # A partial draw cannot establish the number of outlying taxa in its ring.
    finite_draw = np.isfinite(samples).all(axis=2)
    outlier_count = np.sum((samples < 0) | (samples > 1), axis=2).astype(float)
    complete = valid_ring & finite_draw.all(axis=0)
    mean_outlier_count = np.full(maximum_ring, np.nan)
    mean_outlier_count[complete] = outlier_count[:, complete].mean(axis=0)
    finite_count = np.where(valid_ring, finite_draw.sum(axis=0), 0)
    attempted = np.where(valid_ring, repeat_count, 0)
    outlier_accounting = pd.DataFrame(
        {
            "supported": valid_ring,
            "attempted": attempted,
            "finite": finite_count,
            "nonfinite": attempted - finite_count,
        },
        index=ring_index_values,
    )
    q10 = summary["Q10"].to_numpy(dtype=float)
    q90 = summary["Q90"].to_numpy(dtype=float)
    inside_q10 = (q10 >= 0) & (q10 <= 1)
    inside_q90 = (q90 >= 0) & (q90 <= 1)
    outside_both = ~inside_q10 & ~inside_q90
    outlier_quantile = outside_both.sum(axis=1).astype(float)
    outlier_quantile[~complete | np.isnan(q10).any(axis=1)] = np.nan
    result: AnalyticalOutput = {
        "Mean": summary["mean"],
        "Q10": summary["Q10"],
        "Q90": summary["Q90"],
        "SD": summary["SD"],
        "Outlier": pd.Series(mean_outlier_count, index=ring_index_values),
        "OutlierDrawAccounting": outlier_accounting,
        # Misspelling preserved because it is part of the source API.
        "OutlierQant": pd.Series(outlier_quantile, index=ring_index_values),
        "Kreg": pd.DataFrame(regional_k, index=ring_index_values, columns=taxa),
        "Kloc": pd.DataFrame(local_k, index=ring_index_values, columns=taxa),
        "valid_ring": pd.Series(valid_ring, index=ring_index_values),
    }
    if partitioned:
        result["radial_partition"] = [
            {
                "output_ring_index": i + 1,
                "local_interval_m": [local_diameter / 2, float(outer)],
                "regional_interval_m": [float(outer), 100_000.0],
            }
            for i, outer in enumerate(radii["outer"].iloc[:maximum_ring])
        ]
    if return_samples:
        result["samples"] = samples
    if local_draw_profile == SHARED_LOCAL_DRAW_PROFILE:
        result["local_ppe_realizations"] = shared_ppe
        result["local_count_realizations"] = np.stack(shared_count_rows)
    return result
