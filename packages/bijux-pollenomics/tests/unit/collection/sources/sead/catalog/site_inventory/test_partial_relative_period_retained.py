"""Qualify the retained partial-period witness without rewriting products."""

from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.temporal import (
    RELATIVE_AGE_BOUND_FIELDS,
    relative_age_bounds_status,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_claims import (
    normalize_sead_chronology_claims,
)
from bijux_pollenomics.core.repository import repository_data_root


def test_retained_partial_periods_keep_site_and_claim_ownership() -> None:
    root = repository_data_root(__file__) / "sead/raw"
    source = root / (
        "acquisitions/sead-live-d1fd2058913372eda1c12e526e0eb7c8a6cec415e9f9e9b5b92b8896597b35ac/payloads"
    )
    pins = {
        "tbl_relative_ages": "c5346bc1b091d2a738458e5df6d131a52306e55749034a673b6d1ecc4a6bf327",
        "tbl_relative_dates": "d0f404fee3b0e125c1b7584a901ce4be74d2f4137dc4ac1ec8a3baff29d857eb",
        "tbl_analysis_entities": "511208fed7e47db0eb166f56857092ab3a47390a03c743f32bce4ec6101705a5",
        "tbl_physical_samples": "591d9daa71af52f5772d50d888601ccef95db1a1e4ad87a82d922c85c15fe818",
        "tbl_sample_groups": "aa7e68c8aaafb2b7499f6b163a4abeba4e5dffccd411a8158fad283b4fb15065",
    }
    tables = {}
    for name, expected in pins.items():
        raw = (source / f"{name}.json").read_bytes()
        assert sha256(raw).hexdigest() == expected
        tables[name] = json.loads(raw)["rows"]
    raw = (root / "nordic_sites.json").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "d864d2636763c76c8ffe51983a9e5c6f8d517a0aae33ea640635bd911f7960a6"
    )
    original = json.loads(raw)["rows"]

    def index(name: str, field: str) -> dict[int, dict[str, object]]:
        rows = tables[name]
        result = {row[field]: row for row in rows}
        assert len(result) == len(rows)
        return result

    dates = index("tbl_relative_dates", "relative_date_id")
    ages = index("tbl_relative_ages", "relative_age_id")
    entities = index("tbl_analysis_entities", "analysis_entity_id")
    samples = index("tbl_physical_samples", "physical_sample_id")
    groups = index("tbl_sample_groups", "sample_group_id")
    assert (ages[390]["cal_age_younger"], ages[390]["cal_age_older"]) == (None, 2700000)
    assert (ages[452]["cal_age_younger"], ages[452]["cal_age_older"]) == (None, 450)
    assert Counter(
        row["relative_age_id"]
        for row in dates.values()
        if row["relative_age_id"] in {390, 452}
    ) == {390: 173, 452: 141}

    baseline = deepcopy(original)
    revised = deepcopy(original)
    refresh_sead_repository_rows(baseline)
    joined: Counter[int] = Counter()
    for site in revised:
        for period in site.get("relative_period_rows", []):
            date = dates.get(period["relative_date_id"])
            age = ages.get(date["relative_age_id"]) if date else None
            if not age or age["relative_age_id"] not in {390, 452}:
                continue
            entity = entities[date["analysis_entity_id"]]
            sample = samples[entity["physical_sample_id"]]
            group = groups[sample["sample_group_id"]]
            assert group["site_id"] == site["site_id"]
            assert age["relative_age_name"].strip() == period["relative_age_label"]
            bounds = {
                field: age[field] for field in RELATIVE_AGE_BOUND_FIELDS if field in age
            }
            period["source_age_bounds"] = bounds
            period["source_age_bounds_status"] = relative_age_bounds_status(bounds)
            joined[age["relative_age_id"]] += 1
    assert joined == {390: 173, 452: 141}
    refresh_sead_repository_rows(revised)
    changed = missing = 0
    for before, after in zip(baseline, revised, strict=True):
        previous = (before["time_start_bp"], before["time_end_bp"])
        current = (after["time_start_bp"], after["time_end_bp"])
        changed += previous != current
        missing += all(value is not None for value in previous) and all(
            value is None for value in current
        )
    assert (changed, missing) == (31, 11)
    before = next(row for row in baseline if row["site_id"] == 3450)
    after = next(row for row in revised if row["site_id"] == 3450)
    old_claim = next(
        row
        for row in normalize_sead_chronology_claims(
            [before], provenance_record_id="fixture", build_id="fixture"
        )
        if row["source_record_id"] == "30064"
    )
    new_claim = next(
        row
        for row in normalize_sead_chronology_claims(
            [after], provenance_record_id="fixture", build_id="fixture"
        )
        if row["source_record_id"] == "30064"
    )
    assert old_claim["chronology_claim_id"] == new_claim["chronology_claim_id"]
    assert new_claim["comparability_status"] == "context_only"
    assert (
        new_claim["source_age_value"]["time_start_bp"],
        new_claim["source_age_value"]["time_end_bp"],
    ) == (None, None)
