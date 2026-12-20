"""Check whole-product native ownership and refusal policy after rehashing."""

from collections import Counter
from copy import deepcopy
import hashlib
import json
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.bounded_chronology import (
    build_bounded_chronology_product,
    build_native_orientation_chronology_product,
    build_source_limit_chronology_product,
    validate_bounded_chronology_product,
    validate_native_orientation_chronology_product,
    validate_source_limit_chronology_product,
)
from bijux_pollenomics.collection.sources.sead.evidence.claims import (
    build_sead_chronology_claim_bundle_from_snapshot,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_claims import (
    CHRONOLOGY_CLAIM_SPECS,
    sead_source_relation_path,
)
from tests.unit.collection.sources.sead.evidence.test_native_rows import (
    _snapshot,
    _tables,
)


def _rehash(manifest: dict[str, Any], bundle: dict[str, Any]) -> None:
    manifest["claim_count"] = bundle["claim_count"]
    manifest["claim_bundle_sha256"] = hashlib.sha256(
        json.dumps(
            bundle,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def _native_product() -> tuple[dict[str, Any], dict[str, Any]]:
    snapshot = _snapshot(_tables())
    manifest, _ = build_bounded_chronology_product(snapshot)
    bundle = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="bounded-v2", include_native_source_rows=True
    )
    _rehash(manifest, bundle)
    return manifest, bundle


def test_native_source_keys_cannot_be_reused_under_another_site() -> None:
    manifest, raw_bundle = build_bounded_chronology_product(_snapshot(_tables()))
    bundle = cast(dict[str, Any], raw_bundle)
    row = deepcopy(
        next(item for item in bundle["claims"] if item["claim_type"] == "dating_range")
    )
    row["site_uuid"] = "site-two"
    row["source_site_id"] = "2"
    row["chronology_claim_id"] = f"sead:site-two:dating_range:{row['source_record_id']}"
    row["source_relation_path"] = sead_source_relation_path(
        site_id="2",
        source_table=row["source_table"],
        source_key="analysis_dating_range_id",
        source_record_id=row["source_record_id"],
        source_row=row["source_age_value"],
    )
    bundle["claims"].append(row)
    bundle["claim_count"] += 1
    for target, field in (
        ("country_counts", "country_code"),
        ("claim_type_counts", "claim_type"),
        ("comparability_counts", "comparability_status"),
        ("chronology_eligibility_counts", "chronology_eligibility"),
    ):
        bundle[target] = dict(Counter(item[field] for item in bundle["claims"]))
    bundle["refusal_reason_counts"] = dict(
        Counter(code for item in bundle["claims"] for code in item["reason_codes"])
    )
    _rehash(manifest, bundle)
    with pytest.raises(ValueError, match="native.*duplicat"):
        validate_bounded_chronology_product(manifest, bundle)


@pytest.mark.parametrize(
    "field,value",
    [
        ("propagation_status", "eligible"),
        ("selection_policy", {"rule_version": "other", "posture": "selected"}),
    ],
)
def test_bundle_policy_cannot_contradict_its_refused_unselected_rows(
    field: str, value: object
) -> None:
    manifest, bundle = build_bounded_chronology_product(_snapshot(_tables()))
    bundle[field] = value
    _rehash(manifest, bundle)
    with pytest.raises(ValueError, match="policy|propagation"):
        validate_bounded_chronology_product(manifest, bundle)


@pytest.mark.parametrize(
    "field,value", [("analysis_dating_range_id", 99), ("low_value", 1700)]
)
def test_optional_native_row_must_match_source_owned_projection(
    field: str, value: object
) -> None:
    manifest, bundle = _native_product()
    row = next(
        item for item in bundle["claims"] if item["claim_type"] == "dating_range"
    )
    row["source_native_row"][field] = value
    _rehash(manifest, bundle)
    with pytest.raises(ValueError, match="native"):
        validate_bounded_chronology_product(manifest, bundle)


def test_native_year_rounding_keeps_the_raw_value_and_unknown_fields() -> None:
    tables = _tables()
    native = tables["tbl_analysis_dating_ranges"][0]
    native["low_value"] = 1800.4
    snapshot = _snapshot(tables)
    manifest, _ = build_bounded_chronology_product(snapshot)
    bundle = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="bounded-v2", include_native_source_rows=True
    )
    _rehash(manifest, bundle)
    rows = cast(list[dict[str, Any]], bundle["claims"])
    row = next(item for item in rows if item["claim_type"] == "dating_range")
    assert row["source_native_row"]["low_value"] == 1800.4
    assert row["source_age_value"]["low_value"] == 1800
    before = deepcopy(bundle)
    validate_bounded_chronology_product(manifest, bundle)
    assert bundle == before
    assert row["source_native_row"]["future_field"] == native["future_field"]


def test_equal_native_numbers_in_different_tables_remain_distinct() -> None:
    tables = _tables()
    for _, _, key, table in CHRONOLOGY_CLAIM_SPECS:
        tables[table][0][key] = 11
    manifest, raw_bundle = build_bounded_chronology_product(_snapshot(tables))
    bundle = cast(dict[str, Any], raw_bundle)
    before = deepcopy(bundle)
    validate_bounded_chronology_product(manifest, bundle)
    assert bundle == before
    assert len(bundle["claims"]) == len(CHRONOLOGY_CLAIM_SPECS)


def test_equal_dates_from_distinct_native_rows_remain_distinct() -> None:
    tables = _tables()
    original = tables["tbl_analysis_dating_ranges"][0]
    tables["tbl_analysis_dating_ranges"].append(
        {**original, "analysis_dating_range_id": 901}
    )
    manifest, bundle = build_bounded_chronology_product(_snapshot(tables))
    validate_bounded_chronology_product(manifest, bundle)
    rows = cast(list[dict[str, Any]], bundle["claims"])
    dates = [row for row in rows if row["claim_type"] == "dating_range"]
    assert len(dates) == 2
    assert dates[0]["source_record_id"] != dates[1]["source_record_id"]
    assert (dates[0]["younger_bp"], dates[0]["older_bp"]) == (
        dates[1]["younger_bp"],
        dates[1]["older_bp"],
    )


@pytest.mark.parametrize(
    "policy,builder,validator",
    [
        (
            "bounded-v2",
            build_bounded_chronology_product,
            validate_bounded_chronology_product,
        ),
        (
            "source-limits-v3",
            build_source_limit_chronology_product,
            validate_source_limit_chronology_product,
        ),
        (
            "native-orientation-v4",
            build_native_orientation_chronology_product,
            validate_native_orientation_chronology_product,
        ),
    ],
)
def test_native_rows_are_supported_in_each_chronology_epoch(
    policy: str, builder: Any, validator: Any
) -> None:
    snapshot = _snapshot(_tables())
    manifest, _ = builder(snapshot)
    bundle = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy=policy, include_native_source_rows=True
    )
    _rehash(manifest, bundle)
    before = deepcopy(bundle)
    validator(manifest, bundle)
    assert bundle == before


@pytest.mark.parametrize(
    "policy,builder,validator",
    [
        (
            "bounded-v2",
            build_bounded_chronology_product,
            validate_bounded_chronology_product,
        ),
        (
            "source-limits-v3",
            build_source_limit_chronology_product,
            validate_source_limit_chronology_product,
        ),
        (
            "native-orientation-v4",
            build_native_orientation_chronology_product,
            validate_native_orientation_chronology_product,
        ),
    ],
)
def test_dating_range_entity_is_joined_from_analysis_value(
    policy: str, builder: Any, validator: Any
) -> None:
    tables = _tables()
    del tables["tbl_analysis_dating_ranges"][0]["analysis_entity_id"]
    snapshot = _snapshot(tables)
    manifest, _ = builder(snapshot)
    bundle = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy=policy, include_native_source_rows=True
    )
    _rehash(manifest, bundle)
    row = next(
        item
        for item in cast(list[dict[str, Any]], bundle["claims"])
        if item["claim_type"] == "dating_range"
    )
    assert row["analysis_entity_id"] == 4
    assert "analysis_entity_id" not in row["source_native_row"]
    validator(manifest, bundle)


@pytest.mark.parametrize(
    "policy", ["bounded-v2", "source-limits-v3", "native-orientation-v4"]
)
def test_string_source_key_is_supported_only_without_optional_native_row(
    policy: str,
) -> None:
    tables = _tables()
    tables["tbl_analysis_dating_ranges"][0]["analysis_dating_range_id"] = "11"
    snapshot = _snapshot(tables)
    bundle = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy=policy
    )
    assert bundle["claim_count"] == 5
    with pytest.raises(ValueError, match="native primary key is invalid"):
        build_sead_chronology_claim_bundle_from_snapshot(
            snapshot, chronology_policy=policy, include_native_source_rows=True
        )


@pytest.mark.parametrize(
    "kind,field,value",
    [
        ("dating_range", "analysis_value_id", 99),
        ("relative_period", "relative_age_id", 99),
        ("analysis_entity_age", "age_older", 1700),
        ("geochronology", "error_older", 5),
        ("dendrochronology", "age_older", 1700),
    ],
)
def test_native_owned_fields_are_checked_for_each_claim_kind(
    kind: str, field: str, value: object
) -> None:
    manifest, bundle = _native_product()
    row = next(item for item in bundle["claims"] if item["claim_type"] == kind)
    row["source_native_row"][field] = value
    _rehash(manifest, bundle)
    with pytest.raises(ValueError, match="native"):
        validate_bounded_chronology_product(manifest, bundle)
