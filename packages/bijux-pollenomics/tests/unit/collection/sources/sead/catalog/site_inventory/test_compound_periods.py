"""Keep multi-period source claims contextual and indivisible."""

from copy import deepcopy

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
    _build_relative_period_row,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)
from bijux_pollenomics.collection.sources.sead.collection import normalize_sead_rows
from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_claims import (
    normalize_sead_chronology_claims,
)

_BOUNDARIES = {
    "Sweden": {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[10, 55], [25, 55], [25, 70], [10, 70], [10, 55]]],
                },
                "properties": {"name": "Sweden"},
            }
        ],
    }
}


def test_compound_period_claims_remain_single_and_unresolved_in_consumers() -> None:
    labels = (
        "Viking Age - Medieval Period Scandinavia",
        "Mesolithic  - Early Neolithic Scandinavia",
    )
    for label in labels:
        native = _build_relative_period_row(
            {"relative_date_id": 42, "relative_age_id": 8},
            site_id=1,
            relative_age={"label": label, "description": ""},
            method={},
            uncertainty={},
            relation_identity={},
        )
        assert native["relative_age_label"] == label
        assert native["normalized_period_label"] == "multiple_period_labels_unresolved"
        assert native["time_start_bp"] is None and native["time_end_bp"] is None
        old = {
            **native,
            "normalized_period_label": "viking_age"
            if "Viking" in label
            else "mesolithic",
        }
        site = {
            "site_id": 1,
            "site_uuid": "site-1",
            "site_name": "Test",
            "latitude_dd": 59.0,
            "longitude_dd": 18.0,
            "relative_period_rows": [old],
        }
        before = deepcopy(site)
        [point] = normalize_sead_rows([site], country_boundaries=_BOUNDARIES)
        assert site == before
        assert point.temporal_semantics is not None
        assert point.temporal_semantics["original_labels"] == [label]
        assert point.temporal_semantics["normalized_labels"] == [
            "multiple_period_labels_unresolved"
        ]
        [claim] = normalize_sead_chronology_claims(
            [site], provenance_record_id="fixture", build_id="fixture"
        )
        assert claim["source_record_id"] == "42"
        refreshed = deepcopy(site)
        refresh_sead_repository_rows([refreshed])
        assert len(refreshed["relative_period_rows"]) == 1
        assert (
            refreshed["relative_period_rows"][0]["normalized_period_label"]
            == "multiple_period_labels_unresolved"
        )
        assert refreshed["relative_period_rows"][0]["relative_age_label"] == label
        assert refreshed["temporal_summary"]["relative_period_count"] == 1
    single = _build_relative_period_row(
        {"relative_date_id": 43},
        site_id=1,
        relative_age={"label": "Viking Age"},
        method={},
        uncertainty={},
        relation_identity={},
    )
    assert single["normalized_period_label"] == "viking_age"


def test_retained_compound_period_records_remain_indivisible() -> None:
    from collections import Counter
    from hashlib import sha256
    import json
    from pathlib import Path
    import subprocess

    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.temporal import (
        _normalized_period_labels,
    )

    root = Path(__file__).resolve().parents[9]
    source = "data/sead/raw/nordic_sites.json"
    raw = subprocess.run(
        ["git", "show", f"HEAD:{source}"], cwd=root, check=True, capture_output=True
    ).stdout
    assert (
        sha256(raw).hexdigest()
        == "d864d2636763c76c8ffe51983a9e5c6f8d517a0aae33ea640635bd911f7960a6"
    )
    counts: Counter[str] = Counter()
    for site in json.loads(raw)["rows"]:
        for row in site.get("relative_period_rows", []):
            label = row.get("relative_age_label")
            if label in (
                "Viking Age - Medieval Period Scandinavia",
                "Mesolithic  - Early Neolithic Scandinavia",
                "Mesolithic - Early Neolithic Germany",
            ):
                counts[label] += 1
                assert _normalized_period_labels([row]) == [
                    "multiple_period_labels_unresolved"
                ]
    assert counts == {
        "Viking Age - Medieval Period Scandinavia": 257,
        "Mesolithic  - Early Neolithic Scandinavia": 161,
        "Mesolithic - Early Neolithic Germany": 16,
    }
