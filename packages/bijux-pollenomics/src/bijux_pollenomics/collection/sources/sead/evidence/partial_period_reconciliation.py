"""Build an opt-in SEAD partial-period reconciliation from admitted source bytes."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.refresh import (
    refresh_sead_repository_rows,
)
from bijux_pollenomics.collection.sources.sead.catalog.site_inventory.temporal import (
    RELATIVE_AGE_BOUND_FIELDS,
    relative_age_bounds_status,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_policy import (
    source_interval_orientation,
)
from bijux_pollenomics.core.filesystem import read_regular_file


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("SEAD reconciliation JSON has duplicate members")
        result[key] = value
    return result


def _nonfinite(value: str) -> None:
    raise ValueError(f"SEAD reconciliation JSON has nonfinite value: {value}")


def _finite_float(value: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("SEAD reconciliation JSON has nonfinite value")
    return result


def _same(left: object, right: object) -> bool:
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False
    )


def _reference(row: Mapping[str, Any], key: str) -> int:
    value = row.get(key)
    if type(value) is not int or value <= 0:
        raise ValueError(f"SEAD reconciliation {key} reference is invalid")
    return value


def _object(content: bytes) -> dict[str, Any]:
    try:
        value = json.loads(
            content,
            object_pairs_hook=_unique,
            parse_constant=_nonfinite,
            parse_float=_finite_float,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("SEAD reconciliation JSON is invalid") from error
    if not isinstance(value, dict):
        raise ValueError("SEAD reconciliation JSON root is invalid")
    return value


def _read_pinned(path: Path, expected: str, limit: int) -> bytes:
    if (
        not isinstance(expected, str)
        or len(expected) != 64
        or any(char not in "0123456789abcdef" for char in expected)
    ):
        raise ValueError("SEAD reconciliation digest is invalid")
    content = read_regular_file(path, max_bytes=limit)
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError("SEAD reconciliation input differs from its pin")
    return content


def _index(rows: object, key: str) -> dict[int, dict[str, Any]]:
    if not isinstance(rows, list):
        raise ValueError("SEAD reconciliation rows are invalid")
    result: dict[int, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict) or type(row.get(key)) is not int or row[key] <= 0:
            raise ValueError(f"SEAD reconciliation {key} is invalid")
        if row[key] in result:
            raise ValueError(f"SEAD reconciliation {key} is duplicated")
        result[row[key]] = row
    return result


def _reconcile(
    cache: dict[str, Any],
    claims: dict[str, Any],
    sites: dict[str, Any],
    tables: Mapping[str, list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Compare source-owned records and return only derived claim/site changes."""
    admitted_sites = _index(tables["tbl_sites"], "site_id")
    ages = _index(tables["tbl_relative_ages"], "relative_age_id")
    dates = _index(tables["tbl_relative_dates"], "relative_date_id")
    entities = _index(tables["tbl_analysis_entities"], "analysis_entity_id")
    samples = _index(tables["tbl_physical_samples"], "physical_sample_id")
    groups = _index(tables["tbl_sample_groups"], "sample_group_id")
    expected: set[int] = set()
    for key, date in dates.items():
        age = ages.get(_reference(date, "relative_age_id"))
        if age is None:
            raise ValueError("SEAD relative date has no admitted age")
        bounds = {key: age[key] for key in RELATIVE_AGE_BOUND_FIELDS if key in age}
        if relative_age_bounds_status(bounds) == "calendar_partial":
            expected.add(key)

    original = cache.get("rows")
    if (
        cache.get("source") != "SEAD"
        or not isinstance(original, list)
        or type(cache.get("row_count")) is not int
        or cache["row_count"] != len(original)
    ):
        raise ValueError("SEAD reconciliation cache inventory differs")
    _index(original, "site_id")
    features = sites.get("features")
    if sites.get("type") != "FeatureCollection" or not isinstance(features, list):
        raise ValueError("SEAD reconciliation site feature collection is invalid")
    normalized: dict[int, dict[str, Any]] = {}
    for feature in features:
        if not isinstance(feature, dict) or not isinstance(
            feature.get("properties"), dict
        ):
            raise ValueError("SEAD reconciliation site feature is invalid")
        properties = feature["properties"]
        value = properties.get("record_id")
        if not isinstance(value, str) or not value.isascii() or not value.isdecimal():
            raise ValueError("SEAD reconciliation site identity is invalid")
        key = int(value)
        if key <= 0 or key in normalized:
            raise ValueError("SEAD reconciliation site identity is duplicated")
        normalized[key] = properties

    rows = claims.get("claims")
    if (
        not isinstance(rows, list)
        or type(claims.get("claim_count")) is not int
        or claims.get("claim_count") != len(rows)
    ):
        raise ValueError("SEAD reconciliation claim count differs")
    indexed_claims: dict[int, dict[str, Any]] = {}
    claim_ids: set[str] = set()
    for claim in rows:
        if not isinstance(claim, dict):
            raise ValueError("SEAD reconciliation claim is invalid")
        claim_id = claim.get("chronology_claim_id")
        if not isinstance(claim_id, str) or not claim_id or claim_id in claim_ids:
            raise ValueError(
                "SEAD reconciliation claim identity is duplicated or invalid"
            )
        claim_ids.add(claim_id)
        if claim.get("claim_type") != "relative_period":
            continue
        record = claim.get("source_record_id")
        if (
            not isinstance(record, str)
            or not record.isascii()
            or not record.isdecimal()
        ):
            raise ValueError("SEAD reconciliation claim identity is invalid")
        key = int(record)
        if key <= 0 or str(key) != record or key in indexed_claims:
            raise ValueError("SEAD reconciliation claim identity is duplicated")
        indexed_claims[key] = claim
    if not isinstance(original, list):
        raise ValueError("SEAD reconciliation cache rows are invalid")
    baseline = deepcopy(original)
    revised = deepcopy(original)
    refresh_sead_repository_rows(baseline, legacy_historical_years=True)
    seen: set[int] = set()
    owners: dict[int, int] = {}
    for site in revised:
        periods = site.get("relative_period_rows")
        if not isinstance(periods, list) or any(
            not isinstance(item, dict) for item in periods
        ):
            raise ValueError("SEAD reconciliation relative rows are invalid")
        for row in periods:
            key = row.get("relative_date_id")
            if type(key) is not int or key <= 0:
                raise ValueError("SEAD reconciliation cached date identity is invalid")
            if key not in expected:
                continue
            if key in seen:
                raise ValueError("SEAD reconciliation cached date is duplicated")
            seen.add(key)
            date = dates[key]
            age = ages[date["relative_age_id"]]
            entity = entities.get(_reference(date, "analysis_entity_id"))
            sample = (
                samples.get(_reference(entity, "physical_sample_id"))
                if entity
                else None
            )
            group = (
                groups.get(_reference(sample, "sample_group_id")) if sample else None
            )
            claim = indexed_claims.get(key)
            if not entity or not sample or not group or not claim:
                raise ValueError("SEAD reconciliation source relation is missing")
            source = claim.get("source_age_value")
            label = age.get("relative_age_name")
            site_id = site["site_id"]
            admitted_site = admitted_sites.get(site_id)
            if (
                admitted_site is None
                or admitted_site.get("site_uuid") != site.get("site_uuid")
                or not isinstance(source, dict)
                or not isinstance(label, str)
                or any(
                    type(row.get(k)) not in (int, type(None))
                    for k in ("time_start_bp", "time_end_bp")
                )
                or "source_age_bounds" in row
                or "source_age_bounds_status" in row
                or not isinstance(site.get("site_uuid"), str)
                or not site.get("site_uuid")
                or claim.get("comparability_status") != "context_only"
                or claim.get("chronology_eligibility") != "refused"
                or claim.get("original_interval_orientation")
                != source_interval_orientation(source)
                or row.get("site_id") != site_id
                or group.get("site_id") != site_id
                or row.get("relative_age_label") != label.strip()
                or claim.get("source_family") != "sead"
                or claim.get("source_table") != "tbl_relative_dates"
                or claim.get("source_native_record_id") != str(key)
                or claim.get("chronology_claim_id")
                != f"sead:{site.get('site_uuid')}:relative_period:{key}"
                or claim.get("subject_type") != "analysis_entity"
                or claim.get("subject_id") != str(date.get("analysis_entity_id"))
                or not _same(
                    claim.get("analysis_entity_id"), date.get("analysis_entity_id")
                )
                or not _same(
                    claim.get("physical_sample_id"), entity.get("physical_sample_id")
                )
                or not _same(
                    claim.get("sample_group_id"), sample.get("sample_group_id")
                )
                or claim.get("source_site_id") != str(site_id)
                or claim.get("site_uuid") != site.get("site_uuid")
                or source.get("relative_age_id") != date.get("relative_age_id")
                or source.get("analysis_entity_id") != date.get("analysis_entity_id")
                or source.get("physical_sample_id") != entity.get("physical_sample_id")
                or source.get("sample_group_id") != sample.get("sample_group_id")
                or any(
                    k not in source or k not in row or not _same(source[k], row[k])
                    for k in (
                        "site_id",
                        "relative_date_id",
                        "relative_age_label",
                        "time_start_bp",
                        "time_end_bp",
                        "interval_source",
                    )
                )
            ):
                raise ValueError("SEAD reconciliation source ownership differs")
            target = normalized.get(site_id)
            if (
                target is None
                or target.get("site_uuid") != site.get("site_uuid")
                or any(
                    k not in target or k not in site or not _same(target[k], site[k])
                    for k in ("time_start_bp", "time_end_bp")
                )
            ):
                raise ValueError("SEAD reconciliation retained site differs")
            bounds = {
                field: deepcopy(age[field])
                for field in RELATIVE_AGE_BOUND_FIELDS
                if field in age
            }
            row["source_age_bounds"] = bounds
            row["source_age_bounds_status"] = relative_age_bounds_status(bounds)
            owners[key] = site_id
    if seen != expected:
        raise ValueError("SEAD reconciliation partial date roster differs")
    refresh_sead_repository_rows(revised, legacy_historical_years=True)
    changes: list[dict[str, Any]] = []
    site_changes: list[dict[str, Any]] = []
    for before, after in zip(baseline, revised, strict=True):
        site_id = after["site_id"]
        for row in after["relative_period_rows"]:
            key = row["relative_date_id"]
            if key not in owners:
                continue
            claim = indexed_claims[key]
            old_age = claim["source_age_value"]
            changes.append(
                {
                    "chronology_claim_id": claim["chronology_claim_id"],
                    "relative_date_id": key,
                    "source_site_id": site_id,
                    "relative_age_id": dates[key]["relative_age_id"],
                    "source_age_bounds": deepcopy(row["source_age_bounds"]),
                    "previous_interval_orientation": claim[
                        "original_interval_orientation"
                    ],
                    "previous": {
                        k: old_age.get(k)
                        for k in ("time_start_bp", "time_end_bp", "interval_source")
                    },
                    "revised": {
                        k: row.get(k)
                        for k in ("time_start_bp", "time_end_bp", "interval_source")
                    },
                    "original_interval_orientation": source_interval_orientation(row),
                }
            )
        old_interval = [before.get("time_start_bp"), before.get("time_end_bp")]
        new_interval = [after.get("time_start_bp"), after.get("time_end_bp")]
        if old_interval != new_interval:
            if site_id not in owners.values():
                raise ValueError("SEAD reconciliation changed an unrelated site")
            target = normalized[site_id]
            site_changes.append(
                {
                    "site_id": site_id,
                    "site_uuid": target["site_uuid"],
                    "previous": [
                        target.get("time_start_bp"),
                        target.get("time_end_bp"),
                    ],
                    "refreshed_baseline": old_interval,
                    "revised": new_interval,
                }
            )
    if len(changes) != len(expected):
        raise ValueError("SEAD reconciliation emitted date roster differs")
    return sorted(changes, key=lambda row: row["relative_date_id"]), sorted(
        site_changes, key=lambda row: row["site_id"]
    )


def build_partial_period_reconciliation(
    data_root: Path,
    historical_country_authority_root: Path,
    *,
    lineage_sha256: str,
    cache_sha256: str,
) -> dict[str, Any]:
    """Return an in-memory reconciliation; no historic output is rewritten.

    Cache and lineage pins identify the caller-selected bytes. They do not prove
    that the legacy cache was produced by this acquisition. Publishing a derived
    view requires independent code/rights custody and consumer validation.
    """
    from bijux_pollenomics.collection.sources.sead.acquisition.governed import (
        validate_governed_sead_admission,
    )
    from bijux_pollenomics.evidence.sources.sead import (
        SEAD_GOVERNED_ADMISSION_SHA256,
        SEAD_GOVERNED_COUNTRY_AUTHORITY_DIGEST,
        SEAD_GOVERNED_COUNTRY_AUTHORITY_ID,
        SEAD_GOVERNED_EVIDENCE_RUN_ID,
    )

    root = Path(data_root).absolute()
    authority = Path(historical_country_authority_root).absolute()
    snapshot = validate_governed_sead_admission(
        root / "sead/raw/acquisitions" / SEAD_GOVERNED_EVIDENCE_RUN_ID,
        data_root=root,
        historical_country_authority_root=authority,
    )
    lineage = _object(
        _read_pinned(
            root / "sead/normalized/source_lineage.json",
            lineage_sha256,
            8 * 1024 * 1024,
        )
    )
    cache = _object(
        _read_pinned(
            root / "sead/raw/nordic_sites.json", cache_sha256, 128 * 1024 * 1024
        )
    )
    surfaces = lineage.get("normalized_surface_sha256")
    if (
        not isinstance(surfaces, dict)
        or lineage.get("schema_version") != "sead-normalized-surface-lineage.v1"
    ):
        raise ValueError("SEAD reconciliation lineage schema differs")
    for field, admitted in (
        ("source_run_id", "run_id"),
        ("build_id", "build_id"),
        ("acquisition_manifest_sha256", "acquisition_manifest_sha256"),
        ("parent_admission_sha256", "parent_admission_sha256"),
        ("acquisition_bundle_sha256", "acquisition_bundle_sha256"),
    ):
        if lineage.get(field) != snapshot.admission.get(admitted):
            raise ValueError("SEAD reconciliation lineage identity differs")
    claim_sha = surfaces.get("normalized/chronology_claims.json")
    site_sha = surfaces.get("normalized/nordic_environmental_sites.geojson")
    if not isinstance(claim_sha, str) or not isinstance(site_sha, str):
        raise ValueError("SEAD reconciliation lineage source pins differ")
    claim_bytes = _read_pinned(
        root / "sead/normalized/chronology_claims.json", claim_sha, 128 * 1024 * 1024
    )
    site_bytes = _read_pinned(
        root / "sead/normalized/nordic_environmental_sites.geojson",
        site_sha,
        64 * 1024 * 1024,
    )
    claims, sites = _object(claim_bytes), _object(site_bytes)
    if (
        claims.get("schema_version") != "sead-chronology-claim-bundle.v1"
        or claims.get("source_family") != "sead"
        or claims.get("source_run_id") != snapshot.admission.get("run_id")
        or claims.get("source_build_id") != snapshot.admission.get("build_id")
        or claims.get("acquisition_manifest_sha256")
        != snapshot.admission.get("acquisition_manifest_sha256")
        or claims.get("acquisition_bundle_sha256")
        != snapshot.admission.get("acquisition_bundle_sha256")
        or not isinstance(claims.get("table_payload_sha256"), dict)
    ):
        raise ValueError("SEAD reconciliation claim source differs")
    tables: dict[str, list[dict[str, Any]]] = {}
    for name in (
        "tbl_sites",
        "tbl_relative_dates",
        "tbl_relative_ages",
        "tbl_analysis_entities",
        "tbl_physical_samples",
        "tbl_sample_groups",
    ):
        content = snapshot.copied_files.get(f"payloads/{name}.json")
        if (
            content is None
            or claims["table_payload_sha256"].get(name)
            != hashlib.sha256(content).hexdigest()
        ):
            raise ValueError("SEAD reconciliation source table identity differs")
        document = _object(content)
        if document.get("table") != name or not isinstance(document.get("rows"), list):
            raise ValueError("SEAD reconciliation source table differs")
        tables[name] = document["rows"]
    claim_changes, site_changes = _reconcile(cache, claims, sites, tables)
    return {
        "schema_version": "sead-source-bound-partial-period-reconciliation.v1",
        "source_run_id": SEAD_GOVERNED_EVIDENCE_RUN_ID,
        "admission_sha256": SEAD_GOVERNED_ADMISSION_SHA256,
        "country_authority_id": SEAD_GOVERNED_COUNTRY_AUTHORITY_ID,
        "country_authority_digest": SEAD_GOVERNED_COUNTRY_AUTHORITY_DIGEST,
        "producer_code_identity": "external_execution_receipt_required",
        "acquisition_manifest_sha256": snapshot.admission[
            "acquisition_manifest_sha256"
        ],
        "parent_admission_sha256": snapshot.admission["parent_admission_sha256"],
        "lineage_sha256": lineage_sha256,
        "legacy_cache_sha256": cache_sha256,
        "claims_sha256": claim_sha,
        "sites_sha256": site_sha,
        "source_table_sha256": {
            name: claims["table_payload_sha256"][name] for name in sorted(tables)
        },
        "source_posture": "legacy cache bytes are pinned but their acquisition provenance is unverified",
        "publication_posture": "in-memory reconciliation only; rights and publication are not established",
        "claim_count": len(claim_changes),
        "claims": claim_changes,
        "site_count": len(site_changes),
        "sites": site_changes,
    }
