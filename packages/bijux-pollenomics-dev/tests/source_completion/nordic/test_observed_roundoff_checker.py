"""Exercise the Lean checker against host-encoded observed error terms."""

from fractions import Fraction
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.nordic.represented_roundoff import (
    check_roundoff_certificates,
    observed_roundoff,
    roundoff_certificate,
    summarize_observed_roundoff,
)


def row() -> dict[str, object]:
    values = (0.1, 0.2, 0.3)
    return {
        "method": "training_mean",
        "taxon_axis": ["A"],
        "prediction_fractions": {"A": sum(values) / 3},
        "training_group_ids": ["a", "b", "c"],
        "baseline_contributors": {
            "weight_sum": 3.0,
            "contributors": [
                {
                    "group_id": group,
                    "unnormalized_weight": 1.0,
                    "closed_composition": {"A": value},
                }
                for group, value in zip(("a", "b", "c"), values, strict=True)
            ],
        },
    }


def checker(value: str | None) -> Path:
    if not value:
        pytest.skip("compiled observed roundoff checker is not configured")
    return Path(value)


def test_checker_accepts_observed_operation_errors() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_NORDIC_ROUNDOFF_CHECKER"))
    summary = summarize_observed_roundoff([row()], Fraction(1, 10**12), checker=binary)
    assert summary["error_decomposition_certified"] is True
    assert summary["bound_within_tolerance"] is True


def test_checker_refuses_mutated_residual() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_NORDIC_ROUNDOFF_CHECKER"))
    certificate = roundoff_certificate(
        observed_roundoff(row())["A"], Fraction(1, 10**12)
    )
    residual = certificate["residual"]
    assert isinstance(residual, int)
    certificate["residual"] = residual + 1
    with pytest.raises(ValueError, match="checker refused"):
        check_roundoff_certificates([certificate], binary)


def test_checker_refuses_tolerance_and_empty_batches() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_NORDIC_ROUNDOFF_CHECKER"))
    with pytest.raises(ValueError, match="checker refused"):
        summarize_observed_roundoff([row()], Fraction(0), checker=binary)
    with pytest.raises(ValueError, match="nonempty"):
        check_roundoff_certificates([], binary)
    assert (
        summarize_observed_roundoff([], Fraction(0), checker=binary)[
            "error_decomposition_certified"
        ]
        is False
    )


def test_certificate_refuses_a_measurement_with_changed_bound() -> None:
    from dataclasses import replace

    measurement = observed_roundoff(row())["A"]
    changed = replace(measurement, absolute_bound=Fraction(0))
    with pytest.raises(ValueError, match="does not match"):
        roundoff_certificate(changed, Fraction(1, 10**12))
