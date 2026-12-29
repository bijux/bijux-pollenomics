"""Historical SEAD claim epochs replay separately from strict calendar admission."""

from copy import deepcopy
import hashlib
import json

import pytest

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)
from bijux_pollenomics.collection.sources.sead.evidence.bounded_chronology import (
    build_bounded_chronology_product,
    build_native_orientation_chronology_product,
    build_source_calendar_chronology_product,
    build_source_limit_chronology_product,
    validate_bounded_chronology_product,
    validate_native_orientation_chronology_product,
    validate_source_calendar_chronology_product,
    validate_source_limit_chronology_product,
)
from bijux_pollenomics.collection.sources.sead.evidence.claims import (
    build_sead_chronology_claim_bundle_from_snapshot,
    write_sead_chronology_claim_bundle_from_snapshot,
)
from tests.unit.collection.sources.sead.evidence.test_native_rows import (
    _snapshot,
    _tables,
)


def _signed_tables():
    tables = _tables()
    tables["tbl_dendro_dates"][0].update(age_older=-100, age_younger=None)
    tables["tbl_analysis_dating_ranges"][0].update(low_value=-100, high_value=None)
    tables["tbl_relative_ages"][0].update(
        relative_age_name="CAL_-1225_AD", cal_age_younger=3174, cal_age_older=None
    )
    return tables


@pytest.mark.parametrize(
    ("policy", "digest"),
    [
        (
            "existing-v1",
            "029a35e7378f45f6da4759d4fec81baaba05015d5076500ff8561da98f797c5d",
        ),
        (
            "bounded-v2",
            "a972b20e946e255742cbf2993a944c2c5da41581b72bfa87723dc97be2d7158a",
        ),
        (
            "source-limits-v3",
            "ef6177d17ce28d8d0777d93ef9b77aebf7ea2ac7b710da7c17c3423e8a22dcdc",
        ),
        (
            "native-orientation-v4",
            "3caac733dcd910aae712a0a8389383aba2e081c3aa21ec95bc8ffb500d18bdd7",
        ),
    ],
)
def test_original_epoch_builder_retains_exact_signed_source_bytes(policy, digest):
    """Goldens were produced by the pre-change a2cfcce6 source from this fixture."""
    bundle = build_sead_chronology_claim_bundle_from_snapshot(
        _snapshot(_signed_tables()),
        chronology_policy=policy,
        historical_calendar_replay=True,
    )
    encoded = json.dumps(
        bundle,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    assert hashlib.sha256(encoded).hexdigest() == digest


@pytest.mark.parametrize(
    ("builder", "validator"),
    [
        (build_bounded_chronology_product, validate_bounded_chronology_product),
        (
            build_source_limit_chronology_product,
            validate_source_limit_chronology_product,
        ),
        (
            build_native_orientation_chronology_product,
            validate_native_orientation_chronology_product,
        ),
    ],
)
def test_original_epoch_reader_revalidates_historical_signed_year(builder, validator):
    manifest, bundle = builder(_snapshot(_signed_tables()))
    validator(manifest, bundle)
    dendro = next(x for x in bundle["claims"] if x["claim_type"] == "dendrochronology")
    assert (
        dendro["comparability_status"],
        dendro["younger_bp"],
        dendro["older_bp"],
    ) == ("comparable", 2050, 2050)


def test_source_calendar_epoch_refuses_signed_year_and_checks_its_own_schema():
    manifest, bundle = build_source_calendar_chronology_product(
        _snapshot(_signed_tables())
    )
    validate_source_calendar_chronology_product(manifest, bundle)
    for claim in bundle["claims"]:
        if claim["claim_type"] in {"dating_range", "dendrochronology"}:
            assert claim["comparability_status"] == "refused"
            assert claim["younger_bp"] is None and claim["older_bp"] is None
            assert "invalid_historical_year" in claim["reason_codes"]
    with pytest.raises(ValueError):
        validate_native_orientation_chronology_product(manifest, bundle)
    altered = deepcopy(bundle)
    altered["chronology_policy"] = "native-orientation-v4"
    with pytest.raises(ValueError):
        validate_source_calendar_chronology_product(manifest, altered)


def test_current_default_writer_refuses_legacy_signed_claim_without_output(tmp_path):
    snapshot = _snapshot(_signed_tables())
    destination = tmp_path / "claims.json"
    with pytest.raises(ValueError, match="differing source calendar claim"):
        write_sead_chronology_claim_bundle_from_snapshot(snapshot, destination)
    assert not destination.exists()


def test_current_default_accepts_previously_unresolved_partial_signed_label():
    tables = _tables()
    tables["tbl_relative_ages"][0].update(
        relative_age_name="CAL_-550_AD", cal_age_younger=1400, cal_age_older=None
    )
    bundle = build_sead_chronology_claim_bundle_from_snapshot(_snapshot(tables))
    relative = next(x for x in bundle["claims"] if x["claim_type"] == "relative_period")
    assert relative["comparability_status"] == "context_only"
    assert relative["source_age_value"]["relative_age_label"] == "CAL_-550_AD"


def test_current_refresh_refuses_cached_signed_era_but_keeps_ordinary_period():
    rows = [
        {
            "relative_period_rows": [
                {
                    "relative_age_label": "CAL_-550_AD",
                    "time_start_bp": 2500,
                    "time_end_bp": 2500,
                },
                {
                    "relative_age_label": "Medieval",
                    "time_start_bp": 400,
                    "time_end_bp": 600,
                },
            ]
        }
    ]
    refresh_sead_repository_rows(rows)
    signed, ordinary = rows[0]["relative_period_rows"]
    assert signed["relative_age_label"] == "CAL_-550_AD"
    assert (
        signed["time_start_bp"],
        signed["time_end_bp"],
        signed["interval_source"],
    ) == (None, None, "unresolved")
    assert (ordinary["time_start_bp"], ordinary["time_end_bp"]) == (400, 600)
    assert (rows[0]["contextual_time_start_bp"], rows[0]["contextual_time_end_bp"]) == (
        400,
        600,
    )
