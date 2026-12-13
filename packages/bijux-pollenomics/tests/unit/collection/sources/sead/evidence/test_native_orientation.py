"""Native calendar direction is separate from canonical BP interval order."""

from copy import deepcopy

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.bounded_chronology import (
    build_native_orientation_chronology_product,
    validate_native_orientation_chronology_product,
)
from bijux_pollenomics.collection.sources.sead.evidence.claims import (
    build_sead_chronology_claim_bundle_from_snapshot,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_policy import (
    native_interval_orientation,
)
from tests.unit.collection.sources.sead.evidence.test_native_rows import (
    _claims,
    _snapshot,
    _tables,
)


@pytest.mark.parametrize(
    "kind,age_type,start,end,expected",
    [
        ("dating_range", "AD", 1801, 1805, "older_to_younger"),
        ("dating_range", "AD", 1805, 1801, "younger_to_older"),
        ("dating_range", "BCE", 1801, 1805, "younger_to_older"),
        ("dating_range", "cal BP", 1801, 1805, "younger_to_older"),
        ("dating_range", "cal BP", 1801, 1801, "point"),
        ("dating_range", "AD", 1801, None, "point"),
        ("dating_range", "AD", 0, 1, "unavailable"),
        ("dating_range", "unknown", 1, 2, "unavailable"),
        ("relative_period", "AD", 1, 2, "unavailable"),
        ("dendrochronology", "AD", 1801, 1805, "older_to_younger"),
    ],
)
def test_native_direction_uses_age_system_and_unsorted_source_pair(
    kind: str, age_type: str, start: object, end: object, expected: str
) -> None:
    fields = (
        ("age_younger", "age_older")
        if kind == "dendrochronology"
        else ("low_value", "high_value")
    )
    row = {
        "age_type": age_type,
        fields[0]: start,
        fields[1]: end,
        "time_start_bp": 145,
        "time_end_bp": 149,
    }
    assert native_interval_orientation(kind, row) == expected


@pytest.mark.parametrize("label", ["From", "From ca.", "To", ">"])
def test_qualified_single_native_endpoint_has_no_closed_orientation(label: str) -> None:
    row = {
        "age_type": "AD",
        "low_value": 1801,
        "high_value": None,
        "uncertainty_label": label,
    }
    assert native_interval_orientation("dating_range", row) == "unavailable"


def test_new_orientation_epoch_is_distinct_and_semantically_revalidated() -> None:
    import hashlib
    import json

    tables = _tables()
    tables["tbl_analysis_dating_ranges"][0].update(low_value=1801, high_value=1805)
    snapshot = _snapshot(tables)
    old = build_sead_chronology_claim_bundle_from_snapshot(
        snapshot, chronology_policy="source-limits-v3"
    )
    manifest, new = build_native_orientation_chronology_product(snapshot)
    old_claim = next(row for row in _claims(old) if row["claim_type"] == "dating_range")
    new_claim = next(row for row in _claims(new) if row["claim_type"] == "dating_range")
    assert old_claim["original_interval_orientation"] == "younger_to_older"
    assert new_claim["original_interval_orientation"] == "older_to_younger"
    assert (new_claim["younger_bp"], new_claim["older_bp"]) == (145, 149)
    assert new["schema_version"] == "sead-chronology-claim-bundle.v4"
    assert manifest["chronology_policy"] == "native-orientation-v4"
    validate_native_orientation_chronology_product(manifest, new)
    altered = deepcopy(new)
    next(row for row in _claims(altered) if row["claim_type"] == "dating_range")[
        "original_interval_orientation"
    ] = "younger_to_older"
    rehashed = deepcopy(manifest)
    rehashed["claim_bundle_sha256"] = hashlib.sha256(
        json.dumps(
            altered,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()
    with pytest.raises(ValueError, match="source-age policy"):
        validate_native_orientation_chronology_product(rehashed, altered)


def test_retained_orientation_overlay_is_versioned_bound_and_nonmutating() -> None:
    import hashlib
    import json

    from bijux_pollenomics.collection.sources.sead.evidence.native_orientation import (
        apply_native_orientation_overlay,
        build_native_orientation_overlay,
    )

    tables = _tables()
    tables["tbl_analysis_dating_ranges"][0].update(low_value=1801, high_value=1805)
    retained = build_sead_chronology_claim_bundle_from_snapshot(_snapshot(tables))
    source = json.dumps(retained, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(source).hexdigest()
    overlay = build_native_orientation_overlay(source, expected_sha256=digest)
    view = apply_native_orientation_overlay(source, overlay, expected_sha256=digest)
    assert view["schema_version"] == "sead-native-orientation-view.v1"
    assert view["source_bundle_sha256"] == digest
    old = next(row for row in _claims(retained) if row["claim_type"] == "dating_range")
    new = next(row for row in _claims(view) if row["claim_type"] == "dating_range")
    assert old["original_interval_orientation"] == "younger_to_older"
    assert new["original_interval_orientation"] == "older_to_younger"
    assert (new["younger_bp"], new["older_bp"]) == (old["younger_bp"], old["older_bp"])
    assert json.loads(source) == retained
    changed = deepcopy(overlay)
    changed["changes"][0]["native"] = "point"
    with pytest.raises(ValueError, match="overlay differs"):
        apply_native_orientation_overlay(source, changed, expected_sha256=digest)
    with pytest.raises(ValueError, match="expected digest"):
        build_native_orientation_overlay(source + b" ", expected_sha256=digest)
    corrupt = deepcopy(retained)
    corrupt["claims"].append(deepcopy(corrupt["claims"][0]))
    corrupt["claim_count"] += 1
    duplicate = json.dumps(corrupt).encode()
    with pytest.raises(ValueError, match="identity"):
        build_native_orientation_overlay(
            duplicate, expected_sha256=hashlib.sha256(duplicate).hexdigest()
        )


@pytest.mark.parametrize("field", ["claim_type", "original_interval_orientation"])
def test_orientation_overlay_refuses_malformed_rehashed_metadata(field: str) -> None:
    import hashlib
    import json

    from bijux_pollenomics.collection.sources.sead.evidence.native_orientation import (
        build_native_orientation_overlay,
    )

    retained = build_sead_chronology_claim_bundle_from_snapshot(_snapshot(_tables()))
    retained["claims"][0][field] = []
    source = json.dumps(retained).encode()
    with pytest.raises(ValueError, match="source or orientation"):
        build_native_orientation_overlay(
            source, expected_sha256=hashlib.sha256(source).hexdigest()
        )


@pytest.mark.parametrize("label", ["From ca.", "To"])
def test_old_policy_epochs_replay_legacy_dendro_while_v4_withholds(label: str) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence.bounded_chronology import (
        build_bounded_chronology_product,
        build_source_limit_chronology_product,
        validate_bounded_chronology_product,
        validate_source_limit_chronology_product,
    )

    tables = _tables()
    tables["tbl_dating_uncertainty"] = [
        {"dating_uncertainty_id": 2, "uncertainty": label, "description": "source"}
    ]
    tables["tbl_dendro_dates"][0]["dating_uncertainty_id"] = 2
    snapshot = _snapshot(tables)
    v1 = build_sead_chronology_claim_bundle_from_snapshot(snapshot)
    v2_manifest, v2 = build_bounded_chronology_product(snapshot)
    v3_manifest, v3 = build_source_limit_chronology_product(snapshot)
    v4_manifest, v4 = build_native_orientation_chronology_product(snapshot)
    for version, bundle in (("v1", v1), ("v2", v2), ("v3", v3)):
        claim = next(
            row for row in _claims(bundle) if row["claim_type"] == "dendrochronology"
        )
        assert claim["schema_version"] == f"sead-chronology-claim.{version}"
        assert claim["comparability_status"] == "comparable"
        assert (claim["younger_bp"], claim["older_bp"]) == (105, 105)
    validate_bounded_chronology_product(v2_manifest, v2)
    validate_source_limit_chronology_product(v3_manifest, v3)
    validate_native_orientation_chronology_product(v4_manifest, v4)
    revised = next(
        row for row in _claims(v4) if row["claim_type"] == "dendrochronology"
    )
    assert revised["comparability_status"] == "context_only"
    assert revised["younger_bp"] is None and revised["older_bp"] is None
