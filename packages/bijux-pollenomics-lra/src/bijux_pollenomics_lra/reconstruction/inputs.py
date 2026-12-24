"""Reconstruction inputs for the LRA engine."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, cast
import warnings

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    DEFAULT_FALL_SPEED_PROFILE,
    _float_array,
    _refuse_lost_pollen_support,
    _reject_nested_taxon_labels,
    _taxon_labels,
    _validate_draw_taxa,
    fall_speed_bounds,
    frame,
    integer,
    normalise_parameters,
    parameter_value,
    sample_counts,
    validate_fall_speeds,
    vector,
)
from bijux_pollenomics_lra.reconstruction.regional import REVEALSinR
from bijux_pollenomics_lra.reconstruction.regional_inputs import _pollen_source_values
from bijux_pollenomics_lra.reconstruction.ring_geometry import (
    _capture_source_radii,
    _validate_source_radii,
)


def _fallspeeds(
    params: Mapping[str, object],
    taxa: list[str] | None = None,
    *,
    fall_speed_profile: str = DEFAULT_FALL_SPEED_PROFILE,
    distance_weighting: str = "lsm unstable",
) -> tuple[np.ndarray, list[str]]:
    """Return positive fall speeds aligned with the requested pollen taxa.

    Values may come from a separate fall-speed input or the PPE table. A table
    must identify each taxon exactly once; an unnamed vector retains the given
    taxon order or receives positional names when no taxa were supplied.
    """
    value = params.get("fallspeed")
    if value is None and "ppes" in params and isinstance(params["ppes"], pd.DataFrame):
        ppe_table = params["ppes"]
        lowered = {str(column).lower(): column for column in ppe_table.columns}
        if "fallspeed" in lowered:
            value = ppe_table
    if value is None:
        raise ValidationError("LOVE parameters require fall-speed values")

    if isinstance(value, pd.DataFrame):
        table = value.copy(deep=True)
        table.columns = [str(column).strip().lower() for column in table.columns]
        if table.columns.has_duplicates:
            raise ValidationError("Fall-speed table has duplicate normalized columns")
        if "fallspeed" not in table.columns:
            raise ValidationError("Fall-speed table lacks a fallspeed column")
        columns = [column for column in ("taxon", "species") if column in table]
        if len(columns) > 1:
            raise ValidationError("Fall-speed table has multiple taxon columns")
        if columns:
            column = columns[0]
            index_values = table.index.tolist()
            row_index = table.index.name is None and (
                isinstance(table.index, pd.RangeIndex)
                or (
                    all(type(item) is int for item in index_values)
                    and set(index_values) == set(range(len(table)))
                )
                or (
                    all(type(item) is str for item in index_values)
                    and set(index_values) == {str(i) for i in range(len(table))}
                )
            )
            if not row_index and _taxon_labels(table.index) != _taxon_labels(
                table[column]
            ):
                raise ValidationError(
                    "Fall-speed taxon column conflicts with its index"
                )
            table = table.set_index(column)
        elif table.index.name is None:
            raise ValidationError("Fall-speed table requires a named taxon axis")
        table.index = _taxon_labels(table.index)
        if taxa is not None:
            missing = sorted(set(taxa) - set(table.index))
            if missing:
                raise ValidationError(f"Fall-speed table is missing taxa: {missing}")
            table = table.loc[taxa]
        values = validate_fall_speeds(
            table["fallspeed"], fall_speed_profile, distance_weighting
        )
        names = list(table.index)
    elif isinstance(value, pd.Series):
        series = value.copy(deep=True)
        series.index = _taxon_labels(series.index)
        if taxa is not None:
            missing = sorted(set(taxa) - set(series.index))
            if missing:
                raise ValidationError(f"Fall-speed series is missing taxa: {missing}")
            series = series.loc[taxa]
        values = validate_fall_speeds(series, fall_speed_profile, distance_weighting)
        names = list(series.index)
    else:
        values = validate_fall_speeds(value, fall_speed_profile, distance_weighting)
        names = (
            list(taxa)
            if taxa is not None
            else [f"taxon_{index + 1}" for index in range(len(values))]
        )
    return values, names


def _prepare_inputs(
    pollenLoc: pd.DataFrame,
    pollenReg: pd.DataFrame | None,
    lParams: Mapping[str, object],
    dfRadii: pd.DataFrame,
    maxRingLove: int,
    repeats: int,
    *,
    require_remaining_regional_ring: bool = False,
    allow_publication_profile: bool = False,
    allow_draw_only: bool = False,
) -> tuple[
    pd.DataFrame,
    pd.DataFrame | None,
    pd.DataFrame,
    np.ndarray,
    pd.DataFrame,
    list[str],
    int,
    int,
]:
    """Validate LOVE pollen, PPE, fall speeds, ring geometry and repeat counts.

    Local and regional counts must share the exact taxon names and order.
    Rings are ordered, nonoverlapping radial intervals in the supplied table;
    optimized LOVE can require a remaining regional ring. Return the validated
    inputs and aligned taxon axis without inferring chronology or vegetation.
    """
    local = frame(pollenLoc, "pollenLoc")
    if pollenReg is None and not allow_draw_only:
        raise ValidationError("Regional pollen is required without a draw-only source")
    regional = None if pollenReg is None else frame(pollenReg, "pollenReg")
    _, taxa, _ = sample_counts(local, "pollenLoc")
    if regional is not None:
        _, regional_taxa, _ = sample_counts(regional, "pollenReg")
        if regional_taxa != taxa:
            raise ValidationError(
                "Local and regional pollen taxa must agree exactly in name and order"
            )
    if "ppes" not in lParams:
        raise ValidationError("LOVE parameters require a ppes table")
    fall_speed_profile = str(
        parameter_value(lParams, "fall_speed_profile", DEFAULT_FALL_SPEED_PROFILE)
    )
    distance_weighting = str(parameter_value(lParams, "dwm", "lsm unstable")).lower()
    fall_speed_bounds(fall_speed_profile, distance_weighting)
    if (
        fall_speed_profile != DEFAULT_FALL_SPEED_PROFILE
        and not allow_publication_profile
    ):
        raise ValidationError(
            "The LandClim II fall-speed profile requires analytical LOVE"
        )
    ppe_table = normalise_parameters(
        frame(lParams["ppes"], "ppes"),
        taxa,
        fall_speed_profile=fall_speed_profile,
        distance_weighting=distance_weighting,
    )
    fall_speeds, _ = _fallspeeds(
        lParams,
        taxa,
        fall_speed_profile=fall_speed_profile,
        distance_weighting=distance_weighting,
    )
    if fall_speeds.shape != (len(taxa),):
        raise ValidationError("Fall-speed and pollen dimensions disagree")
    if fall_speed_profile != DEFAULT_FALL_SPEED_PROFILE and not np.array_equal(
        fall_speeds, ppe_table["fallspeed"].to_numpy(dtype=float)
    ):
        raise ValidationError(
            "LandClim II fall speeds must agree between PPE and fall-speed tables"
        )

    radii = frame(dfRadii, "dfRadii")
    required = {"inner", "outer", "mean"}
    missing = required - set(radii.columns)
    if missing:
        raise ValidationError(f"Ring table is missing columns: {sorted(missing)}")
    radii = _capture_source_radii(radii)
    _validate_source_radii(radii)
    inner = _float_array(radii["inner"], "inner")
    outer = _float_array(radii["outer"], "outer")
    mean = _float_array(radii["mean"], "mean")
    if not (
        np.isfinite(inner).all()
        and np.isfinite(outer).all()
        and np.isfinite(mean).all()
    ):
        raise ValidationError("Ring radii must be finite")
    if np.any(inner < 0) or np.any(outer <= inner):
        raise ValidationError("Every ring needs inner >= 0 and outer > inner")
    if np.any(inner[1:] < outer[:-1]):
        raise ValidationError("Rings must not overlap", reason_code="overlapping_rings")
    if np.any(mean < inner) or np.any(mean > outer):
        raise ValidationError(
            "Ring mean must lie within its interval", reason_code="invalid_ring_mean"
        )
    if np.any(np.diff(inner) < 0) or np.any(np.diff(outer) <= 0):
        raise ValidationError("Rings must be ordered outward without overlap reversal")

    maximum_ring = integer(maxRingLove, "maxRingLove")
    repeat_count = integer(repeats, "repeats")
    if maximum_ring > len(radii):
        raise ValidationError("maxRingLove exceeds the number of available rings")
    if require_remaining_regional_ring and maximum_ring >= len(radii):
        raise ValidationError("LOVEoptim requires at least one ring beyond maxRingLove")
    return (
        local,
        regional,
        ppe_table,
        fall_speeds,
        radii,
        taxa,
        maximum_ring,
        repeat_count,
    )


def _regional_cover_draws(
    draws: object | None, repeats: int, taxa: list[str], *, allow_vector: bool = True
) -> np.ndarray | None:
    """Bind supplied draws to repeats and validate source-rounded closure."""
    if draws is None:
        return None
    _validate_draw_taxa(draws, taxa, "regional_cover_draws")
    _reject_nested_taxon_labels(draws, "regional_cover_draws", allow_top_level=True)
    values = _float_array(draws, "regional_cover_draws")
    _validate_regional_source_bounds(draws, values)
    if values.ndim == 1 and repeats == 1 and allow_vector:
        values = values[None, :]
    if values.shape != (repeats, len(taxa)):
        raise ValidationError("regional_cover_draws must have shape (repeats, taxa)")
    _validate_regional_cover(values)
    return values


def _validate_regional_source_bounds(source: object, values: np.ndarray) -> None:
    """Refuse known source components rounded onto a misleading boundary."""
    if np.any(values == 0):
        _refuse_lost_pollen_support(source, "regional_cover_draws")
    if not np.any(values == 1):
        return
    for item in _pollen_source_values(source):
        if type(item) in (str, bytes, np.str_, np.bytes_):
            try:
                text = (
                    item.decode("ascii") if isinstance(item, bytes) else cast(str, item)
                )
                item = Decimal(text)
            except (InvalidOperation, UnicodeDecodeError) as error:
                raise ValidationError(
                    "regional_cover_draws must contain fractions"
                ) from error
        if isinstance(item, Decimal) and not item.is_finite():
            continue
        if (
            type(item) in (int, float, Decimal, Fraction)
            or isinstance(item, (np.integer, np.floating))
        ) and (cast(Any, item) < 0 or cast(Any, item) > 1):
            raise ValidationError("regional_cover_draws must contain fractions")


def _validate_regional_cover(values: np.ndarray) -> None:
    """Admit fractions closed within the source's percentage-rounding bound."""
    # REVEALS rounds percentages to 0.001 before converting to fractions.
    rounding_bound = values.shape[-1] * 0.000005 + 1e-12
    if (
        not np.isfinite(values).all()
        or np.any(values < 0)
        or np.any(values > 1)
        or np.any(values.sum(axis=-1) <= 0)
        or not np.allclose(values.sum(axis=-1), 1, rtol=0, atol=rounding_bound)
    ):
        raise ValidationError(
            "regional_cover_draws must be closed fractions, not percentages"
        )


def _regional_cover(
    regional: pd.DataFrame | None,
    ppe_table: pd.DataFrame,
    params: Mapping[str, object],
    rng: np.random.Generator,
    stochastic: bool,
    draws: object | None,
    repeat_index: int,
) -> np.ndarray:
    """Select an explicit regional cover draw or estimate it with REVEALS.

    Explicit draws are taxon-aligned fractions closed within the declared
    REVEALS percentage-rounding bound; their values are not renormalized.
    The REVEALS path converts its percent means to fractions for the LOVE step.
    """
    if draws is not None:
        values = _float_array(draws, "regional_cover_draws")
        one_dimensional = values.ndim == 1
        if values.ndim == 1:
            values = values[None, :]
        if repeat_index >= len(values) or values.shape[1] != len(ppe_table):
            raise ValidationError(
                "regional_cover_draws must have shape (repeats, taxa)"
            )
        cover = vector(values[repeat_index], "regional_cover_draw", nonnegative=True)
        if np.any(cover == 0) or np.any(cover == 1):
            if isinstance(draws, pd.DataFrame):
                source_row: object = draws.iloc[repeat_index]
            elif isinstance(draws, pd.Series) or one_dimensional:
                source_row = draws
            elif type(draws) in (list, tuple, np.ndarray, np.ma.MaskedArray):
                source_row = cast(Any, draws)[repeat_index]
            else:
                source_row = None
            _validate_regional_source_bounds(source_row, cover)
        _validate_regional_cover(cover)
        return cover

    if regional is None:
        raise ValidationError(
            "Regional pollen is required without supplied cover draws"
        )
    result = REVEALSinR(
        regional,
        ppe_table,
        tBasin=str(parameter_value(params, "tBasinRegional", "lake")),
        dBasin=integer(
            parameter_value(params, "dBasinRegional"), "dBasinRegional", minimum=10
        ),
        dwm=str(parameter_value(params, "dwm", "lsm unstable")),
        n=1,
        verbose=False,
        rng=rng,
        stochastic=stochastic,
    )
    columns = [f"{taxon}.mean" for taxon in _taxon_labels(ppe_table.index)]
    if (
        len(result) != 1
        or result.columns.has_duplicates
        or any(column not in result.columns for column in columns)
    ):
        raise ValidationError("REVEALS output does not identify unique taxon means")
    return result.loc[:, columns].iloc[0].to_numpy(dtype=float) / 100


SUMMARY_EXACT_WORK_BUDGET = 500_000


def _finite_rational(value: Fraction) -> float:
    """Round a rational, leaving overflow or nonzero underflow unresolved."""
    try:
        result = float(value)
    except OverflowError:
        return float("nan")
    if not np.isfinite(result) or (value and result == 0):
        return float("nan")
    return result


def _recover_overflowed_summaries(
    values: np.ndarray, summaries: dict[str, np.ndarray], mean_na_rm: bool
) -> None:
    """Recover finite binary64 populations with one order-independent budget."""
    counts = np.sum(np.isfinite(values), axis=0)
    eligible = (counts > 0) & ~np.any(np.isinf(values), axis=0)
    masks: dict[str, np.ndarray] = {}
    for name in summaries:
        mask = ~np.isfinite(summaries[name]) & eligible
        if name == "mean" and not mean_na_rm:
            mask &= ~np.any(np.isnan(values), axis=0)
        if name == "SD":
            mask &= counts >= 2
        masks[name] = mask
    work = sum(
        int(counts[i, j]) for mask in masks.values() for i, j in np.argwhere(mask)
    )
    if work > SUMMARY_EXACT_WORK_BUDGET or values.dtype != np.dtype(float):
        for name, mask in masks.items():
            summaries[name][mask] = np.nan
        return
    for name, mask in masks.items():
        for ring, taxon in np.argwhere(mask):
            observations = values[:, ring, taxon]
            observations = observations[np.isfinite(observations)]
            if name == "SD":
                # Center before scaling if the span is representable, keeping
                # adjacent large values distinct; otherwise scale first.
                with np.errstate(over="ignore", under="ignore", invalid="ignore"):
                    low_value, high_value = np.min(observations), np.max(observations)
                    span = high_value - low_value
                    if np.isfinite(span) and span > 0:
                        normalized = (observations - low_value) / span
                        scale = span
                    else:
                        scale = np.max(np.abs(observations))
                        normalized = observations / scale
                    recovered = np.std(normalized, ddof=1) * scale
                summaries[name][ring, taxon] = (
                    recovered if np.isfinite(recovered) and recovered > 0 else np.nan
                )
                continue
            if name == "mean":
                exact = sum(
                    (Fraction.from_float(float(item)) for item in observations),
                    Fraction(),
                ) / len(observations)
            else:
                probability = 0.1 if name == "Q10" else 0.9
                ordered = np.sort(observations)
                position = (len(ordered) - 1) * probability
                left = int(position)
                right = min(left + 1, len(ordered) - 1)
                weight = Fraction.from_float(position - left)
                a = Fraction.from_float(float(ordered[left]))
                b = Fraction.from_float(float(ordered[right]))
                exact = a * (1 - weight) + b * weight
            summaries[name][ring, taxon] = _finite_rational(exact)


def _recover_signed_means(
    values: np.ndarray, mean: np.ndarray, mean_na_rm: bool
) -> None:
    """Round mixed-sign binary64 means from exact represented observations."""
    if values.dtype != np.dtype(float):
        return
    eligible = (
        np.any(values > 0, axis=0)
        & np.any(values < 0, axis=0)
        & ~np.any(np.isinf(values), axis=0)
    )
    if not mean_na_rm:
        eligible &= ~np.any(np.isnan(values), axis=0)
    for ring, taxon in np.argwhere(eligible):
        observations = values[:, ring, taxon]
        observations = observations[np.isfinite(observations)]
        # Every finite binary64 is an integer multiple of 2**-1074.
        total = 0
        for value in observations:
            numerator, denominator = float(value).as_integer_ratio()
            total += numerator << (1074 - (denominator.bit_length() - 1))
        mean[ring, taxon] = float(Fraction(total, len(observations) << 1074))


def _summary_frames(
    values: np.ndarray,
    radii: np.ndarray,
    taxa: list[str],
    *,
    include_sd: bool = False,
    mean_na_rm: bool = True,
) -> dict[str, pd.DataFrame]:
    """Summarize replicate arrays by ring radius and taxon.

    Return mean, linear-interpolated 10th and 90th quantiles, and optional
    sample standard deviation. Missing values are omitted from the mean only
    when ``mean_na_rm`` is true; quantiles and SD omit them in either case.
    Overflowed binary64 summaries receive bounded, all-or-none recovery;
    unresolved over-budget, extended-precision, or unrepresentable results
    remain missing. The budget counts affected observations for each summary
    and does not depend on ring/taxon order. This
    fallback does not certify upstream floating-point calculations.
    For binary64 populations containing both signs, the mean is instead
    rounded from the exact represented values; this can differ from the
    historical NumPy accumulation. The integer accumulator works per cell and
    rounds only once, including a signed zero when a nonzero mean underflows.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        mean = np.nanmean(values, axis=0) if mean_na_rm else np.mean(values, axis=0)
        summaries: dict[str, np.ndarray] = {
            "mean": mean,
            "Q10": np.nanquantile(values, 0.1, axis=0, method="linear"),
            "Q90": np.nanquantile(values, 0.9, axis=0, method="linear"),
        }
        if include_sd:
            standard_deviation = np.nanstd(values, axis=0, ddof=1)
            low = np.nanmin(values, axis=0)
            high = np.nanmax(values, axis=0)
            # Equal finite stored observations have exactly zero sample spread.
            # Keep singleton and nonfinite populations under nanstd semantics.
            constant = (
                np.isfinite(low)
                & np.isfinite(high)
                & (low == high)
                & (np.sum(~np.isnan(values), axis=0) >= 2)
            )
            standard_deviation[constant] = 0
            with np.errstate(over="ignore", under="ignore", invalid="ignore"):
                spread = high - low
                scale = np.maximum(np.abs(low), np.abs(high))
                # Recenter when mean rounding can dominate a small spread;
                # this threshold selects a fallback, not an error certificate.
                near_equal = spread <= np.sqrt(np.finfo(float).eps) * scale
            # A nonzero SD can still be inaccurate when its intermediate
            # variance is subnormal; rescale before squaring in that regime.
            subnormal_variance = standard_deviation < np.sqrt(np.finfo(float).tiny)
            vulnerable = (
                np.isfinite(low)
                & np.isfinite(high)
                & (spread > 0)
                & (subnormal_variance | near_equal)
            )
            for ring, taxon in np.argwhere(vulnerable):
                observations = values[:, ring, taxon]
                observations = observations[np.isfinite(observations)]
                if len(observations) < 2 or np.all(observations == observations[0]):
                    continue
                with np.errstate(over="ignore", under="ignore", invalid="ignore"):
                    differences = observations - observations[0]
                    scale = np.max(np.abs(differences))
                    recovered = np.std(differences / scale, ddof=1) * scale
                standard_deviation[ring, taxon] = (
                    recovered if np.isfinite(recovered) and recovered > 0 else np.nan
                )
            summaries["SD"] = standard_deviation
        _recover_overflowed_summaries(values, summaries, mean_na_rm)
        _recover_signed_means(values, summaries["mean"], mean_na_rm)
    return {
        name: pd.DataFrame(array, index=radii, columns=taxa)
        for name, array in summaries.items()
    }
