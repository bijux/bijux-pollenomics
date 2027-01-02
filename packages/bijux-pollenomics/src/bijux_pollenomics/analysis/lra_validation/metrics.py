"""Target-specific descriptive scores; none alone constitutes final acceptance."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from itertools import chain
from math import fsum, hypot, isclose, isqrt, ldexp, log, sqrt
from sys import float_info
from typing import Literal

from .contracts import ValidationRefusal, finite_number, required_identity


@dataclass(frozen=True)
class CompositionScore:
    """A single observation's explicit taxon denominator and fraction-unit errors.

    Mean signed bias over a closed composition cancels by construction. Use
    signed_error_by_taxon across independent sites to assess directional bias;
    the composition-level bias is not an accuracy or calibration criterion.
    """

    target: str
    status: str
    taxon_count: int
    scored_taxon_count: int
    missing_observed_taxa: tuple[str, ...]
    mae_fraction: float | None
    rmse_fraction: float | None
    bias_fraction: float | None
    total_variation: float | None
    count_conditioned_deviance: float | None = None
    observed_total_count: int | None = None
    zero_probability_positive_count: bool = False
    signed_error_by_taxon: tuple[tuple[str, float], ...] = ()

    def as_dict(self) -> dict[str, object]:
        """Render finite JSON-safe scores; impossible predictions have explicit flags."""
        return {field: getattr(self, field) for field in self.__dataclass_fields__}


@dataclass(frozen=True)
class CompositionAdmission:
    """Validated fractions and their signed binary64 mass residual."""

    fractions: dict[str, float]
    mass_residual: float


def admit_composition(
    values: Mapping[str, float], *, historical_arithmetic: bool = False
) -> CompositionAdmission:
    """Validate the declared axis without altering supplied fraction values.

    The existing absolute tolerance is an admission policy, not a numerical
    error bound for every producer. The residual includes subtraction of one in
    the compensated sum; weighted producers still require their own qualification.
    """
    if not values:
        raise ValidationRefusal(
            "empty_composition", "Composition must name at least one taxon"
        )
    result = {
        required_identity(key): finite_number(value) for key, value in values.items()
    }
    if any(value < 0 or value > 1 for value in result.values()):
        raise ValidationRefusal(
            "invalid_composition", "Negative or out-of-range fractions cannot be scored"
        )
    residual = fsum(chain(result.values(), (-1.0,)))
    admitted = (
        isclose(sum(result.values()), 1.0, rel_tol=0, abs_tol=1e-9)
        if historical_arithmetic
        else abs(residual) <= 1e-9
    )
    if not admitted:
        raise ValidationRefusal(
            "unclosed_composition",
            "Fractions must sum to one without implicit renormalization. "
            f"Signed mass residual: {residual:.17g}",
        )
    return CompositionAdmission(result, residual)


def closed_composition(
    values: Mapping[str, float], *, historical_arithmetic: bool = False
) -> dict[str, float]:
    """Require named fractions with an explicit closed taxon denominator."""
    return admit_composition(
        values, historical_arithmetic=historical_arithmetic
    ).fractions


def _checked_unit_distance(
    value: float,
    method: str,
    prediction: Mapping[str, float],
    observation: Mapping[str, float],
) -> float:
    if not 0.0 <= value <= 1.0:
        prediction_residual = fsum(chain(prediction.values(), (-1.0,)))
        observation_residual = fsum(chain(observation.values(), (-1.0,)))
        raise ValidationRefusal(
            "distance_outside_unit_interval",
            f"{method} is outside [0, 1]: {value:.17g}. Signed mass residuals: "
            f"predicted {prediction_residual:.17g}, observed {observation_residual:.17g}",
        )
    return value


HellingerArithmeticProfile = Literal["stable", "source-compatible-22c6e480"]


def hellinger_distance(
    predicted: Mapping[str, float],
    observed: Mapping[str, float],
    *,
    arithmetic_profile: HellingerArithmeticProfile = "stable",
) -> float:
    """Distance on a shared taxon axis with explicit arithmetic provenance.

    The stable default preserves small representable distances and refuses
    results outside the unit interval. The source-compatible profile retains
    the arithmetic order of the named historical source, including
    its cancellation and underflow limitations; it supplies no tolerance allowance.
    """
    if arithmetic_profile not in ("stable", "source-compatible-22c6e480"):
        raise ValueError("Unknown Hellinger arithmetic profile")
    historical = arithmetic_profile == "source-compatible-22c6e480"
    prediction = closed_composition(predicted, historical_arithmetic=historical)
    observation = closed_composition(observed, historical_arithmetic=historical)
    if set(prediction) != set(observation):
        raise ValidationRefusal(
            "taxon_denominator_mismatch", "Hellinger taxon keys must match"
        )
    if arithmetic_profile == "source-compatible-22c6e480":
        # The source used Python 3.11's left-to-right float sum. Accumulate
        # explicitly because newer Python versions compensate builtin sum.
        total = 0.0
        for taxon in prediction:
            total += (sqrt(prediction[taxon]) - sqrt(observation[taxon])) ** 2
        return sqrt(0.5 * total)
    # Rationalize the root difference before taking its scaled Euclidean norm.
    # Separate square roots can coincide for distinct adjacent fractions, and
    # squaring a representable root difference can underflow before the norm.
    distance = hypot(
        *(
            (prediction[taxon] - observation[taxon])
            / (sqrt(prediction[taxon]) + sqrt(observation[taxon]))
            if prediction[taxon] or observation[taxon]
            else 0.0
            for taxon in prediction
        )
    ) / sqrt(2.0)
    if distance > 1.0:
        # Near the upper endpoint, subtract twice the square-root overlap
        # from the combined mass without rounding that mass separately.
        overlap = (
            -2.0 * sqrt(prediction[taxon]) * sqrt(observation[taxon])
            for taxon in prediction
        )
        residual = fsum(
            chain(prediction.values(), observation.values(), (-2.0,), overlap)
        )
        distance = sqrt(1.0 + 0.5 * residual)
    return _checked_unit_distance(
        distance, "Hellinger distance", prediction, observation
    )


def _round_subnormal_boundary_rmse(errors: list[float]) -> float:
    """Round RMS at the subnormal boundary from exact binary64 error units."""
    unit_exponent = float_info.min_exp - float_info.mant_dig
    units_per_one = 1 << -unit_exponent
    squared_units = 0
    for error in errors:
        numerator, denominator = error.as_integer_ratio()
        units = abs(numerator) * (units_per_one // denominator)
        squared_units += units * units
    count = len(errors)
    lower = isqrt(squared_units // count)
    # RMS in units is sqrt(S/n); its rounding midpoint is lower + 1/2.
    # Compare 4*S with n*(2*lower+1)^2 exactly, choosing the even tie.
    midpoint = count * (2 * lower + 1) ** 2
    if 4 * squared_units > midpoint or (4 * squared_units == midpoint and lower % 2):
        lower += 1
    return ldexp(float(lower), unit_exponent)


def _score(
    target: str,
    predicted: Mapping[str, float],
    observed: Mapping[str, float | None],
    *,
    historical_arithmetic: bool = False,
) -> CompositionScore:
    prediction = closed_composition(
        predicted, historical_arithmetic=historical_arithmetic
    )
    if set(prediction) != set(observed):
        raise ValidationRefusal(
            "taxon_denominator_mismatch",
            "Predicted and observed taxon keys must match; absence is not zero",
        )
    missing = tuple(sorted(key for key, value in observed.items() if value is None))
    present = {
        key: finite_number(value)
        for key, value in observed.items()
        if value is not None
    }
    if any(value < 0 or value > 1 for value in present.values()) or (
        sum(present.values()) > 1 + 1e-9
        if historical_arithmetic
        else fsum(chain(present.values(), (-1.0,))) > 1e-9
    ):
        raise ValidationRefusal(
            "invalid_composition",
            "Observed fractions exceed their declared denominator",
        )
    if missing:
        # A partial composition cannot silently become a different denominator.
        return CompositionScore(
            target,
            "missing_observation",
            len(prediction),
            0,
            missing,
            None,
            None,
            None,
            None,
        )
    closed_composition(present, historical_arithmetic=historical_arithmetic)
    errors = [prediction[key] - present[key] for key in sorted(prediction)]
    n = len(errors)
    mean_squared_error = sum(value * value for value in errors) / n
    rmse = sqrt(mean_squared_error)
    if mean_squared_error < float_info.min and any(errors):
        # Scaling avoids lost precision when squared errors become subnormal.
        # Normal mean-square arithmetic retains its existing rounding.
        scale = max(abs(value) for value in errors)
        rmse = scale * (hypot(*(value / scale for value in errors)) / sqrt(n))
        if rmse < 1.5 * float_info.min:
            # Subnormal outputs and this adjacent normal range share minimum spacing.
            # The margin covers rounded seam crossings; integer units stay below 2**53.
            rmse = _round_subnormal_boundary_rmse(errors)
    absolute_error = [abs(value) for value in errors]
    variation = 0.5 * sum(absolute_error)
    if not historical_arithmetic and variation > 1.0:
        # Recheck from the original components so each subtraction contributes
        # both binary64 operands to the compensated upper-bound calculation.
        variation = _checked_unit_distance(
            0.5
            * fsum(
                component
                for key in prediction
                for component in (
                    max(prediction[key], present[key]),
                    -min(prediction[key], present[key]),
                )
            ),
            "Total variation",
            prediction,
            present,
        )
    return CompositionScore(
        target,
        "scored",
        n,
        n,
        (),
        sum(absolute_error) / n,
        rmse,
        sum(errors) / n,
        variation,
        signed_error_by_taxon=tuple(
            (key, prediction[key] - present[key]) for key in sorted(prediction)
        ),
    )


def score_vegetation(
    predicted: Mapping[str, float], observed: Mapping[str, float | None]
) -> CompositionScore:
    """Score matched-support vegetation fractions; missing observations stay missing.

    Temporal, spatial, taxonomy and observational-independence admission must be
    evidenced by the caller. This arithmetic routine cannot establish that support.
    """
    return _score("vegetation_cover", predicted, observed)


PollenDevianceProfile = Literal["bounded-decimal", "source-compatible-f2c3fd6d"]


def score_pollen(
    predicted: Mapping[str, float],
    observed_counts: Mapping[str, int | None],
    *,
    deviance_profile: PollenDevianceProfile = "bounded-decimal",
) -> CompositionScore:
    """Score raw counts against frozen predicted composition, conditioning on total.

    Multinomial deviance is 2*sum(count*ln(count/(total*probability))). Zero observed
    counts contribute zero, without pseudocounts. A positive count predicted with
    zero probability has infinite deviance, represented by an explicit failure
    flag and null numeric field so persisted JSON remains standards-compliant.
    The default encloses the likelihood ratio before rounding. The historical
    profile preserves the log-difference arithmetic of the recorded source.
    """
    if deviance_profile not in ("bounded-decimal", "source-compatible-f2c3fd6d"):
        raise ValueError("Unknown pollen deviance arithmetic profile")
    historical_arithmetic = deviance_profile == "source-compatible-f2c3fd6d"
    prediction = closed_composition(
        predicted, historical_arithmetic=historical_arithmetic
    )
    if set(prediction) != set(observed_counts):
        raise ValidationRefusal(
            "taxon_denominator_mismatch", "Pollen count keys must match predicted taxa"
        )
    for count in observed_counts.values():
        if count is not None and (
            isinstance(count, bool) or not isinstance(count, int) or count < 0
        ):
            raise ValidationRefusal(
                "invalid_pollen_counts",
                "Pollen observations must be nonnegative integer counts or null",
            )
    missing = tuple(
        sorted(key for key, value in observed_counts.items() if value is None)
    )
    if missing:
        return CompositionScore(
            "pollen_composition",
            "missing_observation",
            len(prediction),
            0,
            missing,
            None,
            None,
            None,
            None,
        )
    counts = {key: value for key, value in observed_counts.items() if value is not None}
    total = sum(counts.values())
    if total > 2**53:
        raise ValidationRefusal(
            "pollen_count_precision_exceeded",
            "Count total exceeds exact binary64 integer precision",
        )
    if total == 0:
        return CompositionScore(
            "pollen_composition",
            "zero_total_count",
            len(prediction),
            0,
            (),
            None,
            None,
            None,
            None,
            observed_total_count=0,
        )
    score = _score(
        "pollen_composition",
        prediction,
        {key: count / total for key, count in counts.items()},
        historical_arithmetic=historical_arithmetic,
    )
    impossible = any(
        count > 0 and prediction[key] == 0 for key, count in counts.items()
    )
    deviance: float | None = None
    if not impossible:
        if deviance_profile == "source-compatible-f2c3fd6d":
            deviance = max(
                0.0,
                2
                * sum(
                    count * (log(count / total) - log(prediction[key]))
                    for key, count in counts.items()
                    if count > 0
                ),
            )
        else:
            from .pollen_deviance import certified_pollen_deviance

            deviance = certified_pollen_deviance(
                [
                    (counts[key], prediction[key])
                    for key in sorted(counts)
                    if counts[key]
                ],
                total,
            )
    return replace(
        score,
        count_conditioned_deviance=deviance,
        observed_total_count=total,
        zero_probability_positive_count=impossible,
    )
