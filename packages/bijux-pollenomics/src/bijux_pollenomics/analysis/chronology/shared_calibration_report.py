"""Reproduce a declared synthetic shared-calibration comparison."""

from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
from inspect import getsourcefile
import json
from pathlib import Path

from .shared_calibration import (
    compare_priors,
    cross_core_difference_variance,
    exponential_calibration_covariance,
    gaussian_controls,
    rate_duration_event_bounds,
)


def synthetic_report() -> dict[str, object]:
    """Return a reproducible model-conditioned report, not field evidence."""
    filename = getsourcefile(gaussian_controls)
    if filename is None:
        raise ValueError("shared-calibration source identity is unavailable")
    path = Path(filename)
    source_hash = sha256(path.read_bytes()).hexdigest()
    ages = (100.0, 101.0)
    kernel = exponential_calibration_covariance(ages, variance=4, length_scale=5)
    gaussian = gaussian_controls((1, 2), (0, 0), kernel, (1, 4))
    comparison = compare_priors(
        (Fraction(1, 2), Fraction(1, 2)),
        (Fraction(3, 4), Fraction(1, 4)),
        (Fraction(1, 2), Fraction(1)),
    )
    result = {
        "schema_version": "synthetic-shared-calibration.v1",
        "scope": "synthetic_model_not_field_validation",
        "model_source_sha256": source_hash,
        "candidate_age_units": "invented_common_time_units",
        "candidate_ages": ages,
        "kernel_variance": 4,
        "kernel_length_scale": 5,
        "observations": (1, 2),
        "calibration_mean": (0, 0),
        "measurement_variances": (1, 4),
        "gaussian_controls": asdict(gaussian),
        "equal_response_difference_variance": cross_core_difference_variance(
            Fraction(1), Fraction(1), Fraction(9), Fraction(4), Fraction(5)
        ),
        "unequal_response_difference_variance": cross_core_difference_variance(
            Fraction(2), Fraction(1), Fraction(9), Fraction(4), Fraction(5)
        ),
        "prior_comparison": asdict(comparison),
        "low_rate_event_bounds": rate_duration_event_bounds(
            Fraction(1, 10),
            Fraction(1),
            Fraction(1),
            Fraction(5),
            lower_prior=Fraction(1, 10),
            upper_prior=Fraction(9, 10),
            slow_likelihood=Fraction(3, 4),
            fast_likelihood=Fraction(1, 4),
        ),
        "limitations": "No dated controls, calibration edition, empirical prior, physical core identity or historical conclusion is qualified.",
    }
    if sha256(path.read_bytes()).hexdigest() != source_hash:
        raise ValueError("shared-calibration source changed during calculation")
    return result


def _encode(value: object) -> str:
    if isinstance(value, Fraction):
        return str(value)
    raise TypeError(f"unsupported report value: {type(value).__name__}")


if __name__ == "__main__":
    print(
        json.dumps(synthetic_report(), default=_encode, sort_keys=True, allow_nan=False)
    )
