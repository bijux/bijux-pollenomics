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

from ..neotoma.test_nordic_baseline_contributors import pin_request


def row() -> dict[str, object]:
    values = (0.1, 0.2, 0.3)
    return {
        "method": "training_mean",
        "taxon_axis": ["A"],
        "prediction_fractions": {"A": ((0.0 + values[0]) + values[1] + values[2]) / 3},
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


def test_left_fold_country_writer_and_certificate(tmp_path: Path) -> None:
    """Replay the writer's declared ordered reduction and certify its bound."""
    import json
    import math

    from bijux_pollenomics_dev.source_completion import nordic_direct_pollen as nordic

    binary = checker(os.environ.get("BIJUX_LRA_NORDIC_ROUNDOFF_CHECKER"))
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    for coordinates in ((56.0, 56.0, 56.0), (56.0, 57.0, 59.0)):
        training = {}
        for group, latitude, count in zip(
            ("c", "a", "b"), coordinates, (3, 1, 2), strict=True
        ):
            training[f"group:{group}"] = {
                "country": "SE",
                "group_id": f"group:{group}",
                "site_id": f"site:{group}",
                "record_id": f"record:{group}",
                "coordinate": {"latitude": latitude, "longitude": 10.0},
                "bins": {
                    "0": {
                        "closed_nisp": 10,
                        "counts": {
                            name: count
                            if name == "Alnus"
                            else 10 - count
                            if name == "Betula"
                            else 0
                            for name in nordic.TAXA
                        },
                    }
                },
            }
        (inputs / "training-DK.json").write_text(json.dumps(training))
        (inputs / "metadata-DK.json").write_text(
            json.dumps(
                {
                    "country": "DK",
                    "sites": [
                        {
                            "site_id": "target",
                            "site_name": "synthetic",
                            "group_id": "group:target",
                            "coordinate": {"latitude": 55.0, "longitude": 10.0},
                            "candidate_bin_ids": ["0"],
                        }
                    ],
                }
            )
        )
        pin_request(tmp_path)
        nordic.predict_country(tmp_path, "DK")
        payload = json.loads((tmp_path / "predictions-DK.json").read_text())
        rows = [
            r for r in payload["predictions"] if r["method"] in nordic.BASELINE_METHODS
        ]
        assert len(rows) == 3
        for row in rows:
            assert (
                row["baseline_contributors"]["reduction_profile"]
                == "left-fold-binary64-v1"
            )
            ids = [
                item["group_id"]
                for item in row["baseline_contributors"]["contributors"]
            ]
            assert ids == sorted(ids)
            summary = summarize_observed_roundoff(
                [row],
                Fraction(1, 10**12),
                checker=binary,
                profile="left-fold-binary64-v1",
            )
            assert summary["error_decomposition_certified"] is True
            changed = json.loads(json.dumps(row))
            value = changed["prediction_fractions"]["Alnus"]
            changed["prediction_fractions"]["Alnus"] = math.nextafter(value, math.inf)
            with pytest.raises(ValueError, match="roundoff replay"):
                observed_roundoff(changed, profile="left-fold-binary64-v1")
