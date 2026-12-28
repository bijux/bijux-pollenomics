"""Exercise the normal staged ABBO producer and its scale-epoch reader."""

from __future__ import annotations

from collections.abc import Iterator
import csv
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import runpy
import shutil
from tempfile import TemporaryDirectory
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.source_completion.pollen_age_support import (
    interval_sensitivity as subject,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    swedish_scale_epochs as epochs,
)

ROOT = Path(__file__).resolve().parents[5]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _dump(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


@pytest.fixture(scope="module")
def source_stage() -> Iterator[tuple[Path, Path, dict[str, Any]]]:
    """Produce both current cohorts from the exact retained source data once."""
    artifacts = ROOT / "artifacts/tests/pollen_age_support"
    artifacts.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=artifacts, prefix="swedish-scale-") as temporary:
        parent = Path(temporary)
        output = parent / "producer-output/source-products"
        output.parent.mkdir()
        receipt = subject.run(ROOT, output)
        yield parent / "retained-work", output, receipt


def test_current_staged_consumer_preserves_both_scale_epochs(
    source_stage: tuple[Path, Path, dict[str, Any]],
) -> None:
    """Only a current/current contrast is exported as the current chronology result."""
    stage, products, receipt = source_stage
    result = json.loads((products / "comparison.json").read_bytes())
    assert result["executed_scale_policy"] == epochs.CURRENT
    assert result["historical"]["executed_scale_policy"] == epochs.HISTORICAL
    assert result["historical"]["configuration_matches_execution"] is False
    assert result["matched_bin_ids"] == [3, 4, 5, 9]
    actual = result["methods"]["clr_rbf_ridge"]
    historical = result["historical"]["methods"]["clr_rbf_ridge"]
    assert (
        actual["paired_site_bin_targets"] == historical["paired_site_bin_targets"] == 12
    )
    assert actual["delta_mae"] == pytest.approx(-0.000225153864128, abs=1e-14)
    assert actual["delta_hellinger"] == pytest.approx(-0.000861653286538, abs=1e-14)
    assert historical["delta_mae"] == pytest.approx(-0.000300350233845, abs=1e-14)
    assert historical["delta_hellinger"] == pytest.approx(-0.001214657726704, abs=1e-14)
    mixed = (
        actual["interval_contained_site_macro_mae"]
        - historical["original_same_support_site_macro_mae"]
    )
    assert mixed == pytest.approx(-0.000805038129891, abs=1e-14)
    assert actual["delta_mae"] != pytest.approx(mixed)
    assert len(receipt["complete_stage_sha256"]) == 12
    assert set(receipt["result_sha256"]) == set(subject.PRODUCTS)
    for name in subject.PRODUCTS:
        assert (
            _sha(products / name)
            == _sha(stage / name)
            == receipt["result_sha256"][name]
        )
    assert (
        _sha(ROOT / subject.FAMILY / "comparison.json")
        == epochs.ARCHIVED_SHA256["age-interval-sensitivity/comparison.json"]
    )


def test_mixed_epoch_is_refused(
    source_stage: tuple[Path, Path, dict[str, Any]],
) -> None:
    """The same observed row keys cannot justify pairing different scale choices."""
    stage, _, _ = source_stage
    interval_config = json.loads((ROOT / subject.FAMILY / "config.json").read_bytes())
    current = epochs.read_epoch(stage, interval_config, epochs.CURRENT)
    historical = replace(current, role=epochs.HISTORICAL)
    with pytest.raises(ValueError, match="different Swedish prediction scale epochs"):
        epochs.compare_epochs(current, historical, {3, 4, 5, 9})


def test_resealed_stale_score_is_refused(
    source_stage: tuple[Path, Path, dict[str, Any]], tmp_path: Path
) -> None:
    """Preserved keys and resealed stage hashes cannot authorize scores from different support."""
    stage, _, _ = source_stage
    changed = tmp_path / "stale-score"
    shutil.copytree(stage, changed)
    old_scores = {
        (row["candidate_id"], row["target_dataset_id"], row["bin_id"]): row
        for row in csv.DictReader(
            (ROOT / subject.PARENT / "scores.csv").read_text().splitlines()
        )
    }
    scores = changed / "scores.csv"
    rows = list(csv.DictReader(scores.read_text().splitlines()))
    for row in rows:
        old = old_scores[row["candidate_id"], row["target_dataset_id"], row["bin_id"]]
        for field in (
            "mae_fraction",
            "hellinger_distance",
            "target_sample_count",
            "target_closed_nisp_count",
            "target_all_nisp_count",
            "target_excluded_nisp_count",
        ):
            row[field] = old[field]
    with scores.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    comparison = changed / "comparison.json"
    payload = json.loads(comparison.read_bytes())
    payload["interval_score_peers_sha256"]["scores.csv"] = _sha(scores)
    payload["current_interval_score_inputs_sha256"]["scores.csv"] = _sha(scores)
    _dump(comparison, payload)
    replay = runpy.run_path(str(ROOT / subject.REPLAY))
    with pytest.raises(
        ValueError, match="score peers differ from the reopened evidence"
    ):
        replay["score"](ROOT, changed, verify=True)


@pytest.mark.parametrize("mutation", ["scale", "coordinate", "bin", "owner"])
def test_resealed_prediction_changes_are_refused(
    source_stage: tuple[Path, Path, dict[str, Any]], tmp_path: Path, mutation: str
) -> None:
    """A different scale, location, window or owner cannot inherit a current score."""
    stage, _, _ = source_stage
    changed = tmp_path / "different-prediction"
    shutil.copytree(stage, changed)
    prediction = changed / "predictions/site-13338.json"
    saved = json.loads(prediction.read_bytes())
    ridge = next(
        row for row in saved["fit_records"] if row["method"] == "clr_rbf_ridge"
    )
    if mutation == "scale":
        ridge["length_scale_km"] = 932.7967733485327
    elif mutation == "coordinate":
        saved["predictions"][0]["target_coordinate_used"]["longitude"] += 1
    elif mutation == "bin":
        ridge["bin_id"] = 4
    else:
        saved["target_site_id"] = "28869"
    _dump(prediction, saved)
    old_hash = _sha(stage / "predictions/site-13338.json")
    new_hash = _sha(prediction)
    for name in ("comparison.json", "scores.csv"):
        peer = changed / name
        peer.write_text(peer.read_text().replace(old_hash, new_hash), encoding="utf-8")
    config = json.loads((ROOT / subject.FAMILY / "config.json").read_bytes())
    with pytest.raises(ValueError, match="executed scale|owner|support"):
        epochs.read_epoch(changed, config, epochs.CURRENT)


def test_incomplete_stage_and_non_artifact_export_are_refused(
    source_stage: tuple[Path, Path, dict[str, Any]], tmp_path: Path
) -> None:
    """The stage product manifest stays closed and output belongs to the artifact tree."""
    changed = tmp_path / "incomplete"
    shutil.copytree(source_stage[0], changed)
    (changed / "summary.json").unlink()
    with pytest.raises(ValueError, match="stage file population differs"):
        subject._files(changed)
    with pytest.raises(ReportRebuildError):
        subject.run(ROOT, ROOT / "reports/producer-output/source-products")
