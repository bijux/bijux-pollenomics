"""Regression controls for source-bound Swedish scores and admitted site IDs."""

from __future__ import annotations

from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
from shutil import copytree
import sys
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as scorer
from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    swedish_direct_pollen as consumer,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_direct_pollen import (
    _review_results,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_score_review import (
    review_scored_products,
)
from bijux_pollenomics_dev.source_completion.swedish_owner_roster import (
    SCHEMA as OWNER_ROSTER_SCHEMA,
)
from bijux_pollenomics_dev.source_completion.swedish_owner_roster import (
    native_site_metadata,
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
    _prepare_current_predictions(baseline)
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
    tmp_path: Path,
    admitted_current_stage: Path,
    schema: str,
    posture: str | None,
    message: str,
) -> None:
    files, frozen = retained()
    path = tmp_path / "prediction.json"
    name = "predictions/site-13338.json"
    valid = admitted_current_stage / name if schema.endswith(".v2") else files[name]
    value = json.loads(valid.read_bytes())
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


def _prepare_current_predictions(work: Path) -> str:
    manifest = scorer.prepare(ROOT / consumer.RAW, work, SOURCE / "config.json")
    for dataset in consumer.TARGETS:
        scorer.predict(dataset, work, SOURCE / "config.json", manifest_sha256=manifest)
    return manifest


@pytest.fixture(scope="module")
def admitted_current_stage(tmp_path_factory: pytest.TempPathFactory) -> Path:
    stage = tmp_path_factory.mktemp("admitted-current-stage")
    _prepare_current_predictions(stage)
    return stage


@pytest.mark.parametrize(
    ("field", "replacement"), [("sample_count", 9), ("all_nisp_count", 9362)]
)
def test_score_refuses_valid_looking_native_effort_replacement(
    tmp_path: Path, field: str, replacement: int, admitted_current_stage: Path
) -> None:
    """The native source census owns effort and the excluded count denominator."""
    copytree(admitted_current_stage / "prepared", tmp_path / "prepared")
    copytree(admitted_current_stage / "predictions", tmp_path / "predictions")
    profile = tmp_path / "prepared/dataset-53995.json"
    data = json.loads(profile.read_bytes())
    data["bins"]["0"][field] = replacement
    profile.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="native sample census"):
        scorer.score(tmp_path)
    assert not (tmp_path / "scores.csv").exists()


def test_score_refuses_changed_chronology_owner(
    tmp_path: Path, admitted_current_stage: Path
) -> None:
    """Unchanged vectors cannot disguise a substituted native time owner."""
    copytree(admitted_current_stage / "prepared", tmp_path / "prepared")
    copytree(admitted_current_stage / "predictions", tmp_path / "predictions")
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
    _prepare_current_predictions(tmp_path)
    manifest_file = tmp_path / "input-manifest.json"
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


@pytest.mark.parametrize(
    ("defect", "message"),
    [
        ("equal-size-native-substitution", "sample or analysis-unit identity repeats"),
        ("duplicate-edition", "duplicate Neotoma dataset"),
        ("foreign-model", "selected calibrated BP chronology"),
        ("ambiguous-model", "ambiguous or unqualified chronology"),
        ("invalid-crs", "CRS is not EPSG:4326"),
    ],
)
def test_native_admission_refuses_changed_source_ownership(
    tmp_path: Path, defect: str, message: str
) -> None:
    """Reopen actual EPD records with one controlled ownership or metadata change."""
    from copy import deepcopy

    source = tmp_path / "raw"
    source.mkdir()
    for part in ("part-004.json", "part-008.json"):
        original = json.loads((ROOT / consumer.RAW / part).read_bytes())
        rows = [
            row
            for row in original["rows"]
            if str(row["site"]["dataset"]["datasetid"]) in consumer.TARGETS
        ]
        if part == "part-008.json":
            target = next(
                row for row in rows if row["site"]["dataset"]["datasetid"] == 54001
            )
            site = target["site"]
            collection = site["collectionunit"]
            samples = collection["dataset"]["samples"]
            if defect == "equal-size-native-substitution":
                by_id = {
                    sample["sampleid"]: index for index, sample in enumerate(samples)
                }
                assert len(samples) == 52
                samples[by_id[552390]] = deepcopy(samples[by_id[552391]])
                assert len(samples) == 52
            elif defect == "duplicate-edition":
                rows.append(deepcopy(target))
            elif defect == "foreign-model":
                for sample in samples:
                    sample["ages"][0]["chronologyid"] = 38418
            elif defect == "ambiguous-model":
                other = deepcopy(collection["chronologies"][0])
                other["chronology"]["chronologyid"] = 38418
                collection["chronologies"].append(other)
            else:
                geography = json.loads(site["geography"])
                geography["crs"]["properties"]["name"] = "EPSG:3857"
                site["geography"] = json.dumps(geography)
        (source / part).write_text(json.dumps({"rows": rows}), encoding="utf-8")
    output = tmp_path / "prepared-study"
    with pytest.raises(ValueError, match=message):
        scorer.prepare(source, output, SOURCE / "config.json")
    assert not output.exists()


def test_modified_target_design_cannot_reseal_preparation(
    tmp_path: Path, admitted_current_stage: Path
) -> None:
    manifest_path = admitted_current_stage / "input-manifest.json"
    initial = manifest_path.read_bytes()
    manifest = json.loads(initial)
    config = json.loads((SOURCE / "config.json").read_bytes())
    for axis in ("latitude", "longitude"):
        config["sites"]["19913"][axis] = config["sites"]["53995"][axis]
        manifest["source_site_metadata"]["19913"][axis] = config["sites"]["53995"][axis]
    edited = tmp_path / "config.json"
    edited.write_text(json.dumps(config), encoding="utf-8")
    manifest["config_sha256"] = sha256(edited.read_bytes()).hexdigest()
    (tmp_path / manifest_path.name).write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="native owner or coordinate"):
        scorer.prepare(ROOT / consumer.RAW, tmp_path / "new", edited)
    with pytest.raises(ValueError, match="manifest differs from its preparation pin"):
        scorer.predict(
            "19913", tmp_path, edited, manifest_sha256=sha256(initial).hexdigest()
        )
    assert not (tmp_path / "predictions").exists()


@pytest.mark.parametrize(
    ("defect", "message"),
    [
        ("cross-fold", "training complement differs"),
        ("duplicate-bin", "bin or method roster differs"),
        ("missing-bin", "bin or method roster differs"),
        ("fractional-bin", "bin or method roster differs"),
        ("scale-self-donor", "scale provenance differs"),
        ("coordinate", "coordinate or training complement differs"),
        ("negative-fraction", "training complement differs"),
    ],
)
def test_last_invalid_fold_refuses_before_any_outcome_read(
    tmp_path: Path,
    admitted_current_stage: Path,
    monkeypatch: pytest.MonkeyPatch,
    defect: str,
    message: str,
) -> None:
    copytree(admitted_current_stage / "predictions", tmp_path / "predictions")
    path = tmp_path / "predictions/site-28872.json"
    result = json.loads(path.read_bytes())
    if defect == "cross-fold":
        other = json.loads((tmp_path / "predictions/site-28869.json").read_bytes())
        result["predictions"] = other["predictions"]
    elif defect == "duplicate-bin":
        result["predictions"][-1] = result["predictions"][0]
    elif defect == "missing-bin":
        result["predictions"] = [
            row for row in result["predictions"] if row["bin_id"] != 11
        ]
    elif defect in {"fractional-bin", "scale-self-donor"}:
        _replace_fold_identity(result, "54001", defect)
    elif defect == "coordinate":
        result["predictions"][0]["target_coordinate_used"]["latitude"] = 63.88333
    else:
        fractions = result["predictions"][0]["predicted_fractions"]
        fractions[next(iter(fractions))] = -0.1
    path.write_text(json.dumps(result), encoding="utf-8")

    def refuse_outcome(*args: object, **kwargs: object) -> None:
        pytest.fail("An outcome read was attempted before the last fold was admitted")

    monkeypatch.setattr(scorer, "_scoring_inputs", refuse_outcome)
    with pytest.raises(ValueError, match=message):
        scorer.score(tmp_path)
    assert not (tmp_path / "scores.csv").exists()


def test_source_roster_bound_to_prepared_bins_and_preventing_repeated_weight(
    tmp_path: Path, admitted_current_stage: Path
) -> None:
    workdir = tmp_path / "source-roster"
    copytree(admitted_current_stage, workdir)
    path = workdir / "input-manifest.json"
    manifest = json.loads(path.read_bytes())
    roster = manifest["source_sample_roster"]
    assert (
        sum(len(owners) for profile in roster.values() for owners in profile.values())
        == 228
    )
    bins = json.loads((SOURCE / "config.json").read_bytes())["common_age_bin_ids"]
    assert (
        sum(len(profile[str(bin_id)]) for profile in roster.values() for bin_id in bins)
        == 173
    )
    roster["54001"]["0"][0] = roster["54001"]["0"][1]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(
        ValueError, match="source sample or analysis-unit roster overlaps"
    ):
        scorer.score(workdir)
    assert not (workdir / "scores.csv").exists()


def test_result_reader_refuses_resealed_foreign_target_coordinate(
    tmp_path: Path,
) -> None:
    files, frozen = retained()
    prediction = json.loads(files["predictions/site-13338.json"].read_bytes())
    prediction["predictions"][0]["target_coordinate_used"] = {
        "latitude": 55.46667,
        "longitude": 13.81667,
    }
    changed = tmp_path / "target-geometry.json"
    changed.write_text(json.dumps(prediction), encoding="utf-8")
    files["predictions/site-13338.json"] = changed
    frozen["19913"] = sha256(changed.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="owner, coordinate"):
        review_scored_products(
            {name: path.read_bytes() for name, path in files.items()},
            frozen,
            consumer.TARGETS,
            consumer.METHODS,
            BINS,
            TAXA,
        )


def _replace_fold_identity(
    prediction: dict[str, Any], target: str, defect: str
) -> None:
    if defect == "fractional-bin":
        row = next(
            row
            for row in prediction["predictions"]
            if row["bin_id"] == 3 and row["candidate_id"] == "nearest_site"
        )
        fit = next(
            row
            for row in prediction["fit_records"]
            if row["bin_id"] == 3 and row["method"] == "nearest_site"
        )
        row["bin_id"] = fit["bin_id"] = 3.25
    else:
        fit = next(
            row
            for row in prediction["fit_records"]
            if row["bin_id"] == 3 and row["method"] == "clr_rbf_ridge"
        )
        fit["length_scale_provenance"]["training_dataset_ids"][0] = target


@pytest.mark.parametrize(
    ("defect", "message"),
    [
        ("fractional-bin", "bin or method roster differs"),
        ("scale-self-donor", "scale provenance differs"),
    ],
)
def test_result_reader_refuses_resealed_inconsistent_fit_identity(
    tmp_path: Path, admitted_current_stage: Path, defect: str, message: str
) -> None:
    copytree(admitted_current_stage, tmp_path, dirs_exist_ok=True)
    scorer.score(tmp_path)
    files = {name: (tmp_path / name).read_bytes() for name in consumer.PRODUCTS}
    frozen = {
        dataset: sha256(files[f"predictions/site-{site}.json"]).hexdigest()
        for dataset, site in consumer.TARGETS.items()
    }
    prepared = {
        dataset: sha256(files[f"prepared/dataset-{dataset}.json"]).hexdigest()
        for dataset in consumer.TARGETS
    }
    review_scored_products(
        files, frozen, consumer.TARGETS, consumer.METHODS, BINS, TAXA, prepared
    )
    name = "predictions/site-13338.json"
    prediction = json.loads(files[name])
    _replace_fold_identity(prediction, "19913", defect)
    files[name] = json.dumps(prediction).encode()
    new_digest = sha256(files[name]).hexdigest()
    files["scores.csv"] = files["scores.csv"].replace(
        frozen["19913"].encode(), new_digest.encode()
    )
    frozen["19913"] = new_digest
    with pytest.raises(ValueError, match=message):
        review_scored_products(
            files, frozen, consumer.TARGETS, consumer.METHODS, BINS, TAXA, prepared
        )


@pytest.fixture(scope="module")
def admitted_four_site_stage(tmp_path_factory: pytest.TempPathFactory) -> Path:
    stage = tmp_path_factory.mktemp("admitted-four-site-stage")
    source = ROOT / consumer.RAW
    dataset = "54020"
    spec = {
        "site_id": "28887",
        "collection_unit_id": "39256",
        "part": "part-008.json",
        "database": "European Pollen Database",
        "dataset_type": "pollen",
    }
    records, _ = scorer._records(source, {dataset: spec})
    site = records[dataset]["site"]
    config = deepcopy(CONFIG)
    config["owner_roster_schema"] = OWNER_ROSTER_SCHEMA
    config["fixed_clr_rbf"]["distance_scale"] = (
        "median positive pairwise training distance"
    )
    config["sites"][dataset] = native_site_metadata(dataset, spec, site) | {
        "label": site["sitename"],
        "source": spec,
    }
    design = stage / "design.json"
    design.write_text(json.dumps(config), encoding="utf-8")
    manifest = scorer.prepare(source, stage, design)
    for target in config["sites"]:
        scorer.predict(target, stage, design, manifest_sha256=manifest)
    prepared = {
        target: sha256(
            (stage / f"prepared/dataset-{target}.json").read_bytes()
        ).hexdigest()
        for target in config["sites"]
    }
    frozen = {
        target: sha256(
            (stage / f"predictions/dataset-{target}.json").read_bytes()
        ).hexdigest()
        for target in config["sites"]
    }
    scorer.score(stage, pins=scorer.ScoreInputPins(manifest, prepared, frozen))
    return stage


@pytest.mark.parametrize(
    "defect", ["held-out-owner", "duplicate-pair", "missing-pairs"]
)
def test_expanded_training_pair_identity_refuses_before_outcomes_and_at_readback(
    tmp_path: Path,
    admitted_four_site_stage: Path,
    monkeypatch: pytest.MonkeyPatch,
    defect: str,
) -> None:
    work = tmp_path / "fit-audit"
    copytree(admitted_four_site_stage, work)
    config = json.loads((work / "owner-config.json").read_bytes())
    targets = {dataset: site["site_id"] for dataset, site in config["sites"].items()}
    files = {
        name: (work / name).read_bytes()
        for name in ("scores.csv", "predictions-scored.csv", "summary.json")
    }
    prepared, frozen = {}, {}
    for dataset in targets:
        profile = f"prepared/dataset-{dataset}.json"
        prediction = f"predictions/dataset-{dataset}.json"
        files[profile] = (work / profile).read_bytes()
        files[prediction] = (work / prediction).read_bytes()
        prepared[dataset] = sha256(files[profile]).hexdigest()
        frozen[dataset] = sha256(files[prediction]).hexdigest()
    review_scored_products(
        files, frozen, targets, consumer.METHODS, BINS, TAXA, prepared
    )

    dataset = "19913"
    name = f"predictions/dataset-{dataset}.json"
    altered = json.loads(files[name])
    fit = next(
        fit for fit in altered["fit_records"] if fit["method"] == "clr_rbf_ridge"
    )
    provenance = fit["length_scale_provenance"]
    pairs = provenance["training_pairs"]
    assert len(pairs) == 3 and all(targets[dataset] not in pair for pair in pairs)
    if defect == "held-out-owner":
        pairs[0][0] = targets[dataset]
    elif defect == "duplicate-pair":
        pairs[0] = pairs[1]
    else:
        del provenance["training_pairs"]
    files[name] = json.dumps(altered).encode()
    (work / name).write_bytes(files[name])
    digest = sha256(files[name]).hexdigest()
    files["scores.csv"] = files["scores.csv"].replace(
        frozen[dataset].encode(), digest.encode()
    )
    frozen[dataset] = digest
    (work / "scores.csv").unlink()

    def refuse_outcomes(*args: object, **kwargs: object) -> None:
        pytest.fail("Outcomes were opened before the training pairs were admitted")

    monkeypatch.setattr(scorer, "_scoring_inputs", refuse_outcomes)
    manifest = sha256((work / "input-manifest.json").read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="scale provenance differs"):
        scorer.score(work, pins=scorer.ScoreInputPins(manifest, prepared, frozen))
    assert not (work / "scores.csv").exists()
    with pytest.raises(ValueError, match="scale provenance differs"):
        review_scored_products(
            files, frozen, targets, consumer.METHODS, BINS, TAXA, prepared
        )


@pytest.mark.parametrize("owner_mode, expected_rows", [(False, 156), (True, 208)])
def test_score_cli_preserves_point_and_source_pinned_owner_workflows(
    tmp_path: Path,
    admitted_current_stage: Path,
    admitted_four_site_stage: Path,
    monkeypatch: pytest.MonkeyPatch,
    owner_mode: bool,
    expected_rows: int,
) -> None:
    work = tmp_path / "score-stage"
    copytree(admitted_four_site_stage if owner_mode else admitted_current_stage, work)
    args = ["swedish_direct_pollen", "score", "--workdir", str(work)]
    if owner_mode:
        manifest = sha256((work / "input-manifest.json").read_bytes()).hexdigest()
        args.extend(["--expected-manifest-sha256", manifest])
    monkeypatch.setattr(sys, "argv", args)
    scorer.main()
    with (work / "scores.csv").open(newline="") as stream:
        assert len(list(csv.DictReader(stream))) == expected_rows
    if owner_mode:
        assert (work / "scores.csv").read_bytes() == (
            admitted_four_site_stage / "scores.csv"
        ).read_bytes()
        assert "`--expected-manifest-sha256`" in (work / "REPORT.md").read_text()


@pytest.mark.parametrize(
    ("defect", "message"),
    [
        ("unrecorded-pin", "independent preparation pin"),
        ("resealed-config-and-roster", "input manifest differs from its stage pin"),
        ("conflicting-roster", "differs from its native owner or coordinate"),
    ],
)
def test_owner_score_cli_refuses_unanchored_geometry_before_reading_outcomes(
    tmp_path: Path,
    admitted_four_site_stage: Path,
    monkeypatch: pytest.MonkeyPatch,
    defect: str,
    message: str,
) -> None:
    work = tmp_path / "owner-score"
    copytree(admitted_four_site_stage, work)
    manifest_path = work / "input-manifest.json"
    config_path = work / "owner-config.json"
    roster_path = work / "owner-roster.json"
    original_pin = sha256(manifest_path.read_bytes()).hexdigest()
    manifest = json.loads(manifest_path.read_bytes())
    config = json.loads(config_path.read_bytes())
    roster = json.loads(roster_path.read_bytes())
    path = work / "predictions/dataset-19913.json"
    prediction = json.loads(path.read_bytes())
    for axis in ("latitude", "longitude"):
        relocated = config["sites"]["53995"][axis]
        config["sites"]["19913"][axis] = relocated
        manifest["source_site_metadata"]["19913"][axis] = relocated
        if defect != "conflicting-roster":
            roster["sites"]["13338"][axis] = relocated
        for row in prediction["predictions"]:
            row["target_coordinate_used"][axis] = relocated
    path.write_text(json.dumps(prediction), encoding="utf-8")
    roster_path.write_text(json.dumps(roster), encoding="utf-8")
    config_path.write_text(json.dumps(config), encoding="utf-8")
    manifest["owner_roster_sha256"] = sha256(roster_path.read_bytes()).hexdigest()
    manifest["config_sha256"] = sha256(config_path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    (work / "scores.csv").unlink()

    def refuse_outcomes(*args: object, **kwargs: object) -> None:
        pytest.fail("Outcomes were opened before physical-site geometry was admitted")

    monkeypatch.setattr(scorer, "_scoring_inputs", refuse_outcomes)
    args = ["swedish_direct_pollen", "score", "--workdir", str(work)]
    if defect != "unrecorded-pin":
        supplied_pin = (
            sha256(manifest_path.read_bytes()).hexdigest()
            if defect == "conflicting-roster"
            else original_pin
        )
        args.extend(["--expected-manifest-sha256", supplied_pin])
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(ValueError, match=message):
        scorer.main()
    assert not (work / "scores.csv").exists()


def test_complete_reordered_folds_keep_the_scored_population(
    tmp_path: Path, admitted_current_stage: Path
) -> None:
    baseline = tmp_path / "original"
    reordered = tmp_path / "reordered"
    for work in (baseline, reordered):
        copytree(admitted_current_stage, work)
    for path in (reordered / "predictions").glob("*.json"):
        result = json.loads(path.read_bytes())
        result["predictions"].reverse()
        result["fit_records"].reverse()
        path.write_text(json.dumps(result), encoding="utf-8")
    for work in (baseline, reordered):
        scorer.score(work)
    for name in ("predictions-scored.csv", "summary.json"):
        assert (baseline / name).read_bytes() == (reordered / name).read_bytes()
    assert sum(1 for _ in (reordered / "scores.csv").open()) == 157
