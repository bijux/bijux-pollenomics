"""The Nordic prediction file records the baseline's represented contributors."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion import nordic_direct_pollen as nordic
from bijux_pollenomics_dev.source_completion.nordic.baseline_donor_removal import (
    donor_removal_counterfactuals,
)
from bijux_pollenomics_dev.source_completion.nordic.prediction_scope import (
    PREPARED_FILES,
)
from bijux_pollenomics_dev.source_completion.nordic.represented_roundoff import (
    observed_roundoff,
)


def pin_request(workdir: Path) -> None:
    """Write the prepared input digests before mutating prediction results."""
    manifest_path = workdir / "input-manifest.json"
    manifest = json.loads(manifest_path.read_bytes()) if manifest_path.exists() else {}
    for name in PREPARED_FILES:
        path = workdir / name
        if not path.exists():
            path.write_text("{}")
    manifest["declared_prediction_methods"] = list(nordic.METHODS)
    manifest["prepared_file_sha256"] = {
        name: nordic._sha(workdir / name) for name in PREPARED_FILES
    }
    manifest_path.write_text(json.dumps(manifest))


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
            "country": "SE",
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
                "country": "DK",
                "sites": [
                    {
                        "site_id": "target",
                        "site_name": "synthetic target",
                        "group_id": "group:target",
                        "coordinate": {"latitude": 56.0, "longitude": 10.0},
                        "candidate_bin_ids": ["0"],
                    }
                ],
            }
        )
    )

    pin_request(tmp_path)
    nordic.predict_country(tmp_path, "DK")
    payload = json.loads((tmp_path / "predictions-DK.json").read_text())
    predictions = {row["method"]: row for row in payload["predictions"]}
    assert set(predictions) == set(nordic.METHODS)
    assert "baseline_contributors" not in predictions["clr_rbf_ridge"]
    for method in nordic.BASELINE_METHODS:
        row = predictions[method]
        evidence = row["baseline_contributors"]
        assert evidence["reduction_profile"] == "left-fold-binary64-v1"
        assert all(
            item.actual_error <= item.absolute_bound
            for item in observed_roundoff(row).values()
        )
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


@pytest.mark.parametrize("latitudes", [(56.0, 56.0, 56.0), (56.0, 57.0, 59.0)])
@pytest.mark.parametrize("counts", [(3, 1, 2), (5, 5, 5)])
def test_writer_readback_binds_order_and_refuses_one_ulp(
    tmp_path: Path, latitudes: tuple[float, float, float], counts: tuple[int, int, int]
) -> None:
    """Replay saved country predictions for equal and unequal donor distances."""
    import math

    inputs = tmp_path / "inputs"
    inputs.mkdir()
    training = {}
    for group, latitude, count in zip(("c", "a", "b"), latitudes, counts, strict=True):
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
        row
        for row in payload["predictions"]
        if row["method"] in nordic.BASELINE_METHODS
    ]
    assert len(rows) == 3
    assert (
        len(list(donor_removal_counterfactuals({row["method"]: row for row in rows})))
        == 9
    )
    for row in rows:
        if counts == (5, 5, 5):
            assert row["prediction_fractions"]["Alnus"] == 0.5
        evidence = row["baseline_contributors"]
        assert evidence["reduction_profile"] == "left-fold-binary64-v1"
        assert [donor["group_id"] for donor in evidence["contributors"]] == sorted(
            donor["group_id"] for donor in evidence["contributors"]
        )
        assert all(
            result.actual_error <= result.absolute_bound
            for result in observed_roundoff(row).values()
        )
        row["prediction_fractions"]["Alnus"] = math.nextafter(
            row["prediction_fractions"]["Alnus"], math.inf
        )
        with pytest.raises(ValueError, match="roundoff replay"):
            observed_roundoff(row)


@pytest.mark.parametrize("scale", [0.5, 1.0, 1.5])
def test_closed_vectors_are_independent_of_scalar_fit(scale: float) -> None:
    """An exactly represented mixture still needs a unit composition."""
    from bijux_pollenomics_dev.source_completion.nordic.represented_mixture import (
        require_closed_vector,
    )

    vector = {"Alnus": 0.5 * scale, "Betula": 0.5 * scale}
    if scale == 1.0:
        require_closed_vector(vector, ("Alnus", "Betula"))
    else:
        with pytest.raises(ValueError, match="does not close"):
            require_closed_vector(vector, ("Alnus", "Betula"))
