"""The Nordic prediction file records the baseline's represented contributors."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion import nordic_direct_pollen as nordic


def test_prediction_captures_selected_groups_and_reconstructs_baselines(
    tmp_path: Path,
) -> None:
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    training = {}
    for group, site, latitude, taxon in (
        ("group:a", "site:a", 56.0, "Alnus"),
        ("group:b", "site:b", 57.0, "Betula"),
    ):
        training[group] = {
            "group_id": group,
            "site_id": site,
            "record_id": f"record:{group}",
            "coordinate": {"latitude": latitude, "longitude": 10.0},
            "bins": {
                "0": {
                    "closed_nisp": 10,
                    "counts": {
                        name: 10 if name == taxon else 0 for name in nordic.TAXA
                    },
                }
            },
        }
    (inputs / "training-DK.json").write_text(json.dumps(training))
    (inputs / "metadata-DK.json").write_text(
        json.dumps(
            {
                "sites": [
                    {
                        "site_id": "target",
                        "site_name": "synthetic target",
                        "group_id": "group:target",
                        "coordinate": {"latitude": 56.0, "longitude": 10.0},
                        "candidate_bin_ids": ["0"],
                    }
                ]
            }
        )
    )

    nordic.predict_country(tmp_path, "DK")
    payload = json.loads((tmp_path / "predictions-DK.json").read_text())
    predictions = {row["method"]: row for row in payload["predictions"]}
    assert set(predictions) == set(nordic.METHODS)
    assert "baseline_contributors" not in predictions["clr_rbf_ridge"]
    for method in nordic.BASELINE_METHODS:
        row = predictions[method]
        evidence = row["baseline_contributors"]
        contributors = evidence["contributors"]
        assert row["training_group_ids"] == ["group:a", "group:b"]
        assert [item["group_id"] for item in contributors] == (
            ["group:a", "group:b"] if method == "training_mean" else ["group:a"]
        )
        assert evidence["distance_used_in_prediction"] is (method != "training_mean")
        assert len(evidence["training_manifest_sha256"]) == 64
        reconstructed = {
            taxon: sum(
                item["closed_composition"][taxon] * item["unnormalized_weight"]
                for item in contributors
            )
            / evidence["weight_sum"]
            for taxon in row["taxon_axis"]
        }
        assert reconstructed == pytest.approx(row["prediction_fractions"])
