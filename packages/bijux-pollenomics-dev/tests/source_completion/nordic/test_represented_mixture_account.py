"""Roster and byte custody for the captured represented-mixture account."""

import csv
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.nordic.represented_mixture_account import (
    check_captured_mixtures,
)


def capture(
    root: Path, *, omit: bool = False, refused: bool = False, wrong_values: bool = False
) -> str:
    rows = []
    for method in (
        "training_mean",
        "nearest_site",
        "inverse_distance_squared",
        "clr_rbf_ridge",
    ):
        row = {
            "country": "DK",
            "target_site_id": "site-a",
            "bin_id": 0,
            "method": method,
            "taxon_axis": ["A"],
            "training_group_ids": ["one"],
            "prediction_fractions": {"A": 1.0},
            "baseline_contributors": {
                "weight_sum": 1.0,
                "distance_used_in_prediction": method != "training_mean",
                "contributors": [
                    {
                        "group_id": "one",
                        "site_id": "site-one",
                        "distance_km": 1.0,
                        "unnormalized_weight": 1.0,
                        "closed_composition": {"A": 1.0},
                    }
                ],
            },
        }
        if not refused and not (omit and method == "nearest_site"):
            rows.append(row)
    refusal = (
        [
            {
                "country": "DK",
                "site_id": "site-a",
                "bin_id": 0,
                "reason": "no eligible donors",
            }
        ]
        if refused
        else []
    )
    source = json.dumps(
        {
            "schema_version": "nordic-direct-pollen-country-held-out.v1",
            "country": "DK",
            "predictions": rows,
            "refused_targets": refusal,
        }
    ).encode()
    (root / "predictions-DK.json").write_bytes(source)
    source_hash = sha256(source).hexdigest()
    cohort = b"country,site_id,candidate_age_bins\nDK,site-a,0\n"
    (root / "cohort.csv").write_bytes(cohort)
    table = root / "predictions.csv"
    with table.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "country",
                "target_site_id",
                "bin_id",
                "method",
                "prediction_sha256",
                "predicted_fractions",
            ]
        )
        for row in rows:
            writer.writerow(
                [
                    "DK",
                    "site-a",
                    0,
                    row["method"],
                    source_hash,
                    json.dumps(
                        {"A": 0.5} if wrong_values else row["prediction_fractions"]
                    ),
                ]
            )
    manifest = {
        "schema_version": "nordic-direct-pollen-results.v1",
        "prediction_sha256": {"DK": source_hash},
        "prediction_counts": {"DK": len(rows)},
        "cohort_sha256": sha256(cohort).hexdigest(),
        "prediction_table_sha256": sha256(table.read_bytes()).hexdigest(),
    }
    content = json.dumps(manifest).encode()
    (root / "manifest.json").write_bytes(content)
    return sha256(content).hexdigest()


def test_capture_checks_complete_roster_and_refusals(tmp_path: Path) -> None:
    value = os.environ.get("BIJUX_LRA_NORDIC_REPRESENTED_MIXTURE_CHECKER")
    if not value:
        pytest.skip("compiled represented mixture checker is not configured")
    digest = capture(tmp_path)
    result = check_captured_mixtures(
        tmp_path,
        expected_manifest_sha256=digest,
        expected_countries=("DK",),
        checker=Path(value),
        tolerance=Fraction(0),
    )
    assert result["countries"] == {
        "DK": {
            "predictions": 3,
            "rational_checks": 6,
            "method_selections": 1,
            "refused_targets": 0,
        }
    }
    assert isinstance(result["scope"], str)
    assert "independent custody" in result["scope"]


def test_capture_rejects_missing_method_and_changed_bytes(tmp_path: Path) -> None:
    digest = capture(tmp_path, omit=True)
    with pytest.raises(ValueError, match="roster differs"):
        check_captured_mixtures(
            tmp_path,
            expected_manifest_sha256=digest,
            expected_countries=("DK",),
            checker=Path("unused"),
            tolerance=Fraction(0),
        )
    with (tmp_path / "cohort.csv").open("ab") as stream:
        stream.write(b"extra")
    with pytest.raises(ValueError, match="digest differs"):
        check_captured_mixtures(
            tmp_path,
            expected_manifest_sha256=digest,
            expected_countries=("DK",),
            checker=Path("unused"),
            tolerance=Fraction(0),
        )


def test_all_refused_target_does_not_invent_a_prediction(tmp_path: Path) -> None:
    digest = capture(tmp_path, refused=True)
    result = check_captured_mixtures(
        tmp_path,
        expected_manifest_sha256=digest,
        expected_countries=("DK",),
        checker=Path("unused"),
        tolerance=Fraction(0),
    )
    assert result["countries"] == {
        "DK": {
            "predictions": 0,
            "rational_checks": 0,
            "method_selections": 0,
            "refused_targets": 1,
        }
    }


def test_capture_rejects_rehashed_table_with_changed_values(tmp_path: Path) -> None:
    digest = capture(tmp_path, wrong_values=True)
    with pytest.raises(ValueError, match="table values differ"):
        check_captured_mixtures(
            tmp_path,
            expected_manifest_sha256=digest,
            expected_countries=("DK",),
            checker=Path("unused"),
            tolerance=Fraction(0),
        )


def test_all_refused_capture_rejects_negative_tolerance(tmp_path: Path) -> None:
    digest = capture(tmp_path, refused=True)
    with pytest.raises(ValueError, match="tolerance"):
        check_captured_mixtures(
            tmp_path,
            expected_manifest_sha256=digest,
            expected_countries=("DK",),
            checker=Path("unused"),
            tolerance=Fraction(-1),
        )


def test_removal_summary_keeps_insufficient_training_refusals(tmp_path: Path) -> None:
    value = os.environ.get("BIJUX_LRA_NORDIC_REPRESENTED_MIXTURE_CHECKER")
    if not value:
        pytest.skip("compiled represented mixture checker is not configured")
    digest = capture(tmp_path)
    result = check_captured_mixtures(
        tmp_path,
        expected_manifest_sha256=digest,
        expected_countries=("DK",),
        checker=Path(value),
        tolerance=Fraction(0),
        include_removal=True,
    )
    countries = result["countries"]
    assert isinstance(countries, dict)
    summary = countries["DK"]["donor_removal"]
    assert all(
        summary[method] == {"changed": 0, "unchanged": 0, "refused": 1}
        for method in summary
    )


def test_target_trace_keeps_contributors_and_removal_refusals(tmp_path: Path) -> None:
    value = os.environ.get("BIJUX_LRA_NORDIC_REPRESENTED_MIXTURE_CHECKER")
    if not value:
        pytest.skip("compiled represented mixture checker is not configured")
    digest = capture(tmp_path)
    result = check_captured_mixtures(
        tmp_path,
        expected_manifest_sha256=digest,
        expected_countries=("DK",),
        checker=Path(value),
        tolerance=Fraction(0),
        include_removal=True,
        target=("DK", "site-a", 0),
    )
    trace = result["target"]
    assert isinstance(trace, dict)
    assert trace["status"] == "computed"
    assert set(trace["methods"]) == {
        "training_mean",
        "nearest_site",
        "inverse_distance_squared",
    }
    assert (
        trace["methods"]["training_mean"]["baseline_contributors"]["contributors"][0][
            "group_id"
        ]
        == "one"
    )
    assert len(trace["donor_removal"]) == 3
    assert all(row["status"] == "refused" for row in trace["donor_removal"])
    with pytest.raises(ValueError, match="outside the captured roster"):
        check_captured_mixtures(
            tmp_path,
            expected_manifest_sha256=digest,
            expected_countries=("DK",),
            checker=Path(value),
            tolerance=Fraction(0),
            target=("DK", "missing", 0),
        )


def test_refused_target_trace_preserves_source_reason(tmp_path: Path) -> None:
    digest = capture(tmp_path, refused=True)
    result = check_captured_mixtures(
        tmp_path,
        expected_manifest_sha256=digest,
        expected_countries=("DK",),
        checker=Path("unused"),
        tolerance=Fraction(0),
        target=("DK", "site-a", 0),
    )
    assert result["target"] == {
        "country": "DK",
        "site_id": "site-a",
        "bin_id": 0,
        "status": "refused",
        "reason": "no eligible donors",
    }


def test_target_scope_requires_a_complete_explicit_selection(tmp_path: Path) -> None:
    import subprocess
    import sys

    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.source_completion.nordic.represented_mixture_account",
            "--source",
            str(tmp_path),
            "--manifest-sha256",
            "0" * 64,
            "--country",
            "DK",
            "--checker",
            "unused",
            "--tolerance",
            "0",
            "--target-country",
            "DK",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert process.returncode == 2
    assert "must be supplied together" in process.stderr
    with pytest.raises(ValueError, match="target scope"):
        check_captured_mixtures(
            tmp_path,
            expected_manifest_sha256="0" * 64,
            expected_countries=("DK",),
            checker=Path("unused"),
            tolerance=Fraction(0),
            target=("FI", "site", 0),
        )


def test_roundoff_summary_counts_each_captured_taxon(tmp_path: Path) -> None:
    value = os.environ.get("BIJUX_LRA_NORDIC_REPRESENTED_MIXTURE_CHECKER")
    if not value:
        pytest.skip("compiled represented mixture checker is not configured")
    digest = capture(tmp_path)
    result = check_captured_mixtures(
        tmp_path,
        expected_manifest_sha256=digest,
        expected_countries=("DK",),
        checker=Path(value),
        tolerance=Fraction(0),
        include_roundoff=True,
    )
    countries = result["countries"]
    assert isinstance(countries, dict)
    assert countries["DK"]["observed_roundoff"] == {
        "taxon_checks": 3,
        "maximum_error": "0",
        "maximum_bound": "0",
        "bound_within_tolerance": True,
        "unversioned_taxon_checks": 3,
    }
    assert "a priori bounds remain separate" in str(result["roundoff_scope"])


def test_all_refused_roundoff_does_not_claim_a_bound(tmp_path: Path) -> None:
    digest = capture(tmp_path, refused=True)
    result = check_captured_mixtures(
        tmp_path,
        expected_manifest_sha256=digest,
        expected_countries=("DK",),
        checker=Path("unused"),
        tolerance=Fraction(0),
        include_roundoff=True,
    )
    countries = result["countries"]
    assert isinstance(countries, dict)
    assert countries["DK"]["observed_roundoff"]["taxon_checks"] == 0
    assert countries["DK"]["observed_roundoff"]["bound_within_tolerance"] is None


def test_roundoff_checker_is_explicit_and_source_bound(tmp_path: Path) -> None:
    mixture = os.environ.get("BIJUX_LRA_NORDIC_REPRESENTED_MIXTURE_CHECKER")
    roundoff = os.environ.get("BIJUX_LRA_NORDIC_ROUNDOFF_CHECKER")
    if not mixture or not roundoff:
        pytest.skip("compiled mixture and roundoff checkers are not configured")
    digest = capture(tmp_path)
    with pytest.raises(ValueError, match="requires the roundoff account"):
        check_captured_mixtures(
            tmp_path,
            expected_manifest_sha256=digest,
            expected_countries=("DK",),
            checker=Path(mixture),
            tolerance=Fraction(0),
            roundoff_checker=Path(roundoff),
        )
    result = check_captured_mixtures(
        tmp_path,
        expected_manifest_sha256=digest,
        expected_countries=("DK",),
        checker=Path(mixture),
        tolerance=Fraction(0),
        include_roundoff=True,
        roundoff_checker=Path(roundoff),
    )
    countries = result["countries"]
    assert isinstance(countries, dict)
    assert countries["DK"]["observed_roundoff"]["error_decomposition_certified"] is True
    runtime = check_captured_mixtures(
        tmp_path,
        expected_manifest_sha256=digest,
        expected_countries=("DK",),
        checker=Path(mixture),
        tolerance=Fraction(0),
        include_roundoff=True,
        roundoff_checker=Path(roundoff),
        roundoff_profile="runtime-python-sum-v1",
    )
    countries = runtime["countries"]
    assert isinstance(countries, dict)
    assert (
        countries["DK"]["observed_roundoff"]["reduction_profile"]
        == "runtime-python-sum-v1"
    )
    with pytest.raises(ValueError, match="requires the roundoff account"):
        check_captured_mixtures(
            tmp_path,
            expected_manifest_sha256=digest,
            expected_countries=("DK",),
            checker=Path(mixture),
            tolerance=Fraction(0),
            roundoff_profile="runtime-python-sum-v1",
        )
