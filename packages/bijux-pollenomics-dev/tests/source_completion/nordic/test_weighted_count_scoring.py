"""Current count-admitted Nordic scoring is distinct from retained freezes."""

import csv
import gzip
import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.nordic_author_target_pollen import (
    predict,
    score,
)


@pytest.mark.parametrize(
    "cohort, expected_rows",
    [("swedish-neotoma-holdout", 66), ("swedish-lake-transfer", 189)],
)
def test_current_owner_replays_and_preserves_frozen_inputs(
    tmp_path: Path, cohort: str, expected_rows: int
) -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    prepared = root / "docs/report/regions/nordic" / cohort
    frozen = [
        prepared / "prediction-freeze.json",
        prepared / "predictions/predictions-SE.json.gz",
    ]
    before = [hashlib.sha256(path.read_bytes()).hexdigest() for path in frozen]
    prediction = tmp_path / "current-predictions"
    predict(prepared, prediction, ("SE",), fixed_binary64_reduction=True)
    score(prepared, prediction, tmp_path / "legacy", ("SE",))
    score(
        prepared,
        prediction,
        tmp_path / "current",
        ("SE",),
        weighted_count_admission=True,
    )
    with (tmp_path / "legacy/scores.csv").open(newline="", encoding="utf-8") as stream:
        legacy = list(csv.DictReader(stream))
    with (tmp_path / "current/scores.csv").open(newline="", encoding="utf-8") as stream:
        current = list(csv.DictReader(stream))
    assert len(current) == len(legacy) == expected_rows
    for new, old in zip(current, legacy, strict=True):
        assert all(new[key] == value for key, value in old.items())
        assert new["admission_profile"] == "weighted-counts-left-fold-binary64.v1"
        assert new["prediction_mass_residual"]
        assert new["prediction_component_error_bound"]
    report = json.loads((tmp_path / "current/report.json").read_bytes())
    assert report["schema_version"] == "nordic-author-target-pollen-study.v2"
    assert (
        report["numerical_admission"]["source_authenticity"]
        == "not_established_by_numerical_replay"
    )
    assert (
        report["numerical_admission"]["historical_prediction_execution"]
        == "not_asserted"
    )
    assert report["numerical_admission"]["prediction_admission"] == (
        "before_this_score_call_reads_target_outcomes"
    )
    assert [hashlib.sha256(path.read_bytes()).hexdigest() for path in frozen] == before
    with pytest.raises(ValueError, match="cannot relabel a retained freeze"):
        score(
            prepared,
            prediction,
            tmp_path / "refused",
            ("SE",),
            expected_freeze_sha256=before[0],
            weighted_count_admission=True,
        )


@pytest.mark.parametrize("tamper", ["fraction", "bin"])
def test_current_owner_refuses_changed_prediction_without_writing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    tamper: str,
) -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    prepared = root / "docs/report/regions/nordic/swedish-neotoma-holdout"
    prediction = tmp_path / "predictions"
    predict(prepared, prediction, ("SE",), fixed_binary64_reduction=True)
    path = prediction / "predictions-SE.json.gz"
    payload = json.loads(gzip.decompress(path.read_bytes()))
    row = payload["predictions"][0]
    if tamper == "fraction":
        first = row["fractions"]
        key = next(key for key, value in first.items() if 0 < value < 1)
        first[key] += 1e-10
    else:
        row["bin_id"] = 999
    path.write_bytes(gzip.compress(json.dumps(payload).encode(), mtime=0))
    destination = tmp_path / "refused"
    original_read = Path.read_bytes
    outcome_reads = []

    def track_read(path: Path) -> bytes:
        if "sealed-outcomes" in path.parts:
            outcome_reads.append(path)
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", track_read)
    with pytest.raises(ValueError, match="count construction|target or outcome seal"):
        score(prepared, prediction, destination, ("SE",), weighted_count_admission=True)
    assert not destination.exists()
    assert not outcome_reads
