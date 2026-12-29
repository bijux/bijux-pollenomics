"""The Nordic prediction file records the baseline's represented contributors."""

from copy import deepcopy
import json
from pathlib import Path
from statistics import median

import pytest

from bijux_pollenomics.analysis.lra_validation.spatial import (
    SiteCoordinate,
    SpatialConfig,
)
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics_dev.source_completion import nordic_direct_pollen as nordic
from bijux_pollenomics_dev.source_completion.nordic import prediction_scope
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


_TINY_DISTANCE = 1.67e-13


def _distance_request(
    workdir: Path, latitudes: tuple[float, ...]
) -> tuple[dict[str, object], dict[str, object]]:
    inputs = workdir / "inputs"
    inputs.mkdir()
    training: dict[str, object] = {
        f"group:{index}": {
            "country": "SE",
            "group_id": f"group:{index}",
            "site_id": f"site:{index}",
            "record_id": f"record:{index}",
            "coordinate": {"latitude": latitude, "longitude": 9.0},
            "bins": {
                "0": {
                    "closed_nisp": 10,
                    "counts": {
                        name: 10 if name == nordic.TAXA[index] else 0
                        for name in nordic.TAXA
                    },
                }
            },
        }
        for index, latitude in enumerate(latitudes)
    }
    metadata: dict[str, object] = {
        "country": "DK",
        "sites": [
            {
                "site_id": "target",
                "site_name": "distance control",
                "group_id": "group:target",
                "coordinate": {"latitude": 55.0, "longitude": 9.0},
                "candidate_bin_ids": ["0"],
            }
        ],
    }
    (inputs / "training-DK.json").write_text(json.dumps(training))
    (inputs / "metadata-DK.json").write_text(json.dumps(metadata))
    pin_request(workdir)
    return metadata, training


@pytest.mark.parametrize("count", range(4))
@pytest.mark.parametrize("raw_coincident_distance", [0.0, _TINY_DISTANCE])
def test_country_writer_and_reader_use_positive_distances_and_exact_ties(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    count: int,
    raw_coincident_distance: float,
) -> None:
    """Preserve distinct native donors at one point and refuse unsupported folds."""
    latitudes = (55.0,) * count + (56.0, 57.0, 58.0)[count:]
    metadata, training = _distance_request(tmp_path, latitudes)
    distances = [
        distance_km(SiteCoordinate(latitude, 9.0), SiteCoordinate(55.0, 9.0))
        for latitude in latitudes[count:]
    ]
    scales: list[float] = []

    def geodesic(donor: SiteCoordinate, target: SiteCoordinate) -> float:
        return (
            raw_coincident_distance if donor == target else distance_km(donor, target)
        )

    def configuration(scale: float, penalty: float, support_id: str) -> SpatialConfig:
        scales.append(scale)
        return SpatialConfig(scale, penalty, support_id)

    monkeypatch.setattr(prediction_scope, "distance_km", geodesic)
    monkeypatch.setattr(nordic, "SpatialConfig", configuration)
    nordic.predict_country(tmp_path, "DK")
    product = json.loads((tmp_path / "predictions-DK.json").read_bytes())
    prediction_scope.validate_country_predictions(product, "DK", metadata, training)
    stale = deepcopy(product)
    if not distances:
        assert not scales and not product["predictions"]
        assert len(product["refused_targets"]) == 1
        refusal = product["refused_targets"][0]
        assert refusal["reason"] == prediction_scope.NO_POSITIVE_DISTANCE
        assert refusal["refused_methods"] == list(nordic.METHODS)
        assert refusal["training_groups"] == list(training)
        stale["refused_targets"][0]["reason"] = "nonpositive_median_training_distance"
        with pytest.raises(ValueError, match="required target refusal differs"):
            prediction_scope.validate_country_predictions(
                stale, "DK", metadata, training
            )
        return

    assert scales == [median(distances)]
    assert not product["refused_targets"]
    rows = {row["method"]: row for row in product["predictions"]}
    assert set(rows) == set(nordic.METHODS)
    assert all(row["training_group_ids"] == list(training) for row in rows.values())
    assert "baseline_contributors" not in rows["clr_rbf_ridge"]
    for method in nordic.BASELINE_METHODS:
        selection = rows[method]["baseline_contributors"]["contributors"]
        if method == "training_mean" or (
            method == "inverse_distance_squared" and not count
        ):
            expected = list(training)
        else:
            expected = list(training)[: count or 1]
        assert [row["group_id"] for row in selection] == expected
        assert [row["site_id"] for row in selection] == [
            group.replace("group:", "site:") for group in expected
        ]
        if method != "training_mean" and count:
            assert [row["distance_km"] for row in selection] == [0.0] * count
            assert [row["unnormalized_weight"] for row in selection] == [1.0] * count
    stale["predictions"][0]["baseline_contributors"]["contributors"][0][
        "distance_km"
    ] = 1.0
    with pytest.raises(
        ValueError, match="native contributor witness or output differs"
    ):
        prediction_scope.validate_country_predictions(stale, "DK", metadata, training)


@pytest.mark.parametrize(
    "unsupported_distance", [0.0, -1.0, float("nan"), float("inf")]
)
def test_distinct_distance_failure_does_not_create_coincidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, unsupported_distance: float
) -> None:
    """Use endpoint identity for zero distance and preserve a genuinely tiny positive."""
    metadata, training = _distance_request(tmp_path, (55.00000000000001, 57.0))

    def near_distance(donor: SiteCoordinate, target: SiteCoordinate) -> float:
        return _TINY_DISTANCE if donor.latitude < 56 else distance_km(donor, target)

    monkeypatch.setattr(prediction_scope, "distance_km", near_distance)
    nordic.predict_country(tmp_path, "DK")
    product_path = tmp_path / "predictions-DK.json"
    original = product_path.read_bytes()
    product = json.loads(original)
    prediction_scope.validate_country_predictions(product, "DK", metadata, training)
    nearest = next(
        row for row in product["predictions"] if row["method"] == "nearest_site"
    )
    assert (
        nearest["baseline_contributors"]["contributors"][0]["distance_km"]
        == _TINY_DISTANCE
    )

    monkeypatch.setattr(
        prediction_scope, "distance_km", lambda *_: unsupported_distance
    )
    with pytest.raises(ValueError, match="require a finite positive distance"):
        nordic.predict_country(tmp_path, "DK")
    with pytest.raises(ValueError, match="require a finite positive distance"):
        prediction_scope.validate_country_predictions(product, "DK", metadata, training)
    assert product_path.read_bytes() == original


@pytest.mark.parametrize(
    "latitude,longitudes", [(55.0, (-180.0, 180.0)), (90.0, (9.0, 17.0))]
)
def test_exact_wgs84_aliases_are_coincident(
    latitude: float, longitudes: tuple[float, float]
) -> None:
    """Represent exact antimeridian and polar aliases without a rounding threshold."""
    first, second = (SiteCoordinate(latitude, longitude) for longitude in longitudes)
    assert prediction_scope._donor_distance(first, second) == 0.0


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
