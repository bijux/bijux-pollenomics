"""Admit complete source-record rosters for Swedish physical-site holdouts."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_dev.source_completion.swedish_owner_roster import (
    held_out_site,
    owner_roster,
    training_sites,
)


def profiles() -> dict[str, dict[str, Any]]:
    result = {}
    for dataset, site, sample in (("d1", "s1", 11), ("d2", "s1", 12), ("d3", "s2", 13)):
        result[dataset] = {
            "dataset_id": dataset,
            "site_id": site,
            "group_id": f"neotoma-site:{site}",
            "latitude": 60.0 if site == "s1" else 58.0,
            "longitude": 15.0,
            "bins": {
                "0": {
                    "native_sample_ids": [sample],
                    "native_analysis_unit_ids": [sample + 1000],
                    "sample_count": 1,
                    "counts": {"pollen": 7},
                }
            },
        }
    return result


def test_roster_preserves_multiple_datasets_without_exposing_counts() -> None:
    roster = owner_roster(profiles(), {"0"})
    sites = roster["sites"]
    assert set(sites) == {"s1", "s2"}
    assert sites["s1"]["datasets"] == {"d1": {"0": [11]}, "d2": {"0": [12]}}
    assert "counts" not in repr(roster)
    assert held_out_site(roster, "d2") == ("s1", ("d1", "d2"), {"s2": ("d3",)})


def test_holdout_refuses_reassigned_or_overlapping_source_records() -> None:
    roster = owner_roster(profiles(), {"0"})
    roster["sites"]["s2"]["datasets"]["d3"]["0"] = [11]
    with pytest.raises(ValueError, match="overlaps"):
        held_out_site(roster, "d1")
    roster = owner_roster(profiles(), {"0"})
    roster["sites"]["s2"]["analysis_units"]["d3"]["0"] = [1011]
    with pytest.raises(ValueError, match="analysis-unit roster overlaps"):
        held_out_site(roster, "d1")


def test_new_dataset_requires_explicit_source_identity() -> None:
    from bijux_pollenomics_dev.source_completion.swedish_direct_pollen import (
        _dataset_specs,
    )

    config: dict[str, Any] = {
        "owner_roster_schema": "swedish-direct-pollen-owner-roster.v1",
        "sites": {
            "123": {
                "site_id": "55",
                "label": "site",
                "source": {
                    "collection_unit_id": "66",
                    "part": "part-004.json",
                    "dataset_type": "pollen",
                    "database": "European Pollen Database",
                },
            }
        },
    }
    assert _dataset_specs(config)["123"]["site_id"] == "55"
    config["sites"]["123"]["source"]["part"] = "../part-004.json"
    with pytest.raises(ValueError, match="source identity"):
        _dataset_specs(config)
    del config["sites"]["123"]["source"]
    with pytest.raises(ValueError, match="source identity"):
        _dataset_specs(config)


def test_site_macro_weights_owners_equally_with_multiple_datasets() -> None:
    from bijux_pollenomics_dev.source_completion.swedish_direct_pollen import (
        METHODS,
        _summarize_scores,
    )

    targets = {"d1": "s1", "d2": "s1", "d3": "s2"}
    rows: list[dict[str, Any]] = [
        {
            "candidate_id": method,
            "target_dataset_id": dataset,
            "target_site_id": site,
            "target_site": "shared label" if dataset != "d2" else "other alias",
            "bin_id": bin_id,
            "status": "scored",
            "mae_fraction": 0.1 if site == "s1" else 0.9,
            "hellinger_distance": 0.2 if site == "s1" else 0.8,
        }
        for method in METHODS
        for dataset, site in targets.items()
        for bin_id in (0, 1)
    ]
    result = _summarize_scores(rows, targets, {0, 1}, allow_shared_owner=True)
    for entry in result.values():
        assert entry["site_macro_mae_fraction"] == pytest.approx(0.5)
        assert entry["site_macro_hellinger"] == pytest.approx(0.5)
        assert (entry["attempted"], entry["physical_sites"], entry["site_bins"]) == (
            6,
            2,
            4,
        )
        assert entry["per_site"]["s1"]["scored_dataset_bins"] == 4
        assert entry["per_site"]["s1"]["scored_bins"] == 2
    renamed = deepcopy(rows)
    for row in renamed:
        row["target_site"] = "renamed " + row["target_dataset_id"]
    renamed.reverse()
    reordered = _summarize_scores(renamed, targets, {0, 1}, allow_shared_owner=True)
    for method in METHODS:
        for field in (
            "site_macro_mae_fraction",
            "site_macro_hellinger",
            "attempted",
            "scored",
            "physical_sites",
            "site_bins",
        ):
            assert reordered[method][field] == result[method][field]
        for site in targets.values():
            for field in (
                "site_macro_mae_fraction",
                "site_macro_hellinger",
                "scored_bins",
                "scored_dataset_bins",
                "dataset_ids",
            ):
                assert (
                    reordered[method]["per_site"][site][field]
                    == result[method]["per_site"][site][field]
                )
    rows[0]["target_site_id"] = "s2"
    with pytest.raises(ValueError, match="owner or status"):
        _summarize_scores(rows, targets, {0, 1}, allow_shared_owner=True)


def test_training_pools_each_owner_without_loading_target_profiles() -> None:
    values = profiles()
    roster = owner_roster(values, {"0"})
    target_site, target_datasets, training = training_sites(
        roster, "d3", {name: values[name] for name in ("d1", "d2")}, ("pollen",)
    )
    assert (target_site, target_datasets) == ("s2", ("d3",))
    assert set(training) == {"s1"}
    assert training["s1"]["dataset_ids"] == ("d1", "d2")
    assert training["s1"]["bins"]["0"] == {"pollen": 14}
    values["d1"]["bins"]["0"]["native_sample_ids"] = [15]
    with pytest.raises(ValueError, match="sample or taxon roster"):
        training_sites(
            roster, "d3", {name: values[name] for name in ("d1", "d2")}, ("pollen",)
        )


def test_prediction_excludes_all_target_owner_datasets(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_direct_pollen import (
        _predict_owner_site,
    )

    values = profiles()
    values["d4"] = deepcopy(values["d3"])
    values["d4"].update(
        dataset_id="d4", site_id="s3", group_id="neotoma-site:s3", latitude=57.0
    )
    values["d4"]["bins"]["0"]["native_sample_ids"] = [14]
    values["d4"]["bins"]["0"]["native_analysis_unit_ids"] = [1014]
    for profile in values.values():
        profile["bins"]["0"]["counts"] = {"A": 7, "B": 3}
    roster = owner_roster(values, {"0"})
    roster_path = tmp_path / "owner-roster.json"
    roster_path.write_text(json.dumps(roster))
    (tmp_path / "prepared").mkdir()
    for dataset in ("d3", "d4"):
        (tmp_path / "prepared" / f"dataset-{dataset}.json").write_text(
            json.dumps(values[dataset])
        )
    config = {
        "sites": {
            dataset: {
                field: profile[field]
                for field in ("site_id", "group_id", "latitude", "longitude")
            }
            | {"record_id": f"neotoma-dataset:{dataset}"}
            for dataset, profile in values.items()
        },
        "closed_taxa": ["A", "B"],
        "common_age_bin_ids": [0],
        "fixed_clr_rbf": {
            "distance_scale": "median positive pairwise training distance",
            "ridge_penalty": 0.01,
            "training_zero_handling": "add 0.5 to each declared training taxon only",
        },
    }
    config_path = tmp_path / "owner-config.json"
    config_path.write_text(json.dumps(config))
    (tmp_path / "input-manifest.json").write_text(
        json.dumps(
            {
                "owner_roster_sha256": sha256(roster_path.read_bytes()).hexdigest(),
                "source_site_metadata": config["sites"],
                "config_sha256": sha256(config_path.read_bytes()).hexdigest(),
                "prepared_profile_sha256": {
                    dataset: sha256(json.dumps(profile).encode()).hexdigest()
                    for dataset, profile in values.items()
                },
            }
        )
    )
    manifest = json.loads((tmp_path / "input-manifest.json").read_bytes())
    _predict_owner_site("d1", tmp_path, config, manifest)
    result = json.loads((tmp_path / "predictions/dataset-d1.json").read_bytes())
    assert result["withheld_dataset_ids"] == ["d1", "d2"]
    assert len(result["predictions"]) == 4
    assert all(
        row["training_dataset_ids"] == ["d3", "d4"] for row in result["predictions"]
    )
    for dataset in ("d1", "d2"):
        (tmp_path / "prepared" / f"dataset-{dataset}.json").write_text(
            json.dumps(values[dataset])
        )
    (tmp_path / "prepared/dataset-d3.json").unlink()
    _predict_owner_site("d3", tmp_path, config, manifest)
    result = json.loads((tmp_path / "predictions/dataset-d3.json").read_bytes())
    assert result["withheld_dataset_ids"] == ["d3"]
    assert all(
        row["training_dataset_ids"] == ["d1", "d2", "d4"]
        for row in result["predictions"]
    )
    assert all(
        row["training_site_ids"] == ["s1", "s3"] for row in result["fit_records"]
    )


def test_multiple_dataset_owner_runs_scoring_and_independent_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep the complete roster and score a captured training snapshot."""
    import csv
    import io

    from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as scorer
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
        swedish_direct_pollen as outer,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_score_review import (
        CSV_SCHEMAS,
        review_scored_products,
    )

    values = profiles()
    values["d4"] = deepcopy(values["d3"])
    values["d4"].update(
        dataset_id="d4", site_id="s3", group_id="neotoma-site:s3", latitude=57.0
    )
    values["d4"]["bins"]["0"]["native_sample_ids"] = [14]
    values["d4"]["bins"]["0"]["native_analysis_unit_ids"] = [1014]
    for index, (dataset, profile) in enumerate(values.items(), 1):
        profile["site"] = "alias" if dataset == "d2" else "shared label"
        profile["record_id"] = f"neotoma-dataset:{dataset}"
        profile["bins"]["0"].update(
            counts={"A": index, "B": 10 - index},
            closed_nisp_count=10,
            all_nisp_count=10,
        )
    roster = owner_roster(values, {"0"})
    config = {
        "owner_roster_schema": "swedish-direct-pollen-owner-roster.v1",
        "sites": {
            dataset: {
                field: profile[field]
                for field in ("site_id", "group_id", "latitude", "longitude")
            }
            | {"record_id": f"neotoma-dataset:{dataset}"}
            for dataset, profile in values.items()
        },
        "closed_taxa": ["A", "B"],
        "common_age_bin_ids": [0],
        "fixed_clr_rbf": {
            "distance_scale": "median positive pairwise training distance",
            "ridge_penalty": 0.01,
            "training_zero_handling": "add 0.5 to each declared training taxon only",
        },
    }
    roster_path, config_path = (
        tmp_path / "owner-roster.json",
        tmp_path / "owner-config.json",
    )
    roster_path.write_text(json.dumps(roster))
    config_path.write_text(json.dumps(config))
    (tmp_path / "input-manifest.json").write_text(
        json.dumps(
            {
                "owner_roster_sha256": sha256(roster_path.read_bytes()).hexdigest(),
                "source_site_metadata": config["sites"],
                "config_sha256": sha256(config_path.read_bytes()).hexdigest(),
                "prepared_profile_sha256": {
                    dataset: sha256(json.dumps(profile).encode()).hexdigest()
                    for dataset, profile in values.items()
                },
            }
        )
    )
    (tmp_path / "prepared").mkdir()
    for dataset, profile in values.items():
        (tmp_path / "prepared" / f"dataset-{dataset}.json").write_text(
            json.dumps(profile)
        )
    for dataset in values:
        scorer.predict(
            dataset,
            tmp_path,
            config_path,
            manifest_sha256=sha256(
                (tmp_path / "input-manifest.json").read_bytes()
            ).hexdigest(),
        )
    manifest_path = tmp_path / "input-manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    profiles_before = {
        dataset: (tmp_path / "prepared" / f"dataset-{dataset}.json").read_bytes()
        for dataset in values
    }
    pins = scorer.ScoreInputPins(
        sha256(manifest_bytes).hexdigest(),
        {dataset: sha256(raw).hexdigest() for dataset, raw in profiles_before.items()},
        {
            dataset: sha256(
                (tmp_path / "predictions" / f"dataset-{dataset}.json").read_bytes()
            ).hexdigest()
            for dataset in values
        },
    )
    scorer.score(tmp_path, pins=pins)
    baseline = (tmp_path / "scores.csv").read_bytes()
    raced = False

    def exchange_training_profile(path: Path, *, max_bytes: int) -> bytes:
        nonlocal raced
        if path.parent.name == "predictions" and not raced:
            raced = True
            changed = json.loads(profiles_before["d3"])
            changed["bins"]["0"]["counts"] = {"A": 7, "B": 3}
            altered = json.dumps(changed).encode()
            (tmp_path / "prepared/dataset-d3.json").write_bytes(altered)
            manifest = json.loads(manifest_bytes)
            manifest["prepared_profile_sha256"]["d3"] = sha256(altered).hexdigest()
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        return read_regular_file(path, max_bytes=max_bytes)

    monkeypatch.setattr(scorer, "read_regular_file", exchange_training_profile)
    with pytest.raises(ValueError, match="prepared profile identity differs"):
        scorer.score(tmp_path, pins=pins)
    assert raced and (tmp_path / "scores.csv").read_bytes() == baseline
    (tmp_path / "prepared/dataset-d3.json").write_bytes(profiles_before["d3"])
    manifest_path.write_bytes(manifest_bytes)
    targets = {dataset: profile["site_id"] for dataset, profile in values.items()}
    names = (
        ["scores.csv", "predictions-scored.csv", "summary.json"]
        + [f"prepared/dataset-{dataset}.json" for dataset in targets]
        + [f"predictions/dataset-{dataset}.json" for dataset in targets]
    )
    files = {name: (tmp_path / name).read_bytes() for name in names}
    frozen = {
        dataset: sha256(files[f"predictions/dataset-{dataset}.json"]).hexdigest()
        for dataset in targets
    }
    prepared = {
        dataset: sha256(files[f"prepared/dataset-{dataset}.json"]).hexdigest()
        for dataset in targets
    }
    methods = {
        "training_mean",
        "nearest_site",
        "inverse_distance_squared",
        "clr_rbf_ridge",
    }
    review_scored_products(files, frozen, targets, methods, {0}, {"A", "B"}, prepared)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer, fieldnames=CSV_SCHEMAS["cohort.csv"], lineterminator="\n"
    )
    writer.writeheader()
    for dataset, site in targets.items():
        writer.writerow({"neotoma_dataset_id": dataset, "neotoma_site_id": site})
    files["cohort.csv"] = buffer.getvalue().encode()
    for name in ("input-manifest.json", "owner-roster.json", "owner-config.json"):
        files[name] = (tmp_path / name).read_bytes()
    repository = tmp_path / "repository"
    family = repository / outer.FAMILY
    family.mkdir(parents=True)
    (family / "config.json").write_bytes(files["owner-config.json"])
    outer._review_results(repository, files, frozen, prepared)
    summary = json.loads(files["summary.json"])
    assert summary["training_mean"]["physical_sites"] == 3
    assert summary["training_mean"]["per_site"]["s1"]["dataset_ids"] == ["d1", "d2"]
    summary["training_mean"]["physical_sites"] = 4
    files["summary.json"] = json.dumps(summary).encode()
    with pytest.raises(ValueError, match="physical-site denominator"):
        review_scored_products(
            files, frozen, targets, methods, {0}, {"A", "B"}, prepared
        )


@pytest.mark.parametrize(
    "defect",
    [
        "overlap",
        "unit_overlap",
        "unit_missing",
        "unit_invalid",
        "coordinate",
        "owner",
        "missing",
        "count",
    ],
)
def test_roster_refuses_ambiguous_source_ownership(defect: str) -> None:
    values = deepcopy(profiles())
    if defect == "overlap":
        values["d2"]["bins"]["0"]["native_sample_ids"] = [11]
    elif defect == "unit_overlap":
        values["d2"]["bins"]["0"]["native_analysis_unit_ids"] = [1011]
    elif defect == "unit_missing":
        del values["d2"]["bins"]["0"]["native_analysis_unit_ids"]
    elif defect == "unit_invalid":
        values["d2"]["bins"]["0"]["native_analysis_unit_ids"] = [0]
    elif defect == "coordinate":
        values["d2"]["latitude"] = 61.0
    elif defect == "owner":
        values["d2"]["group_id"] = "neotoma-site:s2"
    elif defect == "missing":
        del values["d2"]["bins"]["0"]["native_sample_ids"]
    else:
        values["d2"]["bins"]["0"]["sample_count"] = 2
    with pytest.raises(ValueError):
        owner_roster(values, {"0"})
