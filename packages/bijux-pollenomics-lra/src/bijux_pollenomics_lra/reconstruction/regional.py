"""Reconstruction regional for the LRA engine."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import cast
import warnings

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.dispersal.kernels import (
    BASIN_TYPES,
    METHODS,
    DispersalFactorK,
)
from bijux_pollenomics_lra.dispersal.rounding import r_round
from bijux_pollenomics_lra.models.configuration import RevealsDrawPrecision
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    DEFAULT_FALL_SPEED_PROFILE,
    _float_array,
    _validate_draw_taxa,
    finite_number,
    frame,
    integer,
    matrix,
    normalise_parameters,
    rng_from,
    vector,
)
from bijux_pollenomics_lra.provenance.typed_identity import (
    TYPED_IDENTITY_VERSION,
    TypedIdentityError,
    typed_axis_canonical_json,
    typed_sha256_object,
)
from bijux_pollenomics_lra.reconstruction.draws import (
    _multinomial_pollen_total,
    _multinomial_probabilities,
    _percentage_multinomial_denominator,
    rmultinom_reveals,
    rnorm_reveals,
)
from bijux_pollenomics_lra.reconstruction.regional_inputs import (
    _normalise_ppe_table,
    _pollen_float_array,
    _pollen_source_values,
)

PPEFunction = Callable[[int, np.ndarray, np.ndarray], np.ndarray]

PollenFunction = Callable[..., np.ndarray]


def _reveals_percentages(
    pollen: np.ndarray, ppe: np.ndarray, deposition: np.ndarray
) -> np.ndarray:
    """Preserve ordinary B1 arithmetic and stabilize unresolved weight scales."""
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        combined = ppe * deposition[None, :]
        weighted = pollen / combined
        scale = np.sum(weighted, axis=1, keepdims=True)
        cover = 100 * pollen / (combined * scale)
        unresolved = (
            ~np.isfinite(cover).all(axis=1)
            | ~np.isclose(cover.sum(axis=1), 100.0, rtol=0, atol=1e-10)
            | np.any((pollen > 0) & (cover == 0), axis=1)
            | np.any(combined < np.finfo(float).tiny, axis=1)
            | np.any((pollen > 0) & (weighted < np.finfo(float).tiny), axis=1)
        )
        if np.any(unresolved):
            # Common units cancel before normalization. Zero-count taxa keep
            # zero weight; a positive count in each row makes its log maximum finite.
            log_weights = (
                np.log(pollen[unresolved])
                - np.log(ppe[unresolved])
                - np.log(deposition)[None, :]
            )
            shifted = log_weights - log_weights.max(axis=1, keepdims=True)
            log_normalizer = np.log(np.exp(shifted).sum(axis=1, keepdims=True))
            # Exponentiate percentages directly: an intermediate fraction can
            # underflow even when multiplying it by 100 would be representable.
            percentages = np.exp(np.log(100.0) + shifted - log_normalizer)
            cover[unresolved] = percentages * (
                100.0 / percentages.sum(axis=1, keepdims=True)
            )
    if not np.isfinite(cover).all() or not np.allclose(
        cover.sum(axis=1), 100.0, rtol=0, atol=1e-10
    ):
        raise ValidationError("REVEALS normalization is numerically unresolved")
    if np.any((pollen > 0) & (cover == 0)):
        raise ValidationError(
            "REVEALS positive cover lost to numerical underflow",
            reason_code="positive_reveals_cover_unresolved",
        )
    return np.asarray(cover)


def reveals_cover(
    pollen: object,
    ppe: object,
    deposition: object,
    *,
    round_digits: int | None = 3,
) -> np.ndarray:
    """Evaluate REVEALS equation B1 for one pollen/PPE realization."""
    pollen_values = vector(_pollen_float_array(pollen), "pollen", nonnegative=True)
    ppe_values = vector(ppe, "ppe", nonnegative=True)
    deposition_values = vector(
        _float_array(deposition, "deposition").reshape(-1),
        "deposition",
    )
    if not (pollen_values.shape == ppe_values.shape == deposition_values.shape):
        raise ValidationError(
            "pollen, PPE, and deposition must have the same number of taxa"
        )
    if not np.any(pollen_values > 0):
        raise ValidationError("Pollen total must be positive")
    if np.any(ppe_values <= 0) or np.any(deposition_values <= 0):
        raise ValidationError("PPE and deposition factors must be strictly positive")

    cover = _reveals_percentages(
        pollen_values[None, :], ppe_values[None, :], deposition_values
    )[0]
    return (
        np.asarray(r_round(cover, round_digits)) if round_digits is not None else cover
    )


def _reveals_cover_batch(
    pollen: object,
    ppe: object,
    deposition: np.ndarray,
    *,
    draw_precision: str = RevealsDrawPrecision.SOURCE_ROUNDED.value,
) -> np.ndarray:
    """Evaluate equation B1 for an already dimensioned draw batch."""
    pollen_values = matrix(pollen, "pollen draws", nonnegative=True)
    ppe_values = matrix(ppe, "PPE draws")
    if pollen_values.shape != ppe_values.shape:
        raise ValidationError(f"ppe_draws must have shape {pollen_values.shape}")
    if pollen_values.shape[1] != len(deposition):
        raise ValidationError("Deposition and pollen taxon dimensions disagree")
    if np.any(~np.any(pollen_values > 0, axis=1)):
        raise ValidationError("Pollen total must be positive")
    if np.any(ppe_values <= 0) or np.any(deposition <= 0):
        raise ValidationError("PPE and deposition factors must be strictly positive")

    cover = _reveals_percentages(pollen_values, ppe_values, deposition)
    if draw_precision == RevealsDrawPrecision.SOURCE_ROUNDED.value:
        return np.asarray(r_round(cover, 3), dtype=float)
    if draw_precision == RevealsDrawPrecision.UNROUNDED.value:
        return np.asarray(cover, dtype=float)
    raise ValidationError("Unknown REVEALS draw_precision")


def _unrounded_draw_standard_deviation(samples: np.ndarray) -> np.ndarray:
    """Scale centered stored draws before squaring; refuse lost nonzero spread."""
    lower = np.min(samples, axis=0)
    upper = np.max(samples, axis=0)
    span = upper - lower
    varying = span > 0
    with np.errstate(under="ignore", invalid="ignore"):
        centered = np.divide(
            samples - lower, span, out=np.zeros_like(samples), where=varying
        )
        result = np.std(centered, axis=0, ddof=1) * span
    if np.any(varying & ((result == 0) | ~np.isfinite(result))):
        raise ValidationError(
            "Unrounded REVEALS draw spread cannot be represented",
            reason_code="reveals_draw_spread_unresolved",
        )
    return np.asarray(result)


def REVEALS(
    pollen: object,
    n: int = 1000,
    ppes: object | None = None,
    ppefun: PPEFunction | None = None,
    deposition: object | None = None,
    pollenfun: PollenFunction | None = None,
    writeresults: bool = False,
    verbose: bool = False,
    *,
    rng: None | int | np.random.Generator = None,
    stochastic: bool = True,
    ppe_draws: object | None = None,
    pollen_draws: object | None = None,
    return_samples: bool = False,
    output_dir: str | Path = ".",
    draw_precision: str = RevealsDrawPrecision.SOURCE_ROUNDED.value,
) -> dict[str, np.ndarray]:
    """Run Python REVEALS for one coordinate-prefixed pollen sample.

    Explicit ``ppe_draws`` and ``pollen_draws`` use shape ``(n, taxa)`` and
    override callbacks and RNG sampling.  They are the paired-parity interface.
    They are positional: labelled tables are refused because this low-level
    entry point has no authoritative taxon axis.
    """
    if draw_precision not in (
        RevealsDrawPrecision.SOURCE_ROUNDED.value,
        RevealsDrawPrecision.UNROUNDED.value,
    ):
        raise ValidationError("Unknown REVEALS draw_precision")
    n = integer(n, "n")
    generator = rng_from(rng)
    row = _pollen_float_array(pollen, skip_first=True).reshape(-1)
    if len(row) < 2 or not np.isfinite(row).all():
        raise ValidationError(
            "pollen must be a finite coordinate followed by taxon counts"
        )
    counts = vector(row[1:], "pollen counts", nonnegative=True)
    if not np.any(counts > 0):
        raise ValidationError("Pollen total must be positive")
    if stochastic and pollen_draws is None and pollenfun is None:
        total = _multinomial_pollen_total(counts)
        _multinomial_probabilities(counts, total)
        _percentage_multinomial_denominator(counts, total)
    ppe_table = _normalise_ppe_table(ppes, len(counts))
    deposition_values = vector(
        _float_array(deposition, "deposition").reshape(-1),
        "deposition",
        positive=True,
    )
    if deposition_values.shape != counts.shape:
        raise ValidationError("Deposition and pollen taxon dimensions disagree")

    expected_shape = (n, len(counts))
    means = ppe_table["ppe"].to_numpy(dtype=float)
    errors = ppe_table["ppe.error"].to_numpy(dtype=float)
    _validate_draw_taxa(ppe_draws, None, "ppe_draws")
    _validate_draw_taxa(pollen_draws, None, "pollen_draws")
    sampled_ppe = (
        _float_array(ppe_draws, "ppe_draws")
        if ppe_draws is not None
        else np.empty(expected_shape, dtype=float)
    )
    sampled_pollen = (
        _pollen_float_array(pollen_draws)
        if pollen_draws is not None
        else np.empty(expected_shape, dtype=float)
    )
    if sampled_ppe.shape != expected_shape:
        raise ValidationError(f"ppe_draws must have shape {expected_shape}")
    if sampled_pollen.shape != expected_shape:
        raise ValidationError(f"pollen_draws must have shape {expected_shape}")

    for iteration in range(n):
        if ppe_draws is None and ppefun is not None:
            alpha = vector(
                _float_array(ppefun(len(means), means.copy(), errors.copy()), "ppe"),
                "ppe",
                positive=True,
            )
            if alpha.shape != counts.shape:
                raise ValidationError(
                    "pollen, PPE, and deposition must have the same number of taxa"
                )
            sampled_ppe[iteration] = alpha
        elif ppe_draws is None and stochastic:
            sampled_ppe[iteration] = rnorm_reveals(
                len(means), means, errors, rng=generator
            )
        elif ppe_draws is None:
            sampled_ppe[iteration] = means

        # Every PPE source must be admissible before this repeat samples pollen.
        vector(sampled_ppe[iteration], "PPE", positive=True)

        if pollen_draws is None and pollenfun is not None:
            pollen_values = vector(
                _pollen_float_array(pollenfun(n=1, pollen=counts.copy())).reshape(-1),
                "pollen",
                nonnegative=True,
            )
            if pollen_values.shape != counts.shape:
                raise ValidationError(
                    "pollen, PPE, and deposition must have the same number of taxa"
                )
            sampled_pollen[iteration] = pollen_values
        elif pollen_draws is None and stochastic:
            sampled_pollen[iteration] = rmultinom_reveals(
                n=1, pollen=counts, rng=generator
            ).reshape(-1)
        elif pollen_draws is None:
            sampled_pollen[iteration] = counts

    samples = _reveals_cover_batch(
        sampled_pollen,
        sampled_ppe,
        deposition_values,
        draw_precision=draw_precision,
    )

    if n > 1:
        if draw_precision == RevealsDrawPrecision.UNROUNDED.value:
            standard_deviation = _unrounded_draw_standard_deviation(samples)
        else:
            standard_deviation = samples.std(axis=0, ddof=1)
            # Repeated identical stored values have no sample spread even when
            # floating-point mean rounding would create a spurious residual.
            standard_deviation[np.all(samples == samples[0], axis=0)] = 0
    else:
        standard_deviation = np.full(len(counts), np.nan)

    result: dict[str, np.ndarray] = {
        "meansim": samples.mean(axis=0),
        "sdsim": standard_deviation,
        "mediansim": np.median(samples, axis=0),
        "q90sim": np.quantile(samples, 0.9, axis=0, method="linear"),
        "q10sim": np.quantile(samples, 0.1, axis=0, method="linear"),
    }
    if return_samples:
        result["samples"] = samples

    if writeresults:
        raise ValidationError(
            "Numerical functions do not write artifacts; use result.write()"
        )
    if verbose:
        # Kept intentionally minimal; library code does not print each iteration.
        pass
    return result


def _check_coordinate_subtypes(values: pd.Series) -> None:
    """Reject numeric subclasses before any potentially overridden conversion."""
    types = (str, bytes, int, float, Decimal, Fraction)
    for value in _pollen_source_values(values):
        if isinstance(value, np.generic):
            if type(value) is not value.dtype.type:
                raise ValidationError("Unsupported numeric pollen coordinate type")
        elif isinstance(value, types) and type(value) not in types:
            raise ValidationError("Unsupported numeric pollen coordinate type")


def _check_coordinate_identity(values: pd.Series) -> None:
    """Refuse distinct source keys that become indistinguishable as binary64."""
    seen: dict[float, Fraction] = {}
    unsupported = False
    for value in _pollen_source_values(values):
        trusted = type(value) in (
            str,
            bytes,
            np.str_,
            np.bytes_,
            int,
            float,
            Decimal,
            Fraction,
        )
        trusted_numpy = (
            isinstance(value, np.generic) and type(value) is value.dtype.type
        )
        if not trusted and not trusted_numpy:
            # Inspect all known values without repeating opaque conversions.
            unsupported = True
            continue
        numeric = finite_number(value, "pollen coordinate")
        if type(value) in (str, bytes, np.str_, np.bytes_):
            text = value.decode("ascii") if isinstance(value, bytes) else str(value)
            identity = Fraction(Decimal(text))
        elif type(value) in (int, float, Decimal, Fraction):
            identity = Fraction(cast(int | float | Decimal | Fraction, value))
        elif isinstance(value, np.generic) and type(value) is value.dtype.type:
            if np.issubdtype(value.dtype, np.integer):
                identity = Fraction(int(value))
            elif np.issubdtype(value.dtype, np.floating):
                identity = Fraction(*cast(np.floating, value).as_integer_ratio())
            else:
                raise ValidationError("Unsupported numeric pollen coordinate identity")
        else:
            raise ValidationError("Unsupported numeric pollen coordinate identity")
        if identity.denominator == 1 and int(numeric) != identity.numerator:
            raise ValidationError(
                "Pollen integer coordinate loses binary64 identity",
                reason_code="coordinate_precision_loss",
            )
        if numeric in seen and seen[numeric] != identity:
            raise ValidationError(
                "Distinct pollen coordinates collide after binary64 conversion",
                reason_code="coordinate_precision_loss",
            )
        seen[numeric] = identity
    if unsupported:
        raise ValidationError("Unsupported numeric pollen coordinate type")


_REVEALS_STATISTICS = (
    ("mean", "meansim"),
    ("median", "mediansim"),
    ("q90", "q90sim"),
    ("q10", "q10sim"),
    ("sd", "sdsim"),
)


def _reveals_output_columns(pollen: pd.DataFrame) -> list[str]:
    """Reject ambiguous output labels before simulation or serialization."""
    columns = ["Distance.weighting", "Basin.type", str(pollen.columns[0])] + [
        f"{taxon}.{statistic}"
        for statistic, _ in _REVEALS_STATISTICS
        for taxon in map(str, pollen.columns[1:])
    ]
    if len(set(columns)) != len(columns):
        raise ValidationError(
            "REVEALS output column labels must be unique",
            reason_code="ambiguous_reveals_output_columns",
        )
    return columns


def checkREVEALS(
    pollen: pd.DataFrame,
    params: pd.DataFrame,
    tBasin: str,
    dBasin: int,
    dwm: str,
    n: int,
    regionCutoff: float,
    writeresults: bool = False,
    verbose: bool = False,
    *,
    fall_speed_profile: str = DEFAULT_FALL_SPEED_PROFILE,
) -> bool:
    """Validate the source wrapper's scientific and dimensional contract."""
    del writeresults
    pollen_table = frame(pollen, "pollen")
    if pollen_table.shape[1] < 2:
        raise ValidationError("pollen requires a coordinate and at least one taxon")
    if pollen_table.shape[1] == 2:
        raise ValidationError(
            "The DISQOVER 0.9.14 REVEALS source wrapper drops the single-taxon "
            "result dimension; this profile requires at least two taxa",
            reason_code="unsupported_source_taxon_dimensions",
        )
    _reveals_output_columns(pollen_table)
    _pollen_float_array(pollen_table.iloc[:, 1:])
    _check_coordinate_subtypes(pollen_table.iloc[:, 0])
    _float_array(pollen_table, "pollen")
    _check_coordinate_identity(pollen_table.iloc[:, 0])
    _pollen_float_array(pollen_table.iloc[:, 1:])
    try:
        numeric = pollen_table.apply(pd.to_numeric, errors="raise").to_numpy(float)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValidationError("pollen must contain only numeric values") from exc
    if not np.isfinite(numeric).all():
        raise ValidationError("pollen must contain only finite values")
    if np.any(numeric[:, 1:] < 0) or np.any(numeric[:, 1:].sum(axis=1) <= 0):
        raise ValidationError(
            "Pollen counts must be nonnegative with positive sample totals"
        )

    normalise_parameters(
        params,
        list(pollen_table.columns[1:]),
        fall_speed_profile=fall_speed_profile,
        distance_weighting=str(dwm).lower(),
    )
    basin_type = str(tBasin).lower()
    method = str(dwm).lower()
    if basin_type not in BASIN_TYPES:
        raise ValidationError(f"tBasin must be one of {BASIN_TYPES}")
    if method not in METHODS:
        raise ValidationError(f"dwm must be one of {METHODS}")
    basin_diameter = integer(dBasin, "dBasin", minimum=10)
    iterations = integer(n, "n")
    cutoff = float(regionCutoff)
    if not np.isfinite(cutoff) or cutoff <= 0:
        raise ValidationError("regionCutoff must be positive and finite")
    if basin_diameter / 2 > cutoff:
        raise ValidationError("Basin radius cannot exceed regionCutoff")
    if verbose and iterations < 1000:
        warnings.warn(
            "n < 1000: uncertainty summaries may be unstable",
            UserWarning,
            stacklevel=2,
        )
    return True


def _validate_sample_draw_taxa(value: object, taxa: list[str], name: str) -> None:
    """Check labelled matrices before stacking removes their axes."""
    if (
        isinstance(value, (list, tuple))
        and value
        and all(isinstance(item, pd.DataFrame) for item in value)
    ):
        for item in value:
            _validate_draw_taxa(item, taxa, name)
        return
    pending = [value]
    visited: set[int] = set()
    while pending:
        item = pending.pop()
        if isinstance(item, (pd.DataFrame, pd.Series)):
            raise ValidationError(
                f"{name} nested taxon labels require one DataFrame per sample; "
                "do not mix labelled and positional draws"
            )
        children: Iterable[object]
        if isinstance(item, np.ndarray):
            if item.dtype.kind != "O":
                continue
            children = item.flat
        elif isinstance(item, (list, tuple)):
            children = iter(item)
        else:
            continue
        if id(item) not in visited:
            visited.add(id(item))
            pending.extend(children)


def _validate_repeat_pairing(
    pollen_draws: object, ppe_draws: object
) -> dict[str, object]:
    """Preserve per-sample repeat ownership before labelled axes are discarded."""

    def labelled(value: object) -> bool:
        return bool(
            isinstance(value, (list, tuple))
            and value
            and all(isinstance(item, pd.DataFrame) for item in value)
        )

    if pollen_draws is None or ppe_draws is None:
        return {}
    pollen_labelled = labelled(pollen_draws)
    ppe_labelled = labelled(ppe_draws)
    identities: list[list[str]] = []
    for value, is_labelled in (
        (pollen_draws, pollen_labelled),
        (ppe_draws, ppe_labelled),
    ):
        keys: list[str] = []
        if is_labelled:
            assert isinstance(value, (list, tuple))
            for frame in value:
                index = frame.index
                if (
                    isinstance(index, pd.MultiIndex)
                    or not index.is_unique
                    or index.hasnans
                ):
                    raise ValidationError(
                        "REVEALS repeat labels must be unique, present, and one-dimensional"
                    )
                try:
                    keys.append(typed_axis_canonical_json(index))
                except TypedIdentityError as error:
                    raise ValidationError(
                        "REVEALS repeat label type or metadata is unsupported"
                    ) from error
        identities.append(keys)
    if pollen_labelled != ppe_labelled:
        raise ValidationError(
            "REVEALS paired draws cannot mix labelled and positional repeat identities"
        )
    if not pollen_labelled:
        return {"repeat_pairing": "positional-v1"}
    assert isinstance(pollen_draws, (list, tuple)) and isinstance(
        ppe_draws, (list, tuple)
    )
    if identities[0] != identities[1]:
        raise ValidationError(
            "REVEALS paired repeat labels or order differ within a sample"
        )
    return {
        "repeat_pairing": "labelled-ordered-v1",
        "repeat_axis_identity": {
            "typed_identity_version": TYPED_IDENTITY_VERSION,
            "algorithm": "sha256",
            "sample_ordered_sha256": [
                sha256(key.encode("utf-8")).hexdigest() for key in identities[0]
            ],
        },
    }


def _reconstruct_frame(
    pollen: pd.DataFrame,
    params: pd.DataFrame,
    tBasin: str,
    dBasin: int,
    dwm: str,
    n: int,
    regionCutoff: float,
    ppefun: PPEFunction | None,
    pollenfun: PollenFunction | None,
    writeresults: bool,
    verbose: bool,
    *,
    rng: None | int | np.random.Generator,
    stochastic: bool,
    ppe_draws: object | None,
    pollen_draws: object | None,
    output_dir: str | Path,
    collect_samples: bool,
    fall_speed_profile: str = DEFAULT_FALL_SPEED_PROFILE,
    draw_precision: str = RevealsDrawPrecision.SOURCE_ROUNDED.value,
    captured_labelled_draws: bool = False,
    captured_positional_draws: bool = False,
) -> tuple[pd.DataFrame, pd.Series, np.ndarray | None, dict[str, object]]:
    pollen_table = frame(pollen, "pollen")
    taxa = list(map(str, pollen_table.columns[1:]))
    _validate_sample_draw_taxa(ppe_draws, taxa, "ppe_draws")
    _validate_sample_draw_taxa(pollen_draws, taxa, "pollen_draws")
    pairing = _validate_repeat_pairing(pollen_draws, ppe_draws)
    parameter_table = normalise_parameters(
        params,
        taxa,
        fall_speed_profile=fall_speed_profile,
        distance_weighting=str(dwm).lower(),
    )
    basin_type = str(tBasin).lower()
    method = str(dwm).lower()
    checkREVEALS(
        pollen_table,
        parameter_table,
        basin_type,
        dBasin,
        method,
        n,
        regionCutoff,
        writeresults,
        verbose,
        fall_speed_profile=fall_speed_profile,
    )

    n = int(n)
    generator = rng_from(rng)
    deposition = np.asarray(
        [
            DispersalFactorK(
                fall_speed,
                basin_type,
                dBasin,
                method,
                regionCutoff,
            )
            for fall_speed in parameter_table["fallspeed"]
        ],
        dtype=float,
    )
    if not np.isfinite(deposition).all() or np.any(deposition <= 0):
        raise ValidationError(
            "Deposition factors are undefined or nonpositive; check model domain, "
            "basin geometry, and regionCutoff"
        )

    full_shape = (len(pollen_table), n, len(taxa))
    ppe_values = None if ppe_draws is None else _float_array(ppe_draws, "ppe_draws")
    pollen_values = None if pollen_draws is None else _pollen_float_array(pollen_draws)
    if ppe_values is not None and ppe_values.shape != full_shape:
        raise ValidationError(f"ppe_draws must have shape {full_shape}")
    if pollen_values is not None and pollen_values.shape != full_shape:
        raise ValidationError(f"pollen_draws must have shape {full_shape}")

    coordinates = _float_array(pollen_table.iloc[:, 0], "pollen coordinate")

    if captured_labelled_draws:
        assert pollen_values is not None and ppe_values is not None
        pairing["paired_draw_capture"] = {
            "version": "reveals-labelled-draw-capture-v1",
            "typed_identity_version": TYPED_IDENTITY_VERSION,
            "algorithm": "sha256",
            "scope": "captured-binary64-draw-values-and-repeat-axes",
            "excluded_metadata": ["dataframe-attrs"],
            "sha256": typed_sha256_object(
                {
                    "repeat_axis_identity": pairing["repeat_axis_identity"],
                    "taxa": taxa,
                    "sample_coordinates": coordinates,
                    "pollen_values": pollen_values,
                    "ppe_values": ppe_values,
                }
            ),
        }

    if captured_positional_draws:
        assert pollen_values is not None and ppe_values is not None
        pairing["paired_draw_capture"] = {
            "version": "reveals-positional-draw-capture-v1",
            "typed_identity_version": TYPED_IDENTITY_VERSION,
            "algorithm": "sha256",
            "scope": "captured-binary64-draw-values-and-positional-order",
            "sha256": typed_sha256_object(
                {
                    "taxa": taxa,
                    "sample_coordinates": coordinates,
                    "pollen_values": pollen_values,
                    "ppe_values": ppe_values,
                }
            ),
        }

    rows: list[list[object]] = []
    all_samples = np.empty(full_shape, dtype=float) if collect_samples else None

    counts = _pollen_float_array(pollen_table.iloc[:, 1:])
    pollen_rows = np.column_stack((coordinates, counts))
    for sample_index, row in enumerate(pollen_rows):
        result = REVEALS(
            row,
            n,
            parameter_table[["ppe", "ppe.error"]],
            ppefun,
            deposition,
            pollenfun,
            writeresults,
            verbose,
            rng=generator,
            stochastic=stochastic,
            ppe_draws=(None if ppe_values is None else ppe_values[sample_index]),
            pollen_draws=(
                None if pollen_values is None else pollen_values[sample_index]
            ),
            return_samples=collect_samples,
            output_dir=output_dir,
            draw_precision=draw_precision,
        )
        rows.append(
            [method, basin_type, row[0]]
            + [
                float(value)
                for _, result_key in _REVEALS_STATISTICS
                for value in result[result_key]
            ]
        )
        if collect_samples and all_samples is not None:
            all_samples[sample_index] = result["samples"]

    columns = _reveals_output_columns(pollen_table)
    output = pd.DataFrame(rows, columns=columns, index=pollen_table.index)
    deposition_series = pd.Series(deposition, index=taxa, name="K", dtype=float)
    output.attrs.update(
        {
            "reference_package": "disqover",
            "reference_version": "0.9.14",
            "native": True,
            "stochastic": bool(stochastic),
            "deposition": deposition_series.to_dict(),
        }
    )
    if draw_precision == RevealsDrawPrecision.UNROUNDED.value:
        output.attrs["draw_precision"] = draw_precision

    if writeresults:
        raise ValidationError(
            "Numerical functions do not write artifacts; use result.write()"
        )

    return output, deposition_series, all_samples, pairing


def REVEALSinR(
    pollen: pd.DataFrame,
    params: pd.DataFrame,
    tBasin: str,
    dBasin: int,
    dwm: str = "lsm unstable",
    n: int = 1000,
    regionCutoff: float = 100_000,
    ppefun: PPEFunction | None = None,
    pollenfun: PollenFunction | None = None,
    writeresults: bool = False,
    verbose: bool = True,
    *,
    rng: None | int | np.random.Generator = None,
    stochastic: bool = True,
    ppe_draws: object | None = None,
    pollen_draws: object | None = None,
    output_dir: str | Path = ".",
) -> pd.DataFrame:
    """Return the source-compatible REVEALS result table."""
    output, _, _, _ = _reconstruct_frame(
        pollen,
        params,
        tBasin,
        dBasin,
        dwm,
        n,
        regionCutoff,
        ppefun,
        pollenfun,
        writeresults,
        verbose,
        rng=rng,
        stochastic=stochastic,
        ppe_draws=ppe_draws,
        pollen_draws=pollen_draws,
        output_dir=output_dir,
        collect_samples=False,
    )
    return output
