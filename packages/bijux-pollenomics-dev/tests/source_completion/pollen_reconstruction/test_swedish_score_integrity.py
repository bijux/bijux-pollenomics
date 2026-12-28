"""Regression controls for source-bound Swedish scores and admitted site IDs."""

from __future__ import annotations

from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
from shutil import copytree

import pytest

from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as scorer
from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    swedish_direct_pollen as consumer,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_direct_pollen import (
    _review_results,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
SOURCE = ROOT / consumer.FAMILY
CONFIG = json.loads((SOURCE / "config.json").read_bytes())
BINS = {int(value) for value in CONFIG["common_age_bin_ids"]}
TAXA = set(CONFIG["closed_taxa"])


def retained() -> tuple[dict[str, Path], dict[str, str]]:
    files = {name: SOURCE / name for name in consumer.STAGE_FILES}
    frozen = {
        dataset: sha256(
            files[f"predictions/site-{owner}.json"].read_bytes()
        ).hexdigest()
        for dataset, owner in consumer.TARGETS.items()
    }
    return files, frozen


def validate(files: dict[str, Path], frozen: dict[str, str]) -> None:
    _review_results(
        ROOT,
        {name: path.read_bytes() for name, path in files.items() if path.is_file()},
        frozen,
    )


def mutate_csv(source: Path, destination: Path, operation: object) -> None:
    with source.open(newline="") as stream:
        reader = csv.DictReader(stream)
        fields, rows = reader.fieldnames, list(reader)
    assert fields is not None and callable(operation)
    operation(rows)
    with destination.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def test_retained_historical_v1_is_rechecked_without_claiming_a_new_replay() -> None:
    files, frozen = retained()
    validate(files, frozen)


def test_reassigned_losses_are_rejected_with_frozen_predictions(tmp_path: Path) -> None:
    files, frozen = retained()
    path = tmp_path / "scores.csv"

    def exchange(rows: list[dict[str, str]]) -> None:
        pair = [
            next(
                row
                for row in rows
                if row["target_dataset_id"] == "53995"
                and row["bin_id"] == "10"
                and row["candidate_id"] == method
            )
            for method in ("nearest_site", "training_mean")
        ]
        pair[0]["hellinger_distance"], pair[1]["hellinger_distance"] = (
            pair[1]["hellinger_distance"],
            pair[0]["hellinger_distance"],
        )

    mutate_csv(files["scores.csv"], path, exchange)
    files["scores.csv"] = path
    with pytest.raises(ValueError, match="Hellinger distance"):
        validate(files, frozen)


def test_scored_prediction_must_equal_frozen_vector(tmp_path: Path) -> None:
    files, frozen = retained()
    path = tmp_path / "predictions-scored.csv"
    mutate_csv(
        files["predictions-scored.csv"],
        path,
        lambda rows: rows[0].update(predicted_fraction="0.0"),
    )
    files["predictions-scored.csv"] = path
    with pytest.raises(ValueError, match="scored prediction differs"):
        validate(files, frozen)


def test_changed_summary_or_owner_cannot_be_published(tmp_path: Path) -> None:
    files, frozen = retained()
    path = tmp_path / "summary.json"
    summary = json.loads(files["summary.json"].read_bytes())
    summary["nearest_site"]["site_macro_mae_fraction"] = 0.0
    path.write_text(json.dumps(summary))
    files["summary.json"] = path
    with pytest.raises(ValueError, match="macro MAE"):
        validate(files, frozen)
    files, frozen = retained()
    path = tmp_path / "scores.csv"
    mutate_csv(
        files["scores.csv"], path, lambda rows: rows[0].update(target_site_id="28869")
    )
    files["scores.csv"] = path
    with pytest.raises(ValueError, match="score owner"):
        validate(files, frozen)


def test_admitted_site_id_not_display_label_controls_aggregation() -> None:
    with (SOURCE / "scores.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        row["bin_id"] = int(row["bin_id"])
        row["mae_fraction"] = float(row["mae_fraction"])
        row["hellinger_distance"] = float(row["hellinger_distance"])
    baseline = scorer._summarize_scores(rows, consumer.TARGETS, BINS)
    changed = deepcopy(rows)
    for row in changed:
        if row["target_dataset_id"] == "53995":
            row["target_site"] = "Abborrtjärnen"
    changed.reverse()
    collision = scorer._summarize_scores(changed, consumer.TARGETS, BINS)
    for method in consumer.METHODS:
        assert set(collision[method]["per_site"]) == set(consumer.TARGETS.values())
        assert (
            collision[method]["site_macro_mae_fraction"]
            == baseline[method]["site_macro_mae_fraction"]
        )
        assert (
            collision[method]["site_macro_hellinger"]
            == baseline[method]["site_macro_hellinger"]
        )
    changed[0]["target_site"] = "independent alias"
    alias = scorer._summarize_scores(changed, consumer.TARGETS, BINS)
    assert (
        alias[changed[0]["candidate_id"]]["site_macro_mae_fraction"]
        == baseline[changed[0]["candidate_id"]]["site_macro_mae_fraction"]
    )
    with pytest.raises(ValueError, match="owner/bin roster"):
        scorer._summarize_scores(changed + [changed[0]], consumer.TARGETS, BINS)
    bad = deepcopy(changed)
    bad[0]["target_site_id"] = (
        "13338" if bad[0]["target_site_id"] != "13338" else "28869"
    )
    with pytest.raises(ValueError, match="owner or status"):
        scorer._summarize_scores(bad, consumer.TARGETS, BINS)


def test_fresh_current_v2_producer_and_reviewer_keep_owners_distinct(
    tmp_path: Path,
) -> None:
    baseline = tmp_path / "baseline"
    collision = tmp_path / "collision"
    baseline.mkdir()
    copytree(SOURCE / "prepared", baseline / "prepared")
    for dataset in consumer.TARGETS:
        scorer.predict(dataset, baseline, SOURCE / "config.json")
    copytree(baseline, collision)
    scorer.score(baseline)
    profile = collision / "prepared/dataset-53995.json"
    value = json.loads(profile.read_bytes())
    value["site"] = json.loads(
        (collision / "prepared/dataset-19913.json").read_bytes()
    )["site"]
    profile.write_text(json.dumps(value, ensure_ascii=False))
    scorer.score(collision)
    assert (baseline / "predictions-scored.csv").read_bytes() == (
        collision / "predictions-scored.csv"
    ).read_bytes()
    files = {name: collision / name for name in consumer.STAGE_FILES}
    files["cohort.csv"] = SOURCE / "cohort.csv"
    frozen = {
        dataset: sha256(
            files[f"predictions/site-{owner}.json"].read_bytes()
        ).hexdigest()
        for dataset, owner in consumer.TARGETS.items()
    }
    validate(files, frozen)
    expected = json.loads((baseline / "summary.json").read_bytes())
    result = json.loads((collision / "summary.json").read_bytes())
    for method in consumer.METHODS:
        assert len(result[method]["per_site"]) == 3
        assert (
            result[method]["site_macro_mae_fraction"]
            == expected[method]["site_macro_mae_fraction"]
        )
        assert (
            result[method]["site_macro_hellinger"]
            == expected[method]["site_macro_hellinger"]
        )

    del result["nearest_site"]["site_grouping_schema"]
    altered_summary = tmp_path / "unversioned-summary.json"
    altered_summary.write_text(json.dumps(result))
    files["summary.json"] = altered_summary
    with pytest.raises(ValueError, match="grouping schema"):
        validate(files, frozen)


@pytest.mark.parametrize(
    "schema, posture, message",
    [
        (
            "swedish-direct-pollen-held-out-predictions.v999",
            None,
            "source version is unknown",
        ),
        (
            "swedish-direct-pollen-held-out-predictions.v1",
            "invented",
            "Historical Swedish prediction posture",
        ),
        (
            "swedish-direct-pollen-held-out-predictions.v2",
            "invented",
            "prediction posture",
        ),
        (
            "swedish-direct-pollen-held-out-predictions.v2",
            "prior_exposed_development_not_confirmatory",
            "source versions differ",
        ),
    ],
)
def test_prediction_version_and_posture_are_not_inferred(
    tmp_path: Path, schema: str, posture: str | None, message: str
) -> None:
    files, frozen = retained()
    path = tmp_path / "prediction.json"
    value = json.loads(files["predictions/site-13338.json"].read_bytes())
    value["schema_version"] = schema
    if posture is None:
        value.pop("evidence_posture", None)
    else:
        value["evidence_posture"] = posture
    path.write_text(json.dumps(value))
    frozen["19913"] = sha256(path.read_bytes()).hexdigest()
    files["predictions/site-13338.json"] = path
    scores = tmp_path / "scores.csv"

    def rewrite(rows: list[dict[str, str]]) -> None:
        for row in rows:
            if row["target_dataset_id"] == "19913":
                row["prediction_sha256"] = frozen["19913"]

    mutate_csv(files["scores.csv"], scores, rewrite)
    files["scores.csv"] = scores
    with pytest.raises(ValueError, match=message):
        validate(files, frozen)


def test_small_hellinger_and_ranking_differences_are_not_erased() -> None:
    import math

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_score_review import (
        _check_ranking,
        _close,
        _hellinger,
    )

    base = 1 / 16
    above = math.nextafter(base, math.inf)
    vector = [above, base - (above - base), *([base] * 14)]
    distance = _hellinger(vector, [base] * 16)
    assert distance > 0
    assert _hellinger([math.ulp(0.0)], [0.0]) > 0
    for legacy in (False, True):
        with pytest.raises(ValueError, match="differs"):
            _close(0.0, distance, "distance", legacy=legacy)
    with pytest.raises(ValueError, match="ranking differs"):
        _check_ranking(
            {"a": 0.25, "b": 0.25}, {"a": 0.25 - 5e-13, "b": 0.25 + 5e-13}, legacy=False
        )
    with pytest.raises(ValueError, match="unresolved"):
        _check_ranking(
            {"a": 0.25, "b": 0.25 + 1e-15}, {"a": 0.25, "b": 0.25 + 1e-15}, legacy=True
        )


@pytest.mark.parametrize(
    "field,value", [("neotoma_site_id", "28869"), ("neotoma_dataset_id", "53995")]
)
def test_cohort_owner_and_unique_dataset_are_required(
    tmp_path: Path, field: str, value: str
) -> None:
    files, frozen = retained()
    path = tmp_path / "cohort.csv"
    mutate_csv(files["cohort.csv"], path, lambda rows: rows[0].update({field: value}))
    files["cohort.csv"] = path
    with pytest.raises(ValueError, match="site population differs"):
        validate(files, frozen)


@pytest.mark.parametrize("mutation", ["owner", "training", "denominator", "fit"])
def test_prediction_rows_and_training_rosters_are_bound(
    tmp_path: Path, mutation: str
) -> None:
    files, frozen = retained()
    path = tmp_path / "prediction.json"
    value = json.loads(files["predictions/site-13338.json"].read_bytes())
    row = value["predictions"][0]
    if mutation == "owner":
        row["target_site_id"] = "28869"
    elif mutation == "training":
        row["training_dataset_ids"].append(row["training_dataset_ids"][0])
    elif mutation == "denominator":
        row["taxon_denominator"].pop()
    else:
        value["fit_records"][0]["training_dataset_ids"].append(
            value["fit_records"][0]["training_dataset_ids"][0]
        )
    path.write_text(json.dumps(value))
    frozen["19913"] = sha256(path.read_bytes()).hexdigest()
    files["predictions/site-13338.json"] = path
    scores = tmp_path / "scores.csv"
    mutate_csv(
        files["scores.csv"],
        scores,
        lambda rows: [
            row.update(prediction_sha256=frozen["19913"])
            for row in rows
            if row["target_dataset_id"] == "19913"
        ],
    )
    files["scores.csv"] = scores
    with pytest.raises(ValueError):
        validate(files, frozen)


@pytest.mark.parametrize("name", ["cohort.csv", "scores.csv", "predictions-scored.csv"])
def test_duplicate_csv_headers_are_rejected(tmp_path: Path, name: str) -> None:
    files, frozen = retained()
    lines = files[name].read_text().splitlines()
    field = lines[0].split(",")[0]
    lines[0] += "," + field
    lines[1:] = [line + ",forged" for line in lines[1:]]
    path = tmp_path / name
    path.write_text("\n".join(lines) + "\n")
    files[name] = path
    with pytest.raises(ValueError, match="CSV header differs"):
        validate(files, frozen)


def test_duplicate_prediction_taxon_keys_are_rejected(tmp_path: Path) -> None:
    files, frozen = retained()
    value = json.loads(files["predictions/site-13338.json"].read_bytes())
    encoded = json.dumps(value)
    marker = '"predicted_fractions": {'
    head, tail = encoded.split(marker, 1)
    taxon = next(iter(value["predictions"][0]["predicted_fractions"]))
    path = tmp_path / "prediction.json"
    path.write_text(head + marker + json.dumps(taxon) + ": 0.99, " + tail)
    frozen["19913"] = sha256(path.read_bytes()).hexdigest()
    files["predictions/site-13338.json"] = path
    scores = tmp_path / "scores.csv"
    mutate_csv(
        files["scores.csv"],
        scores,
        lambda rows: [
            row.update(prediction_sha256=frozen["19913"])
            for row in rows
            if row["target_dataset_id"] == "19913"
        ],
    )
    files["scores.csv"] = scores
    with pytest.raises(ValueError, match="duplicate key"):
        validate(files, frozen)


@pytest.mark.parametrize(
    ("field", "replacement"), [("sample_count", 9), ("all_nisp_count", 9362)]
)
def test_score_refuses_valid_looking_native_effort_replacement(
    tmp_path: Path, field: str, replacement: int
) -> None:
    """The native source census owns effort and the excluded count denominator."""
    copytree(SOURCE / "prepared", tmp_path / "prepared")
    profile = tmp_path / "prepared/dataset-53995.json"
    data = json.loads(profile.read_bytes())
    data["bins"]["0"][field] = replacement
    profile.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="native sample census"):
        scorer.score(tmp_path)
    assert not (tmp_path / "scores.csv").exists()


def test_score_refuses_changed_chronology_owner(tmp_path: Path) -> None:
    """Unchanged vectors cannot disguise a substituted native time owner."""
    copytree(SOURCE / "prepared", tmp_path / "prepared")
    profile = tmp_path / "prepared/dataset-53995.json"
    data = json.loads(profile.read_bytes())
    data["chronology_id"] = "38666"
    profile.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="native sample census"):
        scorer.score(tmp_path)
    assert not (tmp_path / "scores.csv").exists()


def test_stage_refuses_missing_manifest_or_replaced_frozen_prediction(
    tmp_path: Path,
) -> None:
    """A staging caller's observed and frozen identities survive the score boundary."""
    copytree(SOURCE / "prepared", tmp_path / "prepared")
    for dataset in consumer.TARGETS:
        scorer.predict(dataset, tmp_path, SOURCE / "config.json")
    manifest_file = tmp_path / "input-manifest.json"
    manifest_file.write_bytes((SOURCE / "input-manifest.json").read_bytes())
    predictions = {
        dataset: tmp_path / "predictions" / f"site-{owner}.json"
        for dataset, owner in consumer.TARGETS.items()
    }
    pins = scorer.ScoreInputPins(
        sha256(manifest_file.read_bytes()).hexdigest(),
        {
            dataset: sha256(
                (tmp_path / "prepared" / f"dataset-{dataset}.json").read_bytes()
            ).hexdigest()
            for dataset in consumer.TARGETS
        },
        {
            dataset: sha256(path.read_bytes()).hexdigest()
            for dataset, path in predictions.items()
        },
    )
    scorer.score(tmp_path, pins=pins)
    original_scores = (tmp_path / "scores.csv").read_bytes()
    original_manifest = manifest_file.read_bytes()
    manifest_file.unlink()
    with pytest.raises(ValueError, match="manifest differs from its stage pin"):
        scorer.score(tmp_path, pins=pins)
    manifest_file.write_bytes(original_manifest)
    prediction = predictions["19913"]
    prediction.write_bytes(prediction.read_bytes() + b"\n")
    with pytest.raises(
        ValueError, match="prediction differs from its independent freeze"
    ):
        scorer.score(tmp_path, pins=pins)
    assert (tmp_path / "scores.csv").read_bytes() == original_scores
