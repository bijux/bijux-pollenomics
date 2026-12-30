"""Period names retain ownership over descriptive geographic prose."""

import pytest

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.chronology_records import (
    _build_relative_period_row,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)


def test_geographic_description_does_not_supply_an_additional_period() -> None:
    label = "Medieval Norway"
    description = "Medieval period in modern day Norway as defined by PeriodO"
    native = _build_relative_period_row(
        {"relative_date_id": 30970, "relative_age_id": 444},
        site_id=3769,
        relative_age={"label": label, "description": description},
        method={},
        uncertainty={},
        relation_identity={},
    )
    assert native["normalized_period_label"] == "medieval"
    assert native["relative_age_label"] == label
    assert native["relative_age_description"] == description
    native["normalized_period_label"] = "multiple_period_labels_unresolved"
    site = {"site_id": 3769, "relative_period_rows": [native]}
    refresh_sead_repository_rows([site])
    assert site["relative_period_rows"][0]["normalized_period_label"] == "medieval"


def test_compound_and_geographic_vocabulary_is_not_forced_into_one_period() -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.temporal import (
        _normalized_period_label,
    )

    for label in (
        "Roman Iron Age",
        "Pre Roman Iron Age",
        "Viking Age - Medieval Period Scandinavia",
        "Mesolithic - Early Neolithic Germany",
    ):
        assert (
            _normalized_period_label(label, "") == "multiple_period_labels_unresolved"
        )


def test_geography_cannot_supply_a_missing_period_name() -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.temporal import (
        _normalized_period_label,
    )

    for description in (
        "modern day Norway",
        "present-day Norway",
        "Evidence may date to the Medieval period",
    ):
        assert _normalized_period_label("", description) == "unmapped_period_label"
        row = _build_relative_period_row(
            {"relative_date_id": 1},
            site_id=1,
            relative_age={"label": None, "description": description},
            method={},
            uncertainty={},
            relation_identity={},
        )
        assert row["normalized_period_label"] == "unmapped_period_label"
        row["normalized_period_label"] = "historic_or_modern"
        site = {"site_id": 1, "relative_period_rows": [row]}
        refresh_sead_repository_rows([site])
        assert (
            site["relative_period_rows"][0]["normalized_period_label"]
            == "unmapped_period_label"
        )
        assert (
            site["relative_period_rows"][0]["relative_age_description"] == description
        )


def test_stale_category_cannot_override_an_unknown_or_absent_source_name() -> None:
    from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.temporal import (
        _normalized_period_labels,
    )

    for label in ("Unknown", None, ""):
        row = {
            "relative_age_label": label,
            "relative_age_description": "modern day Norway",
            "normalized_period_label": "historic_or_modern",
        }
        assert _normalized_period_labels([row]) == ["unmapped_period_label"]
        site = {"site_id": 1, "relative_period_rows": [row]}
        refresh_sead_repository_rows([site])
        assert (
            site["relative_period_rows"][0]["normalized_period_label"]
            == "unmapped_period_label"
        )
    legacy = {"normalized_period_label": "medieval"}
    assert _normalized_period_labels([legacy]) == ["medieval"]


def test_retained_nordic_source_refresh_preserves_period_claims() -> None:
    from collections import Counter
    from hashlib import sha256
    import json
    from pathlib import Path
    import subprocess

    root = Path(__file__).resolve().parents[9]
    raw = subprocess.run(
        ["git", "show", "HEAD:data/sead/raw/nordic_sites.json"],
        cwd=root,
        check=True,
        capture_output=True,
    ).stdout
    assert (
        sha256(raw).hexdigest()
        == "d864d2636763c76c8ffe51983a9e5c6f8d517a0aae33ea640635bd911f7960a6"
    )
    sites = json.loads(raw)["rows"]
    identity = [
        (site["site_id"], row.get("relative_date_id"), row.get("relative_age_id"))
        for site in sites
        for row in site.get("relative_period_rows", [])
    ]
    refresh_sead_repository_rows(sites)
    after = [
        (site["site_id"], row.get("relative_date_id"), row.get("relative_age_id"))
        for site in sites
        for row in site.get("relative_period_rows", [])
    ]
    assert after == identity
    counts: Counter[tuple[str, str]] = Counter()
    for site in sites:
        for row in site.get("relative_period_rows", []):
            label = row.get("relative_age_label")
            if label in {
                "Medieval Norway",
                "Viking Age Russia",
                "Viking Age Germany",
                "Viking Age - Medieval Period Scandinavia",
                "Mesolithic  - Early Neolithic Scandinavia",
                "Mesolithic - Early Neolithic Germany",
            }:
                counts[(label, row["normalized_period_label"])] += 1
    assert counts == {
        ("Medieval Norway", "medieval"): 124,
        ("Viking Age Russia", "viking_age"): 69,
        ("Viking Age Germany", "viking_age"): 3,
        (
            "Viking Age - Medieval Period Scandinavia",
            "multiple_period_labels_unresolved",
        ): 257,
        (
            "Mesolithic  - Early Neolithic Scandinavia",
            "multiple_period_labels_unresolved",
        ): 161,
        (
            "Mesolithic - Early Neolithic Germany",
            "multiple_period_labels_unresolved",
        ): 16,
    }


def test_period_name_survives_legacy_partial_period_comparison() -> None:
    from bijux_pollenomics.reporting.map_document.evidence_projection.sead.partial_period_comparison import (
        compare_partial_period_sites,
    )
    from tests.unit.reporting.map_document.evidence_projection.sead.test_partial_period_comparison import (
        inputs,
    )

    cache, retained, reconciliation, boundaries = inputs()
    cache["rows"][0]["relative_period_rows"].append(
        {
            "relative_date_id": 30970,
            "relative_age_id": 444,
            "relative_age_label": "Medieval Norway",
            "relative_age_description": "Medieval period in modern day Norway",
            "normalized_period_label": "multiple_period_labels_unresolved",
        }
    )
    result = compare_partial_period_sites(cache, retained, reconciliation, boundaries)
    [site] = result["sites"]
    rows = site["refreshed"]["popup_rows"]
    labels = next(
        row["value"] for row in rows if row["label"] == "Normalized period labels"
    )
    assert labels == "quaternary, medieval"
    assert site["refreshed"]["declared_interval_bp"] == [2700000, 2700000]
    assert site["refreshed"]["interval_bp"] is None
    assert site["reconciled"]["admission"] == "contextual"


@pytest.mark.parametrize(
    ("label", "description", "expected"),
    [
        ("Bronze Age", "Assemblages that represent the Bronze Age", "bronze_age"),
        ("Bronze Age represented", "", "bronze_age"),
        ("Premodern", "", "unmapped_period_label"),
        ("Postmodern", "", "unmapped_period_label"),
        ("Modernization", "", "unmapped_period_label"),
        ("Historic", "", "historic_or_modern"),
        ("Historical", "", "historic_or_modern"),
        ("Modern", "", "historic_or_modern"),
        ("Present-day", "", "historic_or_modern"),
        ("Bronze Age – Modern", "", "multiple_period_labels_unresolved"),
    ],
)
def test_period_tokens_are_consistent_through_ingest_and_refresh(
    label: str, description: str, expected: str
) -> None:
    row = _build_relative_period_row(
        {"relative_date_id": 91, "relative_age_id": 11},
        site_id=17,
        relative_age={"label": label, "description": description},
        method={},
        uncertainty={},
        relation_identity={},
    )
    assert row["normalized_period_label"] == expected

    row["normalized_period_label"] = "stale"
    site = {"site_id": 17, "relative_period_rows": [row]}
    refresh_sead_repository_rows([site])
    refreshed = site["relative_period_rows"][0]
    assert refreshed["normalized_period_label"] == expected
    assert refreshed["relative_age_label"] == label
    assert refreshed["relative_age_description"] == description
