"""Discovery feature identities must correspond to their temporal source roster."""

from collections.abc import Sequence
from copy import deepcopy
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.sead.catalog.discovery_temporal import (
    unresolved_discovery_semantics,
)
from bijux_pollenomics.collection.sources.sead.collection.repository_surfaces.discovery_identity import (
    validate_discovery_surface_identities,
)
from bijux_pollenomics.collection.sources.sead.collection.repository_surfaces.identity import (
    validate_normalized_surface_identities,
)

FIRST = "16fd2706-8baf-433b-82eb-8c7fada847da"
SECOND = "6c39f57c-31a9-4a44-b8b7-c5b2798045dc"


def test_discovery_reconciles_temporal_features_and_undated_fallback(
    tmp_path: Path,
) -> None:
    (tmp_path / "derived").mkdir()
    (tmp_path / "normalized").mkdir()
    (tmp_path / "derived/sweden_archaeology_site_discovery.csv").write_text(
        f"site_id,site_uuid\n1,{FIRST}\n2,{SECOND}\n", encoding="utf-8"
    )
    (tmp_path / "normalized/nordic_environmental_sites.csv").write_text(
        "record_id,country\n1,Sweden\n2,Sweden\n", encoding="utf-8"
    )
    (tmp_path / "normalized/nordic_temporal_evidence.csv").write_text(
        f"record_id,site_uuid,country\n1:dating:7,{FIRST},Sweden\n1:dating:8,{FIRST},Sweden\n2:dating:9,{SECOND},Finland\n",
        encoding="utf-8",
    )
    sites = [
        {"site_id": "1", "site_uuid": FIRST},
        {"site_id": "2", "site_uuid": SECOND},
    ]
    site_features: list[dict[str, Any]] = [
        {
            "geometry": None,
            "properties": {
                "record_id": site_id,
                "site_uuid": site_uuid,
                "country": "Sweden",
                "name": f"Site {site_id}",
                "source_url": f"https://example.org/{site_id}",
            },
        }
        for site_id, site_uuid in (("1", FIRST), ("2", SECOND))
    ]
    temporal_features: list[dict[str, Any]] = [
        {
            "properties": {
                "record_id": f"1:dating:{number}",
                "record_count": 1,
                "time_start_bp": number * 100,
                "time_end_bp": number * 100,
                "time_mean_bp": number * 100,
                "time_label": f"{number * 100} BP",
                "temporal_semantics": {
                    "comparability_posture": "numeric_interval_with_caveat"
                },
            }
        }
        for number in (7, 8)
    ]
    (tmp_path / "normalized/nordic_environmental_sites.geojson").write_text(
        json.dumps({"features": site_features}), encoding="utf-8"
    )
    (tmp_path / "normalized/nordic_temporal_evidence.geojson").write_text(
        json.dumps({"features": temporal_features}), encoding="utf-8"
    )
    shared = {
        key: site_features[0]["properties"][key]
        for key in ("country", "name", "source_url", "site_uuid")
    }
    fallback = {
        key: site_features[1]["properties"][key]
        for key in ("country", "name", "source_url", "site_uuid")
    }
    valid: list[dict[str, Any]] = [
        {
            "geometry": None,
            "properties": {
                **shared,
                **temporal_features[0]["properties"],
                "record_id": "1:dating:7:discovery",
            },
        },
        {
            "geometry": None,
            "properties": {
                **shared,
                **temporal_features[1]["properties"],
                "record_id": "1:dating:8:discovery",
            },
        },
        {
            "geometry": None,
            "properties": {
                **fallback,
                "record_id": "2:unresolved:discovery",
                "record_count": 1,
                "time_start_bp": None,
                "time_end_bp": None,
                "time_mean_bp": None,
                "time_label": "",
                "temporal_semantics": unresolved_discovery_semantics("2"),
            },
        },
    ]

    def check(features: Sequence[object]) -> None:
        validate_discovery_surface_identities(
            root=tmp_path,
            normalized_site_identities={"1": FIRST, "2": SECOND},
            discovery_sites=sites,
            features=features,
        )

    check(valid)
    site_source = tmp_path / "normalized/nordic_environmental_sites.csv"
    site_source.write_text(
        "record_id,country\n1,Sweden\n2,Sweden\n3,Sweden\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="discovery site identities differ"):
        check(valid)
    site_source.write_text("record_id,country\n1,Sweden\n2,Sweden\n", encoding="utf-8")
    duplicate = deepcopy(valid)
    duplicate[1] = deepcopy(duplicate[0])
    with pytest.raises(ValueError, match="discovery.*(repeat|differ)"):
        check(duplicate)
    with pytest.raises(ValueError, match="discovery.*differ"):
        check(valid[:-1])
    substituted = deepcopy(valid)
    substituted[1]["properties"]["record_id"] = "1:dating:9:discovery"
    with pytest.raises(ValueError, match="discovery.*differ"):
        check(substituted)
    swap = deepcopy(valid)
    swap[0]["properties"]["record_id"], swap[1]["properties"]["record_id"] = (
        swap[1]["properties"]["record_id"],
        swap[0]["properties"]["record_id"],
    )
    with pytest.raises(ValueError, match="temporal payload differs"):
        check(swap)
    wrong_country = deepcopy(valid)
    wrong_country[0]["properties"]["country"] = "Finland"
    with pytest.raises(ValueError, match="site payload differs"):
        check(wrong_country)
    false_fallback = deepcopy(valid)
    false_fallback[2]["properties"]["temporal_semantics"]["comparability_posture"] = (
        "numeric_interval"
    )
    with pytest.raises(ValueError, match="unresolved fallback differs"):
        check(false_fallback)
    false_window = deepcopy(valid)
    false_window[2]["properties"]["temporal_semantics"]["temporal_window_key"] = (
        "recent_historical"
    )
    with pytest.raises(ValueError, match="unresolved fallback differs"):
        check(false_window)

    temporal = tmp_path / "normalized/nordic_temporal_evidence.csv"
    temporal.write_text(
        temporal.read_text(encoding="utf-8") + f"1:dating:7,{FIRST},Sweden\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="temporal record IDs repeat"):
        check(valid)


def test_normalized_country_must_match_between_csv_and_geojson(tmp_path: Path) -> None:
    normalized = tmp_path / "normalized"
    normalized.mkdir()
    for stem, record_id in (
        ("nordic_environmental_sites", "1"),
        ("nordic_temporal_evidence", "1:dating:7"),
    ):
        (normalized / f"{stem}.csv").write_text(
            f"record_id,site_uuid,country\n{record_id},{FIRST},Sweden\n",
            encoding="utf-8",
        )
        (normalized / f"{stem}.geojson").write_text(
            json.dumps(
                {
                    "features": [
                        {
                            "properties": {
                                "record_id": record_id,
                                "site_uuid": FIRST,
                                "country": "Sweden",
                            }
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
    assert validate_normalized_surface_identities(tmp_path) == {"1": FIRST}
    path = normalized / "nordic_temporal_evidence.geojson"
    changed = json.loads(path.read_bytes())
    changed["features"][0]["properties"]["country"] = "Finland"
    path.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ValueError, match="normalized identities differ"):
        validate_normalized_surface_identities(tmp_path)
    csv_path = normalized / "nordic_temporal_evidence.csv"
    csv_path.write_text(
        f"record_id,site_uuid,country\n1:dating:7,{FIRST},Finland\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="temporal country differs"):
        validate_normalized_surface_identities(tmp_path)


def test_retained_discovery_refuses_same_site_feature_replacement() -> None:
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "configs/pytest.ini").is_file()
    )
    root = repository / "data/sead"
    discovery_path = root / "derived/sweden_archaeology_site_discovery.json"
    if not discovery_path.is_file():
        pytest.skip("retained SEAD discovery source not selected")
    discovery = json.loads(discovery_path.read_bytes())
    features = json.loads(
        (root / "derived/sweden_archaeology_site_discovery.geojson").read_bytes()
    )["features"]
    identities = validate_normalized_surface_identities(root)

    def check(rows: Sequence[object]) -> None:
        validate_discovery_surface_identities(
            root=root,
            normalized_site_identities=identities,
            discovery_sites=discovery["sites"],
            features=rows,
        )

    check(features)
    first_by_site: dict[str, int] = {}
    duplicate = list(features)
    for position, feature in enumerate(features):
        site = feature["properties"]["record_id"].split(":", 1)[0]
        if site in first_by_site:
            duplicate[position] = deepcopy(features[first_by_site[site]])
            break
        first_by_site[site] = position
    else:
        pytest.fail("retained discovery has no site with multiple temporal features")
    with pytest.raises(ValueError, match="discovery feature IDs repeat"):
        check(duplicate)
    wrong_country = list(features)
    wrong_country[0] = deepcopy(features[0])
    wrong_country[0]["properties"]["country"] = "Finland"
    with pytest.raises(ValueError, match="site payload differs"):
        check(wrong_country)
    source_positions: dict[str, int] = {}
    swapped = list(features)
    for position, feature in enumerate(features):
        properties = feature["properties"]
        site = properties["record_id"].split(":", 1)[0]
        other = source_positions.get(site)
        if other is not None and (
            features[other]["properties"]["time_start_bp"],
            features[other]["properties"]["time_end_bp"],
        ) != (properties["time_start_bp"], properties["time_end_bp"]):
            swapped[other] = deepcopy(features[other])
            swapped[position] = deepcopy(feature)
            left = swapped[other]["properties"]
            right = swapped[position]["properties"]
            left["record_id"], right["record_id"] = (
                right["record_id"],
                left["record_id"],
            )
            break
        source_positions[site] = position
    else:
        pytest.fail("retained discovery has no differing same-site intervals")
    with pytest.raises(ValueError, match="temporal payload differs"):
        check(swapped)
    fallback_index = next(
        i
        for i, feature in enumerate(features)
        if feature["properties"]["record_id"].endswith(":unresolved:discovery")
    )
    false_fallback = list(features)
    false_fallback[fallback_index] = deepcopy(features[fallback_index])
    false_fallback[fallback_index]["properties"]["time_start_bp"] = 100
    with pytest.raises(ValueError, match="unresolved fallback differs"):
        check(false_fallback)
