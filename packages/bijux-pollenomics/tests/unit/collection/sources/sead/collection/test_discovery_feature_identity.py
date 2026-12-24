"""Discovery feature identities must correspond to their temporal source roster."""

from collections.abc import Sequence
from copy import deepcopy
import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.sead.collection.repository_surfaces.identity import (
    validate_discovery_surface_identities,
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
    valid = [
        {"properties": {"record_id": "1:dating:7:discovery", "site_uuid": FIRST}},
        {"properties": {"record_id": "1:dating:8:discovery", "site_uuid": FIRST}},
        {"properties": {"record_id": "2:unresolved:discovery", "site_uuid": SECOND}},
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
