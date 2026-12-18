"""Reconstruction optimized for the LRA engine."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import NotRequired, TypedDict
import warnings

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK
from bijux_pollenomics_lra.dispersal.rounding import r_round
from bijux_pollenomics_lra.models.configuration import (
    SOURCE_OPTIMIZED_OUTPUT,
    UNROUNDED_OPTIMIZED_OUTPUT,
    OptimizedLoveProfile,
    _optimized_output_policy,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    _float_array,
    _refuse_lost_pollen_support,
    _validate_draw_taxa,
    exact_partition_diameter,
    frame,
    parameter_value,
    rng_from,
    sample_counts,
    vector,
)
from bijux_pollenomics_lra.optimization.solver import (
    OptimizationResult,
    ReplayOptimizer,
    optimize_box,
)
from bijux_pollenomics_lra.reconstruction.draws import (
    _multinomial_pollen_total,
    _multinomial_probabilities,
    multidraw,
    rnorm_reveals,
)
from bijux_pollenomics_lra.reconstruction.forward import (
    _deposition_components,
    _divide_checked,
    _normalize_overflowing_positive,
)
from bijux_pollenomics_lra.reconstruction.inputs import (
    _fallspeeds,
    _prepare_inputs,
    _regional_cover,
    _regional_cover_draws,
    _summary_frames,
)
from bijux_pollenomics_lra.reconstruction.ring_geometry import (
    _exact_radius,
    _validate_circular_areas,
    _validate_representable_radii,
    _validate_source_areas,
    _validate_source_radii,
)


class OptimizedOutput(TypedDict):
    """Validated numerical intermediates consumed by the optimized workflow."""

    cover: dict[str, pd.DataFrame]
    pollenpercentages: dict[str, pd.DataFrame]
    mBestValue: pd.DataFrame
    optimizers: list[OptimizationResult]
    K: pd.DataFrame
    terrestrial_fraction: pd.Series
    local_support_by_ring: NotRequired[list[dict[str, object]]]
    cover_samples: NotRequired[np.ndarray]
    pollen_samples: NotRequired[np.ndarray]


def logeuclidean(a: object, b: object) -> float:
    """Return the source log-Euclidean distance."""
    first = vector(a, "a", finite=False)
    second = vector(b, "b", finite=False)
    if first.shape != second.shape:
        raise ValidationError("logeuclidean vectors must have equal dimensions")
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(np.sqrt(np.sum((np.log(first) - np.log(second)) ** 2)))


def love_pollen(
    a: object,
    vPoldepRegio: object,
    mKlocal: object,
    vFlocal: object,
    ppes: object,
) -> np.ndarray:
    """Forward-model local plus regional pollen deposition."""
    cover = vector(a, "a", nonnegative=True)
    regional = vector(vPoldepRegio, "vPoldepRegio", finite=False)
    local_k = np.atleast_2d(_float_array(mKlocal, "mKlocal"))
    local_fraction = vector(vFlocal, "vFlocal", finite=False)
    productivity = vector(ppes, "ppes", positive=True)
    return _love_pollen_arrays(cover, regional, local_k, local_fraction, productivity)


def _love_pollen_arrays(
    cover: np.ndarray,
    regional: np.ndarray,
    local_k: np.ndarray,
    local_fraction: np.ndarray,
    productivity: np.ndarray,
) -> np.ndarray:
    """Keep the source arithmetic shared after caller-specific validation."""
    if (
        local_k.shape != (len(local_fraction), len(cover))
        or regional.shape != cover.shape
        or productivity.shape != cover.shape
    ):
        raise ValidationError("LOVE forward-model dimensions disagree")
    with np.errstate(over="ignore"):
        mass = float(cover.sum())
    if mass <= 0:
        return np.full_like(cover, np.nan, dtype=float)
    if np.isinf(mass) and np.isfinite(cover).all():
        normalized_cover = _normalize_overflowing_positive(cover)
    else:
        normalized_cover = _divide_checked(cover, mass)
    with np.errstate(divide="ignore", invalid="ignore"):
        _, total = _deposition_components(
            normalized_cover,
            regional,
            local_k,
            local_fraction,
            productivity,
        )
        with np.errstate(over="ignore"):
            total_mass = float(total.sum())
        if np.isposinf(total_mass) and np.isfinite(total).all() and np.all(total >= 0):
            return _normalize_overflowing_positive(total)
        return _divide_checked(total, total_mass)


def tf(
    a: object,
    vPoldepRegio: object,
    mKlocal: object,
    vFlocal: object,
    vSampleLocPro: object,
    ppes: object,
) -> float:
    """LOVEoptim objective function."""
    predicted = love_pollen(a, vPoldepRegio, mKlocal, vFlocal, ppes)
    observed = _float_array(vSampleLocPro, "vSampleLocPro") + 0.001
    return logeuclidean(predicted, observed)


def _prepare_objective(
    vPoldepRegio: object,
    mKlocal: object,
    vFlocal: object,
    vSampleLocPro: object,
    ppes: object,
) -> Callable[[np.ndarray], float]:
    """Own immutable search invariants without revalidating them per candidate."""
    regional = vector(vPoldepRegio, "vPoldepRegio", finite=False).copy(order="K")
    local_k = np.atleast_2d(_float_array(mKlocal, "mKlocal")).copy(order="K")
    local_fraction = vector(vFlocal, "vFlocal", finite=False).copy(order="K")
    productivity = vector(ppes, "ppes", positive=True).copy(order="K")
    if (
        local_k.shape != (len(local_fraction), len(productivity))
        or regional.shape != productivity.shape
    ):
        raise ValidationError("LOVE forward-model dimensions disagree")
    observed = vector(
        _float_array(vSampleLocPro, "vSampleLocPro") + 0.001, "b", finite=False
    )
    if observed.shape != productivity.shape:
        raise ValidationError("logeuclidean vectors must have equal dimensions")
    for invariant in (regional, local_k, local_fraction, productivity, observed):
        invariant.setflags(write=False)

    def objective(candidate: np.ndarray) -> float:
        cover = vector(candidate, "a", nonnegative=True)
        predicted = _love_pollen_arrays(
            cover, regional, local_k, local_fraction, productivity
        )
        return logeuclidean(predicted, observed)

    return objective


def calK(
    dfRadii: pd.DataFrame,
    lParams: Mapping[str, object],
    *,
    ordered_radial_partition: bool = False,
) -> pd.DataFrame:
    """Calculate ring-specific K factors for LOVEoptim.

    DISQOVER 0.9.14 forcibly uses the peatland deposition path here because its
    own source marks the ring lake path as unresolved.  That behaviour is kept
    for parity and explicitly represented in result provenance.
    """
    radii = frame(dfRadii, "dfRadii")
    if not {"inner", "outer", "mean"} <= set(radii.columns):
        raise ValidationError("dfRadii requires inner, outer, and mean columns")
    fall_speeds, taxa = _fallspeeds(lParams)
    method = str(parameter_value(lParams, "dwm", "lsm unstable"))
    values = np.asarray(
        [
            [
                DispersalFactorK(
                    fall_speed,
                    "peatland",
                    (
                        float(inner)
                        if ordered_radial_partition and method.lower().startswith("gpm")
                        else 2 * float(inner)
                    ),
                    method,
                    float(outer),
                )
                for fall_speed in fall_speeds
            ]
            for inner, outer in radii[["inner", "outer"]].to_numpy(dtype=float)
        ],
        dtype=float,
    )
    return pd.DataFrame(
        values,
        index=radii["mean"].to_numpy(dtype=float),
        columns=taxa,
    )


def _local_draw_total(counts: np.ndarray) -> float:
    """Validate a pollen realization before it is used as a denominator."""
    with np.errstate(over="ignore"):
        total = counts.sum()
    if not np.isfinite(total):
        raise ValidationError("Local pollen draw total must be finite")
    if total <= 0:
        raise ValidationError("Local pollen draw has zero total")
    return float(total)


def LOVEoptim(
    pollenLoc: pd.DataFrame,
    pollenReg: pd.DataFrame,
    lParams: Mapping[str, object],
    dfRadii: pd.DataFrame,
    maxRingLove: int,
    repeats: int = 10,
    *,
    rng: None | int | np.random.Generator = None,
    stochastic: bool = True,
    regional_cover_draws: object | None = None,
    local_count_draws: object | None = None,
    optimizer: ReplayOptimizer | object | None = None,
    itermax: int = 200,
    max_evaluations: int | None = None,
    tolerance: float = 0.01,
    return_samples: bool = False,
    optimized_profile: OptimizedLoveProfile
    | str = OptimizedLoveProfile.DISQOVER_SOURCE,
    output_policy: str = SOURCE_OPTIMIZED_OUTPUT,
) -> OptimizedOutput:
    """Run the complete native forward-optimization LOVE workflow.

    The source draws a PPE vector on each repeat but then uses nominal PPEs in
    both the target and final pollen calculation.  The unused draw is preserved
    for source-compatible random-consumption semantics.
    Labelled regional-cover and local-count draws must name pollen taxa in
    order; unlabelled arrays and sequences use that order positionally.

    The ring-taxon-preserving profile requires radii in metres and circular
    ring and terrestrial areas in square metres. Ring area must match its
    annulus within 1e-8 relative error, and terrestrial area must lie within
    the supplied ring area. The DISQOVER source profile retains its historical
    ratio and warning behavior for source replay.

    Ring-taxon-preserving runs refuse nonfinite or negative source kernel
    factors and zero factors on rings with terrestrial support. This checks
    numerical support; it does not validate the source kernel physically.
    """
    _optimized_output_policy(output_policy)
    try:
        profile = OptimizedLoveProfile(optimized_profile)
    except ValueError as error:
        raise ValidationError("Unknown optimized_profile") from error
    scientific_profile = profile != OptimizedLoveProfile.DISQOVER_SOURCE
    partitioned = profile == OptimizedLoveProfile.ORDERED_RADIAL_PARTITION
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
        require_remaining_regional_ring=True,
    )
    if not {"ring", "terrestrial"} <= set(radii.columns):
        raise ValidationError("LOVEoptim requires ring and terrestrial columns")
    if partitioned:
        _validate_representable_radii(radii)
        if any(_exact_radius(value) > 1_000_000 for value in radii["outer"]):
            raise ValidationError(
                "Ordered deposition rings must end within the finite-kernel cutoff"
            )
        local_diameter = exact_partition_diameter(
            parameter_value(lParams, "dBasinLocal"), "dBasinLocal"
        )
        _validate_source_radii(radii, contiguous_shore=local_diameter / 2)
    if scientific_profile:
        _validate_source_areas(radii)
    ring_area = vector(radii["ring"], "ring", positive=True)
    terrestrial_area = vector(radii["terrestrial"], "terrestrial", nonnegative=True)
    if scientific_profile:
        _validate_circular_areas(
            radii["inner"].to_numpy(dtype=float),
            radii["outer"].to_numpy(dtype=float),
            ring_area,
            terrestrial_area,
        )
    elif np.any(terrestrial_area > ring_area * (1 + 1e-8)):
        warnings.warn(
            "Terrestrial area exceeds geometric ring area; the source ratio is "
            "retained rather than clipped",
            UserWarning,
            stacklevel=2,
        )

    if scientific_profile:
        with np.errstate(under="ignore"):
            terrestrial_fraction = terrestrial_area / ring_area
    else:
        terrestrial_fraction = terrestrial_area / ring_area
    if scientific_profile and np.any(
        (terrestrial_area > 0) & (terrestrial_fraction == 0)
    ):
        raise ValidationError(
            "terrestrial fraction cannot retain positive area support"
        )
    if (
        profile == OptimizedLoveProfile.DISQOVER_SOURCE
        and len(taxa) > 1
        and (
            terrestrial_fraction[0] > 0
            or (
                maximum_ring == len(radii) - 1
                and terrestrial_fraction[-1] > 0
                and np.any(terrestrial_fraction[:maximum_ring] > 0)
            )
        )
    ):
        raise ValidationError(
            "DISQOVER 0.9.14 drops ring-matrix dimensions for evaluated "
            "single-local or nonzero single-regional rings with multiple taxa; "
            "this source-compatible profile refuses those requests",
            reason_code="unsupported_source_ring_dimensions",
        )

    local_params = dict(lParams)
    local_params["fallspeed"] = pd.DataFrame({"Taxon": taxa, "fallspeed": fall_speeds})
    k_matrix = (
        calK(radii, local_params, ordered_radial_partition=True)
        if partitioned
        else calK(radii, local_params)
    ).to_numpy(dtype=float)
    if scientific_profile and (
        not np.isfinite(k_matrix).all()
        or np.any(k_matrix < 0)
        or np.any((terrestrial_fraction[:, None] > 0) & (k_matrix == 0))
    ):
        raise ValidationError(
            "Optimized LOVE deposition factors must be finite and nonnegative, "
            "and positive for rings with terrestrial support",
            reason_code="unsupported_optimized_deposition_support",
        )
    if scientific_profile:
        with np.errstate(under="ignore"):
            supported_k = k_matrix * terrestrial_fraction[:, None]
        if np.any(
            (k_matrix > 0) & (terrestrial_fraction[:, None] > 0) & (supported_k == 0)
        ):
            raise ValidationError(
                "Optimized LOVE kernel and terrestrial support underflow",
                reason_code="unsupported_optimized_deposition_support",
            )
    local_counts, _, _ = sample_counts(local, "pollenLoc")
    if local_count_draws is None:
        _local_draw_total(local_counts)
        if stochastic:
            _multinomial_probabilities(
                local_counts, _multinomial_pollen_total(local_counts)
            )
    generator = rng_from(rng)
    nominal_ppe = ppe_table["ppe"].to_numpy(dtype=float)

    cover_samples = np.full(
        (repeat_count, maximum_ring, len(taxa)), np.nan, dtype=float
    )
    pollen_samples = np.full_like(cover_samples, np.nan)
    best_values = np.full((maximum_ring, repeat_count), np.nan, dtype=float)
    _validate_draw_taxa(local_count_draws, taxa, "local_count_draws")
    count_values = (
        None
        if local_count_draws is None
        else _float_array(local_count_draws, "local_count_draws")
    )
    if count_values is not None and np.any(count_values == 0):
        _refuse_lost_pollen_support(local_count_draws, "local_count_draws")
    if count_values is not None and count_values.shape != (
        repeat_count,
        len(taxa),
    ):
        raise ValidationError("local_count_draws must have shape (repeats, taxa)")
    if count_values is not None:
        for row in count_values:
            _local_draw_total(vector(row, "local counts", nonnegative=True))

    regional_values = _regional_cover_draws(regional_cover_draws, repeat_count, taxa)
    diagnostics: list[OptimizationResult] = []
    for repeat_index in range(repeat_count):
        regional_cover = _regional_cover(
            regional,
            ppe_table,
            lParams,
            generator,
            stochastic,
            regional_values,
            repeat_index,
        )
        if stochastic:
            # Deliberately unused downstream, matching the reference source.
            rnorm_reveals(
                len(ppe_table),
                nominal_ppe,
                ppe_table["ppe.error"],
                rng=generator,
            )
        counts = (
            count_values[repeat_index]
            if count_values is not None
            else multidraw(local_counts, rng=generator)
            if stochastic
            else local_counts
        )
        counts = vector(counts, "local counts", nonnegative=True)
        count_total = _local_draw_total(counts)
        observed = counts / count_total

        for ring_index in range(maximum_ring):
            local_fraction = terrestrial_fraction[: ring_index + 1]
            if local_fraction.sum() <= 0:
                continue
            regional_fraction = terrestrial_fraction[ring_index + 1 :]
            if scientific_profile:
                with np.errstate(over="ignore", invalid="ignore"):
                    regional_deposition, _ = _deposition_components(
                        regional_cover,
                        np.zeros_like(regional_cover),
                        k_matrix[ring_index + 1 :],
                        regional_fraction,
                        nominal_ppe,
                    )
                if not np.isfinite(regional_deposition).all():
                    raise ValidationError(
                        "Optimized LOVE regional deposition is not finite"
                    )
            else:
                regional_deposition = np.sum(
                    k_matrix[ring_index + 1 :]
                    * (regional_cover * nominal_ppe)[None, :]
                    * regional_fraction[:, None],
                    axis=0,
                )
            local_k = k_matrix[: ring_index + 1]

            objective = _prepare_objective(
                regional_deposition, local_k, local_fraction, observed, nominal_ppe
            )

            optimization_result = optimize_box(
                objective,
                np.zeros(len(taxa)),
                np.ones(len(taxa)),
                maxiter=itermax,
                popsize=10,
                tolerance=tolerance,
                max_evaluations=max_evaluations,
                rng=generator,
                optimizer=optimizer,
            )
            if optimization_result.x.sum() <= 0:
                raise ValidationError("Optimizer returned an all-zero cover vector")
            proportions = optimization_result.x / optimization_result.x.sum()
            cover_samples[repeat_index, ring_index] = (
                proportions
                if output_policy == UNROUNDED_OPTIMIZED_OUTPUT
                or optimization_result.algorithm == "scipy.slsqp-simplex-uniform"
                else r_round(proportions, 4)
            )
            predicted_percent = 100 * love_pollen(
                optimization_result.x,
                regional_deposition,
                local_k,
                local_fraction,
                nominal_ppe,
            )
            pollen_samples[repeat_index, ring_index] = (
                predicted_percent
                if output_policy == UNROUNDED_OPTIMIZED_OUTPUT
                else r_round(predicted_percent, 2)
            )
            best_values[ring_index, repeat_index] = optimization_result.fun
            diagnostics.append(optimization_result)

    ring_index_values = radii["mean"].iloc[:maximum_ring].to_numpy(dtype=float)
    result: OptimizedOutput = {
        "cover": _summary_frames(
            cover_samples,
            ring_index_values,
            taxa,
            mean_na_rm=False,
        ),
        "pollenpercentages": _summary_frames(
            pollen_samples,
            ring_index_values,
            taxa,
            mean_na_rm=False,
        ),
        "mBestValue": pd.DataFrame(
            best_values,
            index=ring_index_values,
            columns=np.arange(1, repeat_count + 1),
        ),
        "optimizers": diagnostics,
        "K": pd.DataFrame(k_matrix, index=radii["mean"], columns=taxa),
        "terrestrial_fraction": pd.Series(terrestrial_fraction, index=radii["mean"]),
    }
    if partitioned:
        result["local_support_by_ring"] = [
            {
                "output_ring_index": index + 1,
                "status": (
                    "evaluated"
                    if np.any(terrestrial_fraction[: index + 1] > 0)
                    else "not_run"
                ),
                "reason": (
                    None
                    if np.any(terrestrial_fraction[: index + 1] > 0)
                    else "zero_local_terrestrial_support"
                ),
            }
            for index in range(maximum_ring)
        ]
    if return_samples:
        result["cover_samples"] = cover_samples
        result["pollen_samples"] = pollen_samples
    return result
