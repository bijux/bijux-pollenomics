"""Run a source-bound, country-held-out comparison of observed pollen counts."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from collections.abc import Mapping
import csv
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any

from shapely.geometry import MultiPolygon, Polygon  # type: ignore[import-untyped]

from bijux_pollenomics.analysis.lra_validation.metrics import (
    hellinger_distance,
    score_pollen,
)
from bijux_pollenomics.analysis.lra_validation.spatial import (
    SiteCoordinate,
    SpatialConfig,
    fit_spatial_model,
    half_count_composition,
)
from bijux_pollenomics.collection.sources.neotoma import (
    is_native_pollen,
    validate_neotoma_selected_download,
)
from bijux_pollenomics.collection.sources.neotoma.chronology.default_assertions import (
    native_default_assertion,
)

from .nordic.prediction_scope import (
    BASELINE_METHODS as BASELINE_METHODS,
)
from .nordic.prediction_scope import (
    COUNTRIES as COUNTRIES,
)
from .nordic.prediction_scope import (
    CURRENT_ORIGIN,
    HISTORICAL_ORIGIN,
    PREPARED_FILES,
    SUPPLIED_ORIGIN,
    baseline_predictions,
    coordinate,
    fold_identity,
    prepared_input,
    profiles_for_bin,
    target_fold,
    target_roster,
    validate_country_predictions,
)
from .nordic.prediction_scope import (
    METHODS as METHODS,
)
from .nordic.prediction_scope import (
    TAXA as TAXA,
)
from .nordic.represented_mixture import require_closed_vector
from .swedish_direct_pollen import DATASETS as SWEDISH_SOURCE_DATASETS
from .swedish_source_use.neotoma_json import decode_neotoma_source

_coordinate = coordinate

SWEDISH_DATASETS = {
    dataset_id: dict(spec) for dataset_id, spec in SWEDISH_SOURCE_DATASETS.items()
}
AGE_WIDTH = 500
_MAX_DISPLAY_AGE = Decimal.from_float(sys.float_info.max)
RELATIONAL_BUILD = (
    "sha256:92dd52619837f3641d004a1a5dbe38f9ab6023a79f61989314bb90e612eb58e1"
)
SOURCE_SNAPSHOT = (
    "sha256:b2bcb99157e10b0c9f13c228acc12eabcb39d96a1f39c86ec25e34aacd78c791"
)
_RETAINED_CORRESPONDENCE_SHA256 = (
    "6918782578b1ab62808464ca43fae6796bd276d366c23e24e439aed3c8a0bd14"
)


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_source_bytes(path: Path, expected_sha256: str | None = None) -> bytes:
    """Verify the exact source buffer that the consumer will parse."""
    body = path.read_bytes()
    if (
        expected_sha256 is not None
        and hashlib.sha256(body).hexdigest() != expected_sha256
    ):
        raise ValueError(f"Neotoma source digest mismatch: {path}")
    return body


def _read_rows(
    path: Path, *, expected_sha256: str | None = None, exact_decimals: bool = False
) -> list[dict[str, Any]]:
    content = _read_source_bytes(path, expected_sha256)
    payload = decode_neotoma_source(content) if exact_decimals else json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError(f"invalid Neotoma source table: {path}")
    if payload.get("source_snapshot_id") != SOURCE_SNAPSHOT:
        raise ValueError(f"unexpected Neotoma source snapshot: {path}")
    if payload.get("build_id") != RELATIONAL_BUILD:
        raise ValueError(f"unexpected Neotoma materialization: {path}")
    rows = payload.get("rows")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f"unexpected Neotoma row shape: {path}")
    return [dict(row) for row in rows]


def _prepared_relational_file_pins(
    relational_root: Path, declared: object
) -> dict[str, str]:
    """Require the prepared manifest and scoring sources to remain fixed.

    Bundles without chronology and conflict pins must be prepared again; frozen
    historical products retain their original provenance and are not rewritten.
    """
    if (
        not isinstance(declared, dict)
        or not declared
        or "manifest.json" not in declared
    ):
        raise ValueError("Neotoma prepared source pins are missing")
    pins: dict[str, str] = {}
    manifest_body = b""
    for relative, checksum in declared.items():
        if (
            not isinstance(relative, str)
            or not relative
            or Path(relative).is_absolute()
            or ".." in Path(relative).parts
            or not isinstance(checksum, str)
            or len(checksum) != 64
            or any(character not in "0123456789abcdef" for character in checksum)
        ):
            raise ValueError("Neotoma prepared source pin is invalid")
        body = _read_source_bytes(relational_root / relative, checksum)
        pins[relative] = checksum
        if relative == "manifest.json":
            manifest_body = body
    manifest = json.loads(manifest_body)
    required = {
        part["path"]
        for name in (
            "samples",
            "age_claims",
            "observations",
            "chronologies",
            "conflicts",
        )
        for part in manifest["surfaces"][name]["parts"]
    }
    if not required.issubset(pins):
        raise ValueError("Neotoma prepared source pins omit a scoring surface")
    return pins


def _json_write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _csv_write(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"cannot write empty tabular result: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _empty_bin() -> dict[str, Any]:
    return {
        "counts": dict.fromkeys(TAXA, 0),
        "all_pollen_nisp": 0,
        "closed_nisp": 0,
        "sample_ids": [],
    }


def _is_direct_pollen_count(row: dict[str, Any]) -> bool:
    value = row.get("source_value")
    name = row.get("source_reported_name")
    return (
        is_native_pollen(row.get("source_element"), row.get("source_element_type"))
        and row.get("source_unit") == "NISP"
        and row.get("unit_family") == "count"
        and row.get("detection_status") == "reported_value"
        and type(value) is int
        and value >= 0
        and isinstance(name, str)
        and bool(name.strip())
    )


def _source_default_state(model: dict[str, Any]) -> str:
    """Check the retained native assertion against its relational projection."""
    projected = model.get("source_is_default_assertion")
    payload = model.get("source_payload")
    native = native_default_assertion(
        payload.get("chronology") if isinstance(payload, dict) else None
    )
    if native == "malformed" or type(projected) is not bool:
        return "malformed"
    if native == "asserted" and projected is not True:
        return "inconsistent"
    if native in {"not_asserted", "unrecorded"} and projected is not False:
        return "inconsistent"
    return native


def _assess_comparable_age(
    claims: list[dict[str, Any]],
    chronologies: dict[str, dict[str, Any]],
    conflicting_models: frozenset[str] = frozenset(),
) -> tuple[dict[str, Any] | None, str | None]:
    """Select a source-qualified age or retain the reason for refusal."""
    if not claims:
        return None, "no_owned_comparable_age"
    identities = [claim.get("chronology_claim_id") for claim in claims]
    if any(not isinstance(key, str) or not key for key in identities) or len(
        set(identities)
    ) != len(identities):
        return None, "missing_or_duplicate_chronology_claim_identity"
    states = []
    for claim in claims:
        model_id = claim.get("chronology_id")
        model = chronologies.get(model_id) if isinstance(model_id, str) else None
        if model is None:
            return None, "source_chronology_model_unavailable"
        if model_id in conflicting_models:
            return None, "conflicting_source_chronology_model"
        state = _source_default_state(model)
        if state == "malformed":
            return None, "malformed_source_chronology_default"
        if state == "inconsistent":
            return None, "inconsistent_source_chronology_default"
        states.append(state)
    if len(claims) == 1:
        return claims[0], None
    if "unrecorded" in states:
        return None, "unrecorded_source_chronology_default"
    flagged = [
        claim
        for claim, state in zip(claims, states, strict=True)
        if state == "asserted"
    ]
    if len(flagged) != 1:
        return None, "multiple_comparable_ages_without_one_source_default"
    return flagged[0], None


def _select_comparable_age(
    claims: list[dict[str, Any]], chronologies: dict[str, dict[str, Any]]
) -> dict[str, Any] | None:
    """Select the sole comparable age or a unique source-flagged default."""
    return _assess_comparable_age(claims, chronologies)[0]


def _screened_age_selection(
    sample_id: str,
    claims: list[dict[str, Any]],
    owned_ids: list[str],
    chronologies: dict[str, dict[str, Any]],
    conflicting_models: frozenset[str],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[str]]:
    """Select only screen-owned claims and expose every nonowned claim ID."""
    identities = [claim.get("chronology_claim_id") for claim in claims]
    valid_ids = [value for value in identities if isinstance(value, str) and value]
    reason = None
    if len(valid_ids) != len(identities) or len(set(valid_ids)) != len(valid_ids):
        reason = "missing_or_duplicate_chronology_claim_identity"
    if (
        any(not isinstance(key, str) or not key for key in owned_ids)
        or len(set(owned_ids)) != len(owned_ids)
        or not set(owned_ids).issubset(valid_ids)
    ):
        raise ValueError("Screen-owned chronology claim identities differ")
    owned_set = set(owned_ids)
    nonowned = sorted(key for key in valid_ids if key not in owned_set)
    eligible = [
        claim for claim in claims if claim.get("chronology_claim_id") in owned_set
    ]
    if reason is None:
        selected, reason = _assess_comparable_age(
            eligible, chronologies, conflicting_models
        )
    else:
        selected = None
    if reason is None:
        return selected, None, nonowned
    refusal: dict[str, Any] = {
        "sample_id": sample_id,
        "reason": reason,
        "claim_ids": sorted(valid_ids),
    }
    if len(valid_ids) != len(identities):
        refusal["unidentified_claim_count"] = len(identities) - len(valid_ids)
    return None, refusal, nonowned


def _polygon_components(coordinates: object) -> list[list[list[tuple[float, float]]]]:
    """Admit closed, simple rings in one non-wrapping longitude chart."""
    if not isinstance(coordinates, list) or not coordinates:
        raise ValueError("Neotoma site polygon has no positive exterior area")

    components: list[list[list[tuple[float, float]]]] = []
    surfaces = []
    for polygon in coordinates:
        if not isinstance(polygon, list) or not polygon:
            raise ValueError("Neotoma site polygon has no positive exterior area")
        rings = []
        for ring in polygon:
            if not isinstance(ring, list) or len(ring) < 4:
                raise ValueError("Neotoma site polygon requires closed rings")
            positions = []
            for vertex in ring:
                if not isinstance(vertex, list) or len(vertex) < 2:
                    raise ValueError("Neotoma site polygon has an invalid vertex")
                point = SiteCoordinate(latitude=vertex[1], longitude=vertex[0])
                positions.append((point.longitude, point.latitude))
            if positions[0] != positions[-1]:
                raise ValueError("Neotoma site polygon requires closed rings")
            rings.append(positions)

        exterior = Polygon(rings[0])
        surface = Polygon(rings[0], rings[1:])
        if surface.is_empty or not surface.is_valid or surface.area <= 0:
            raise ValueError("Neotoma site polygon topology is unsupported")
        holes = [Polygon(ring) for ring in rings[1:]]
        if any(not exterior.contains_properly(hole) for hole in holes) or any(
            left.intersects(right)
            for index, left in enumerate(holes)
            for right in holes[index + 1 :]
        ):
            raise ValueError(
                "Neotoma site polygon holes must have disjoint interiors and boundaries"
            )
        surfaces.append(surface)
        components.append(rings)

    footprint = MultiPolygon(surfaces)
    if not footprint.is_valid:
        raise ValueError("Neotoma site polygon components have invalid relationships")
    west, _, east, _ = footprint.bounds
    if east - west >= 180:
        raise ValueError("Neotoma site polygon longitude wrap is unsupported")
    return components


def _site_coordinate(geography: str) -> SiteCoordinate:
    geometry = json.loads(geography) if isinstance(geography, str) else geography
    crs = geometry.get("crs", "EPSG:4326")
    if isinstance(crs, dict) and crs.get("type") == "name":
        crs = crs.get("properties", {}).get("name")
    if crs not in (
        "EPSG:4326",
        "OGC:CRS84",
        "urn:ogc:def:crs:OGC:1.3:CRS84",
        "urn:ogc:def:crs:EPSG::4326",
    ):
        raise ValueError("Neotoma site geometry must declare WGS84")
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if kind == "Point" and isinstance(coordinates, list) and len(coordinates) >= 2:
        longitude, latitude = coordinates[:2]
    elif kind in {"Polygon", "MultiPolygon"}:
        polygons = _polygon_components(
            [coordinates] if kind == "Polygon" else coordinates
        )
        origin_x, origin_y = polygons[0][0][0]
        weighted_area = 0.0
        weighted_longitude = 0.0
        weighted_latitude = 0.0
        for polygon in polygons:
            for ring_index, ring in enumerate(polygon):
                ring_x, ring_y = ring[0]
                area_twice = 0.0
                centroid_x = 0.0
                centroid_y = 0.0
                for current, following in zip(ring[:-1], ring[1:], strict=True):
                    x0, y0 = current[0] - ring_x, current[1] - ring_y
                    x1, y1 = following[0] - ring_x, following[1] - ring_y
                    cross = x0 * y1 - x1 * y0
                    area_twice += cross
                    centroid_x += (x0 + x1) * cross
                    centroid_y += (y0 + y1) * cross
                if abs(area_twice) < 1e-15:
                    raise ValueError("Neotoma site polygon has zero area")
                area = abs(area_twice) / 2
                center_x = ring_x - origin_x + centroid_x / (3 * area_twice)
                center_y = ring_y - origin_y + centroid_y / (3 * area_twice)
                signed_area = area if ring_index == 0 else -area
                weighted_area += signed_area
                weighted_longitude += signed_area * center_x
                weighted_latitude += signed_area * center_y
        if weighted_area <= 0:
            raise ValueError("Neotoma site polygon has no positive exterior area")
        longitude = origin_x + weighted_longitude / weighted_area
        latitude = origin_y + weighted_latitude / weighted_area
    else:
        raise ValueError(f"unsupported Neotoma site geometry type: {kind}")
    return SiteCoordinate(latitude=latitude, longitude=longitude)


def _point_age(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"invalid_{label}")
    point = Decimal(value)
    if not point.is_finite() or point.copy_abs() > _MAX_DISPLAY_AGE:
        raise ValueError(f"invalid_{label}")
    return point


def _age_bin(
    value: object,
    younger: object,
    older: object,
    *,
    allow_negative_bp: bool = False,
) -> tuple[float, str]:
    point = _point_age(value, "point_age")
    if (younger is None) != (older is None):
        raise ValueError("partial_interval")
    if younger is not None:
        lower = _point_age(younger, "interval_bound")
        upper = _point_age(older, "interval_bound")
        if lower > upper:
            raise ValueError("reversed_interval")
        if not lower <= point <= upper:
            raise ValueError("point_outside_interval")
        if not allow_negative_bp and lower < 0:
            raise ValueError("negative_bp")
    elif not allow_negative_bp:
        raise ValueError("missing_comparable_interval")
    if not allow_negative_bp and point < 0:
        raise ValueError("negative_bp")
    bin_id = str(math.floor(point) // AGE_WIDTH)
    return float(point), bin_id


def _claim_age_bin(claim: dict[str, Any]) -> tuple[float, str]:
    payload = claim.get("source_payload")
    if (
        not isinstance(payload, dict)
        or payload.get("agetype") != claim["source_age_type"]
    ):
        raise ValueError("source_age_payload_mismatch")
    point = _point_age(payload.get("age"), "point_age")
    if point != _point_age(claim.get("source_age_value"), "point_age"):
        raise ValueError("source_age_payload_mismatch")
    return _age_bin(point, claim.get("younger_bp"), claim.get("older_bp"))


def _swedish_sample_age_bin(
    sample: dict[str, Any], dataset_id: str
) -> tuple[float, str]:
    """Apply the admitted calibrated point-age and half-open bin policy."""
    ages = sample.get("ages", [])
    if (
        len(ages) != 1
        or ages[0].get("agetype") != "Calibrated radiocarbon years BP"
        or ages[0].get("age") is None
    ):
        raise ValueError(
            f"Swedish sample lacks its admitted calibrated BP age: {dataset_id}"
        )
    return _age_bin(
        ages[0]["age"],
        ages[0].get("ageyounger"),
        ages[0].get("ageolder"),
        allow_negative_bp=True,
    )


def _swedish_training(
    raw_root: Path,
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    wanted = set(SWEDISH_DATASETS)
    records: dict[str, dict[str, Any]] = {}
    used_files = sorted({spec["part"] for spec in SWEDISH_DATASETS.values()})
    source_hashes = {}
    for filename in used_files:
        body = (raw_root / filename).read_bytes()
        source_hashes[filename] = hashlib.sha256(body).hexdigest()
        payload = decode_neotoma_source(body)
        for row in payload["rows"]:
            site = row["site"]
            dataset = site.get("dataset", {})
            dataset_id = str(dataset.get("datasetid"))
            if dataset_id not in wanted:
                continue
            spec = SWEDISH_DATASETS[dataset_id]
            validate_neotoma_selected_download(
                row,
                expected_dataset_id=int(dataset_id),
                expected_site_id=int(spec["site_id"]),
                expected_collection_unit_id=int(spec["collection_unit_id"]),
                expected_dataset_type=spec["dataset_type"],
                expected_database=spec["database"],
            )
            if dataset_id in records:
                raise ValueError(f"duplicate Swedish Neotoma dataset {dataset_id}")
            records[dataset_id] = {"site": site, "dataset": dataset}
    if set(records) != wanted:
        raise ValueError(
            "the three previously admitted Swedish datasets are incomplete"
        )

    profiles: dict[str, dict[str, Any]] = {}
    for dataset_id, spec in SWEDISH_DATASETS.items():
        record = records[dataset_id]
        site, dataset = record["site"], record["dataset"]
        if (
            dataset.get("datasettype") != "pollen"
            or dataset.get("database") != "European Pollen Database"
            or str(site["siteid"]) != spec["site_id"]
        ):
            raise ValueError(f"Swedish source identity changed: {dataset_id}")
        collection = site["collectionunit"]
        nested = collection["dataset"]
        coordinate = _site_coordinate(site["geography"])
        bins: dict[str, dict[str, Any]] = defaultdict(_empty_bin)
        all_ages: list[float] = []
        for sample in nested["samples"]:
            age, bin_id = _swedish_sample_age_bin(sample, dataset_id)
            all_ages.append(age)
            seen: set[str] = set()
            all_count = 0
            taxon_counts: dict[str, int] = defaultdict(int)
            for datum in sample.get("datum", []):
                if datum.get("units") != "NISP" or not is_native_pollen(
                    datum.get("element"), datum.get("elementtype")
                ):
                    continue
                taxon, value = datum.get("variablename"), datum.get("value")
                if not isinstance(taxon, str) or type(value) is not int or value < 0:
                    raise ValueError("invalid Swedish NISP pollen observation")
                if taxon in seen:
                    raise ValueError(
                        f"duplicate Swedish exact taxon in sample: {taxon}"
                    )
                seen.add(taxon)
                all_count += value
                if taxon in TAXA:
                    taxon_counts[taxon] += value
            if all_count <= 0:
                raise ValueError(
                    "Swedish sample has no positive native NISP pollen count"
                )
            cell = bins[bin_id]
            cell["all_pollen_nisp"] += all_count
            cell["sample_ids"].append(str(sample.get("sampleid")))
            for taxon, value in taxon_counts.items():
                cell["counts"][taxon] += value
            cell["closed_nisp"] = sum(cell["counts"].values())
        profiles[dataset_id] = {
            "country": "SE",
            "dataset_id": dataset_id,
            "dataset_name": spec["label"],
            "site_id": spec["site_id"],
            "site_name": spec["label"],
            "group_id": f"neotoma-site:{spec['site_id']}",
            "record_id": f"neotoma-dataset:{dataset_id}",
            "coordinate": coordinate.as_dict(),
            "sample_count": len(nested["samples"]),
            "age_min_bp": min(all_ages),
            "age_max_bp": max(all_ages),
            "source_database": dataset.get("database"),
            "source_dois": dataset.get("doi", []),
            "contributors": [
                " ".join(
                    str(person.get(key) or "").strip()
                    for key in ("firstname", "familyname")
                ).strip()
                for person in dataset.get("datasetpi", [])
            ],
            "sample_age_basis": "Calibrated radiocarbon years BP",
            "bins": dict(bins),
        }
    return profiles, source_hashes


def _neotoma_candidates(
    relational_root: Path, raw_root: Path
) -> tuple[
    dict[str, dict[str, Any]],
    dict[str, dict[str, Any]],
    dict[str, str],
    str,
    dict[str, Any],
]:
    from bijux_pollenomics.analysis.lra.materialization.api import (
        inspect_neotoma_lra_pollen_screen,
    )

    manifest_path = relational_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (
        manifest.get("source_snapshot_id") != SOURCE_SNAPSHOT
        or manifest.get("build_id") != RELATIONAL_BUILD
    ):
        raise ValueError("Neotoma relational manifest identity changed")
    file_hashes: dict[str, str] = {"manifest.json": _sha(manifest_path)}

    def surface_rows(name: str) -> list[dict[str, Any]]:
        surface = manifest["surfaces"][name]
        result: list[dict[str, Any]] = []
        for part in surface["parts"]:
            path = relational_root / part["path"]
            digest = _sha(path)
            if digest != part["sha256"]:
                raise ValueError(f"Neotoma manifest digest mismatch: {part['path']}")
            file_hashes[part["path"]] = digest
            result.extend(
                _read_rows(
                    path,
                    expected_sha256=part["sha256"],
                    exact_decimals=name == "age_claims",
                )
            )
        if len(result) != surface["row_count"]:
            raise ValueError(f"Neotoma surface count mismatch: {name}")
        return result

    samples = surface_rows("samples")
    datasets = surface_rows("datasets")
    sites = surface_rows("sites")
    ages = surface_rows("age_claims")
    chronologies = surface_rows("chronologies")
    conflicts = surface_rows("conflicts")
    observations = surface_rows("observations")
    screen = inspect_neotoma_lra_pollen_screen(
        raw_root=raw_root,
        normalized_root=relational_root,
    ).as_dict()
    screened_candidates = set(screen["candidate_sample_ids"])
    decisions = {row["sample_id"]: row for row in screen["sample_decisions"]}
    if len(decisions) != len(screen["sample_decisions"]):
        raise ValueError("Source screen sample decisions repeat")
    conflicting_models = frozenset(
        row["subject_id"]
        for row in conflicts
        if row.get("conflict_kind") == "chronology_payload_conflict"
        and isinstance(row.get("subject_id"), str)
    )
    if any(
        row.get("conflict_kind") == "chronology_payload_conflict"
        and not isinstance(row.get("subject_id"), str)
        for row in conflicts
    ):
        raise ValueError("Source chronology conflict lacks an identity")
    age_by_sample: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for age_claim in ages:
        if (
            age_claim["subject_type"] == "sample"
            and age_claim["comparability_status"] == "comparable"
        ):
            age_by_sample[age_claim["subject_id"]].append(age_claim)
    dataset_by_id = {row["dataset_id"]: row for row in datasets}
    chronology_by_id = {row["chronology_id"]: row for row in chronologies}
    site_by_id = {row["site_id"]: row for row in sites}
    sample_by_id = {row["sample_id"]: row for row in samples}
    candidate_ids: set[str] = {
        sample_id
        for sample_id in screened_candidates
        if sample_id in sample_by_id
        and sample_by_id[sample_id]["country_code"] in COUNTRIES
    }
    for country in COUNTRIES:
        if (
            sum(
                sample_by_id[sample_id]["country_code"] == country
                for sample_id in candidate_ids
            )
            != screen["country_denominators"][country]["screen_candidate_samples"]
        ):
            raise ValueError(f"{country} pollen screen candidate count differs")

    profiles: dict[str, dict[str, Any]] = {}
    target_metadata: dict[str, dict[str, Any]] = {}
    age_basis_by_sample: dict[str, tuple[float, str, str]] = {}
    selected_age_claims_by_sample: dict[str, str] = {}
    for country in COUNTRIES:
        country_sample_ids = sorted(
            sid for sid in candidate_ids if sample_by_id[sid]["country_code"] == country
        )
        selected_country_sample_ids: list[str] = []
        excluded_age_claims: list[dict[str, Any]] = []
        nonowned_age_claims: list[dict[str, Any]] = []
        site_records: dict[str, dict[str, Any]] = {}
        for sample_id in country_sample_ids:
            claims = age_by_sample[sample_id]
            if not claims:
                raise ValueError(f"screen candidate has no comparable age: {sample_id}")
            claim, refusal, nonowned = _screened_age_selection(
                sample_id,
                claims,
                decisions[sample_id]["owned_comparable_age_claim_ids"],
                chronology_by_id,
                conflicting_models,
            )
            if nonowned:
                nonowned_age_claims.append(
                    {"sample_id": sample_id, "claim_ids": nonowned}
                )
            if refusal is not None:
                excluded_age_claims.append(refusal)
                continue
            if claim is None:
                raise ValueError("Source age selection omitted its refusal")
            selected_country_sample_ids.append(sample_id)
            selected_age_claims_by_sample[sample_id] = claim["chronology_claim_id"]
            age_type = claim["source_age_type"]
            if age_type not in {"Calibrated radiocarbon years BP", "Calendar years BP"}:
                raise ValueError(f"unsupported comparable BP basis: {age_type}")
            try:
                value, bin_id = _claim_age_bin(claim)
            except ValueError as error:
                raise ValueError(
                    f"candidate sample has invalid comparable age ({error}): {sample_id}"
                ) from error
            age_basis_by_sample[sample_id] = (value, age_type, bin_id)
            sample_row = sample_by_id[sample_id]
            dataset = dataset_by_id[sample_row["dataset_id"]]
            site = site_by_id[sample_row["site_id"]]
            if dataset["country_code"] != country or site["country_code"] != country:
                raise ValueError(f"country source identity conflicts for {sample_id}")
            dataset_payload = dataset["source_payload"]
            if dataset_payload.get("database") != "European Pollen Database":
                raise ValueError(
                    f"non-EPD dataset in direct-pollen cohort: {sample_row['dataset_id']}"
                )
            if sample_row["site_id"] not in site_records:
                coordinate = _site_coordinate(site["source_payload"]["geography"])
                site_records[sample_row["site_id"]] = {
                    "country": country,
                    "site_id": sample_row["site_id"],
                    "site_name": site["source_payload"].get("sitename"),
                    "coordinate": coordinate.as_dict(),
                    "group_id": sample_row["site_id"],
                    "dataset_ids": set(),
                    "sample_ids": [],
                    "ages": [],
                    "bins": defaultdict(_empty_bin),
                    "dataset_details": {},
                }
            site_record = site_records[sample_row["site_id"]]
            site_record["dataset_ids"].add(sample_row["dataset_id"])
            site_record["sample_ids"].append(sample_id)
            sample_age_bp, age_basis, _ = age_basis_by_sample[sample_id]
            site_record["ages"].append(sample_age_bp)
            detail = site_record["dataset_details"].setdefault(
                sample_row["dataset_id"],
                {
                    "dataset_name": dataset_payload.get("datasetname"),
                    "source_dois": dataset_payload.get("doi", []),
                    "contributors": [
                        " ".join(
                            str(person.get(key) or "").strip()
                            for key in ("firstname", "familyname")
                        ).strip()
                        for person in dataset_payload.get("datasetpi", [])
                    ],
                    "sample_age_bases": Counter(),
                },
            )
            detail["sample_age_bases"][age_basis] += 1

        country_bins: dict[str, set[str]] = defaultdict(set)
        for sample_id in selected_country_sample_ids:
            sample_row = sample_by_id[sample_id]
            _, _, bin_id = age_basis_by_sample[sample_id]
            country_bins[sample_row["site_id"]].add(bin_id)
        metadata_sites: list[dict[str, Any]] = []
        for site_id, site_record in sorted(site_records.items()):
            metadata_sites.append(
                {
                    "country": country,
                    "site_id": site_id,
                    "site_name": site_record["site_name"],
                    "group_id": site_record["group_id"],
                    "coordinate": site_record["coordinate"],
                    "dataset_details": {
                        dataset_id: {
                            **detail,
                            "sample_age_bases": dict(detail["sample_age_bases"]),
                        }
                        for dataset_id, detail in sorted(
                            site_record["dataset_details"].items()
                        )
                    },
                    "candidate_sample_ids": sorted(site_record["sample_ids"]),
                    "candidate_bin_ids": sorted(country_bins[site_id], key=int),
                }
            )
            dataset_ids = sorted(site_record["dataset_ids"])
            profile = {
                "country": country,
                "site_id": site_id,
                "site_name": site_record["site_name"],
                "group_id": site_record["group_id"],
                "record_id": f"neotoma-site:{site_id}",
                "coordinate": site_record["coordinate"],
                "dataset_ids": dataset_ids,
                "sample_count": len(site_record["sample_ids"]),
                "age_min_bp": min(site_record["ages"]),
                "age_max_bp": max(site_record["ages"]),
                "dataset_details": site_record["dataset_details"],
                "bins": {},
            }
            profiles[f"{country}:{site_id}"] = profile
        target_metadata[country] = {
            "country": country,
            "candidate_samples": len(selected_country_sample_ids),
            "source_screen_candidate_samples": len(country_sample_ids),
            "excluded_age_claims": excluded_age_claims,
            "selected_age_claim_ids": {
                sample_id: selected_age_claims_by_sample[sample_id]
                for sample_id in selected_country_sample_ids
            },
            "sites": metadata_sites,
        }
        if nonowned_age_claims:
            target_metadata[country]["nonowned_comparable_age_claims"] = (
                nonowned_age_claims
            )

    # Populate only the profiles that can be used as training data. Target
    # outcomes are read again after prediction files are frozen.
    for row in observations:
        sample_id = row["sample_id"]
        candidate_sample = sample_by_id.get(sample_id)
        if sample_id not in selected_age_claims_by_sample or candidate_sample is None:
            continue
        if not _is_direct_pollen_count(row):
            continue
        country = candidate_sample["country_code"]
        _, _, bin_id = age_basis_by_sample[sample_id]
        site_id = candidate_sample["site_id"]
        profile = profiles[f"{country}:{site_id}"]
        cell = profile["bins"].setdefault(bin_id, _empty_bin())
        value = row["source_value"]
        cell["all_pollen_nisp"] += value
        cell["sample_ids"].append(sample_id)
        label = row["source_reported_name"]
        if label in TAXA:
            cell["counts"][label] += value
        cell["closed_nisp"] = sum(cell["counts"].values())

    # Keep site/bins with an age-and-count screen but no closed taxa in the
    # target metadata; scoring will report those as denominator refusals.
    for country in COUNTRIES:
        for site in target_metadata[country]["sites"]:
            profile = profiles[f"{country}:{site['site_id']}"]
            for bin_id in site["candidate_bin_ids"]:
                profile["bins"].setdefault(bin_id, _empty_bin())

    return (
        profiles,
        target_metadata,
        file_hashes,
        hashlib.sha256(
            json.dumps(screen, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        screen["country_denominators"],
    )


def prepare(relational_root: Path, raw_root: Path, workdir: Path) -> None:
    """Prepare source-bound Nordic direct-pollen folds and input identities."""
    swedish, raw_hashes = _swedish_training(raw_root)
    (
        nordic,
        target_metadata,
        relational_hashes,
        screen_hash,
        screen_country_denominators,
    ) = _neotoma_candidates(relational_root, raw_root)
    all_profiles = {**swedish, **nordic}
    workdir.mkdir(parents=True, exist_ok=True)
    inputs = workdir / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    for country in COUNTRIES:
        training_profiles = {
            key: value
            for key, value in all_profiles.items()
            if value["country"] != country
        }
        _json_write(inputs / f"training-{country}.json", training_profiles)
        _json_write(inputs / f"metadata-{country}.json", target_metadata[country])
    _json_write(workdir / "target-metadata.json", target_metadata)
    _json_write(
        workdir / "input-manifest.json",
        {
            "schema_version": "nordic-direct-pollen-inputs.v1",
            "runner_sha256": _sha(Path(__file__).resolve()),
            "source_snapshot_id": SOURCE_SNAPSHOT,
            "relational_build_id": RELATIONAL_BUILD,
            "relational_file_sha256": relational_hashes,
            "pollen_screen_sha256": screen_hash,
            "source_screen_country_denominators": screen_country_denominators,
            "swedish_raw_file_sha256": raw_hashes,
            "country_candidate_samples": {
                country: target_metadata[country]["candidate_samples"]
                for country in COUNTRIES
            },
            "swedish_training_datasets": sorted(SWEDISH_DATASETS),
            "taxon_axis": list(TAXA),
            "declared_prediction_methods": list(METHODS),
            "prepared_file_sha256": {
                name: _sha(workdir / name) for name in PREPARED_FILES
            },
            "age_bin_width_bp": AGE_WIDTH,
            "target_outcomes_in_prediction_inputs": False,
        },
    )
    print(
        json.dumps(
            {
                "country_candidates": {
                    country: {
                        "samples": target_metadata[country]["candidate_samples"],
                        "sites": len(target_metadata[country]["sites"]),
                    }
                    for country in COUNTRIES
                },
                "training_profiles": {
                    country: sum(
                        profile["country"] != country
                        for profile in all_profiles.values()
                    )
                    for country in COUNTRIES
                },
                "input_manifest": str(workdir / "input-manifest.json"),
            },
            indent=2,
        )
    )


def predict_country(workdir: Path, country: str) -> None:
    """Write fixed-method predictions and baseline contributors for one country.

    Contributor weights describe the represented baseline calculation, not
    ecological influence. Ridge predictions do not claim a mixture witness.
    """
    if country not in COUNTRIES:
        raise ValueError(f"unsupported held-out country: {country}")
    manifest = json.loads((workdir / "input-manifest.json").read_bytes())
    training = prepared_input(workdir, manifest, f"inputs/training-{country}.json")
    metadata = prepared_input(workdir, manifest, f"inputs/metadata-{country}.json")
    rows: list[dict[str, Any]] = []
    refused: list[dict[str, Any]] = []
    targets = target_roster(metadata, country)
    profile_bins = {
        b: profiles_for_bin(training, str(b)) for b in {b for _, b in targets}
    }
    for (site_id, bin_id), target in targets.items():
        bin_training = profile_bins[bin_id]
        support = target_fold(country, target, str(bin_id), bin_training)
        fold = support.fold
        if fold is None:
            refused.append(
                {
                    "country": country,
                    "site_id": site_id,
                    "bin_id": bin_id,
                    "fold_id": fold_identity(country, site_id, bin_id),
                    "reason": support.refusal,
                    "training_groups": support.training_groups,
                    "refused_methods": list(METHODS),
                }
            )
            continue
        fold_predictions, baseline_support = baseline_predictions(
            fold, support.distances, bin_training, str(bin_id)
        )
        coordinates = {
            p["group_id"]: _coordinate(p["coordinate"]) for p in bin_training.values()
        }
        assert support.ridge_scale_km is not None
        fitted = fit_spatial_model(
            fold,
            {
                p["group_id"]: half_count_composition(p["bins"][str(bin_id)]["counts"])
                for p in bin_training.values()
            },
            coordinates,
            config=SpatialConfig(
                support.ridge_scale_km,
                0.01,
                f"nordic-direct-pollen:{country}:{site_id}:{bin_id}",
            ),
            input_ids=fold.train_record_ids,
            dependency_graph=dict.fromkeys(fold.train_record_ids, ()),
        )
        model = fitted.predict(
            target_group_id=target["group_id"],
            coordinate=_coordinate(target["coordinate"]),
            support_id=fitted.config.support_id,
        )
        fold_predictions["clr_rbf_ridge"] = dict(model.fractions)
        training_site_ids = sorted(p["site_id"] for p in bin_training.values())
        for method in METHODS:
            require_closed_vector(fold_predictions[method], TAXA)
            rows.append(
                {
                    "country": country,
                    "target_site_id": site_id,
                    "target_site_name": target["site_name"],
                    "bin_id": bin_id,
                    "fold_id": fold.fold_id,
                    "method": method,
                    "prediction_fractions": fold_predictions[method],
                    "taxon_axis": list(TAXA),
                    "training_site_ids": training_site_ids,
                    "training_group_ids": support.training_groups,
                    "target_coordinate_input": target["coordinate"],
                    "target_pollen_counts_read": False,
                    **(
                        {"baseline_contributors": baseline_support[method]}
                        if method in baseline_support
                        else {}
                    ),
                }
            )
    prediction_path = workdir / f"predictions-{country}.json"
    _json_write(
        prediction_path,
        {
            "schema_version": "nordic-direct-pollen-country-held-out.v1",
            "country": country,
            "target_outcome_use": "No target pollen count profile is present in this process input.",
            "predictions": rows,
            "refused_targets": refused,
        },
    )
    print(
        json.dumps(
            {
                "country": country,
                "prediction_file": str(prediction_path),
                "sha256": _sha(prediction_path),
                "predictions": len(rows),
                "refused_target_bins": len(refused),
            },
            indent=2,
        )
    )


def _nordic_target_outcomes(
    relational_root: Path,
    country: str,
    metadata: dict[str, Any],
    *,
    prepared_file_sha256: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    manifest = json.loads(
        _read_source_bytes(
            relational_root / "manifest.json",
            prepared_file_sha256["manifest.json"]
            if prepared_file_sha256 is not None
            else None,
        ).decode("utf-8")
    )

    def source_part_rows(
        part: dict[str, Any], *, exact_decimals: bool = False
    ) -> list[dict[str, Any]]:
        if (
            prepared_file_sha256 is not None
            and prepared_file_sha256.get(part["path"]) != part["sha256"]
        ):
            raise ValueError(f"Neotoma prepared part digest mismatch: {part['path']}")
        return _read_rows(
            relational_root / part["path"],
            expected_sha256=part["sha256"],
            exact_decimals=exact_decimals,
        )

    def source_surface_rows(name: str) -> list[dict[str, Any]]:
        spec = manifest["surfaces"][name]
        rows = [
            row
            for part in spec["parts"]
            for row in source_part_rows(part, exact_decimals=name == "age_claims")
        ]
        if len(rows) != spec["row_count"]:
            raise ValueError(f"Neotoma scoring surface row count differs: {name}")
        return rows

    surface = manifest["surfaces"]["observations"]
    samples = source_surface_rows("samples")
    ages = source_surface_rows("age_claims")
    selected_age_claim_ids = metadata["selected_age_claim_ids"]
    age_by_sample = {
        row["subject_id"]: row
        for row in ages
        if row["subject_type"] == "sample"
        and row["comparability_status"] == "comparable"
        and selected_age_claim_ids.get(row["subject_id"]) == row["chronology_claim_id"]
    }
    if set(age_by_sample) != set(selected_age_claim_ids):
        raise ValueError("selected target age-claim identities changed before scoring")
    age_bins = {
        sample_id: _claim_age_bin(claim)[1]
        for sample_id, claim in age_by_sample.items()
    }
    sample_by_id = {row["sample_id"]: row for row in samples}
    outcome_ids: set[str] = set()
    for site in metadata["sites"]:
        outcome_ids.update(site["candidate_sample_ids"])
    by_site_bin: dict[str, dict[str, Any]] = defaultdict(_empty_bin)
    observation_rows = 0
    for part in surface["parts"]:
        rows = source_part_rows(part)
        observation_rows += len(rows)
        for row in rows:
            sample_id = row["sample_id"]
            if sample_id not in outcome_ids:
                continue
            if not _is_direct_pollen_count(row):
                continue
            sample = sample_by_id[sample_id]
            bin_id = age_bins[sample_id]
            key = f"{sample['site_id']}:{bin_id}"
            cell = by_site_bin[key]
            cell["sample_ids"].append(sample_id)
            cell["all_pollen_nisp"] += row["source_value"]
            if row["source_reported_name"] in TAXA:
                cell["counts"][row["source_reported_name"]] += row["source_value"]
            cell["closed_nisp"] = sum(cell["counts"].values())
    if observation_rows != surface["row_count"]:
        raise ValueError("Neotoma scoring surface row count differs: observations")
    return {"country": country, "sites": dict(by_site_bin)}


def score(
    relational_root: Path,
    workdir: Path,
    publish_dir: Path,
    *,
    retained_correspondence: Path | None = None,
    stage_custody: Mapping[str, Any] | None = None,
) -> None:
    """Score frozen Nordic predictions on paired country support."""
    if retained_correspondence is not None and stage_custody is not None:
        raise ValueError("Nordic scoring requires one prediction custody route")
    origin = SUPPLIED_ORIGIN
    if retained_correspondence is not None:
        origin = HISTORICAL_ORIGIN
    elif stage_custody is not None:
        origin = CURRENT_ORIGIN
    request_body = (workdir / "input-manifest.json").read_bytes()
    if stage_custody is not None and (
        stage_custody.get("prepared_manifest_sha256")
        != hashlib.sha256(request_body).hexdigest()
        or not isinstance(stage_custody.get("prediction_sha256"), dict)
        or set(stage_custody["prediction_sha256"]) != set(COUNTRIES)
    ):
        raise ValueError("Nordic request differs from the original prepared stage")
    input_manifest = json.loads(request_body)
    prepared_pins = _prepared_relational_file_pins(
        relational_root, input_manifest.get("relational_file_sha256")
    )
    prediction_payloads: dict[str, dict[str, Any]] = {}
    prediction_hashes: dict[str, str] = {}
    target_metadata = prepared_input(workdir, input_manifest, "target-metadata.json")
    retained_hashes: dict[str, str] = {}
    if retained_correspondence is not None:
        retained = json.loads(
            _read_source_bytes(retained_correspondence, _RETAINED_CORRESPONDENCE_SHA256)
        )
        retained_hashes = retained["retained_publication"]["prediction_sha256"]
    training_profiles: dict[str, dict[str, Any]] = {}
    for country in COUNTRIES:
        metadata = prepared_input(
            workdir, input_manifest, f"inputs/metadata-{country}.json"
        )
        if target_metadata.get(country) != metadata:
            raise ValueError(
                "Nordic frozen country and aggregate target rosters differ"
            )
        training = prepared_input(
            workdir, input_manifest, f"inputs/training-{country}.json"
        )
        path = workdir / f"predictions-{country}.json"
        body = path.read_bytes()
        payload = json.loads(body)
        digest = hashlib.sha256(body).hexdigest()
        if (
            stage_custody is not None
            and stage_custody["prediction_sha256"][country] != digest
        ):
            raise ValueError(
                f"Nordic prediction differs from its original stage: {country}"
            )
        if retained_correspondence is None:
            validate_country_predictions(payload, country, metadata, training)
        elif retained_hashes.get(country) != digest:
            raise ValueError(f"Nordic historical prediction bytes differ: {country}")
        training_profiles[country] = training
        prediction_payloads[country] = payload
        prediction_hashes[country] = digest

    target_outcomes = {
        country: _nordic_target_outcomes(
            relational_root,
            country,
            target_metadata[country],
            prepared_file_sha256=prepared_pins,
        )
        for country in COUNTRIES
    }
    scores: list[dict[str, Any]] = []
    for country in COUNTRIES:
        outcomes = target_outcomes[country]
        target_site_names = {
            site["site_id"]: site["site_name"]
            for site in target_metadata[country]["sites"]
        }
        for prediction in prediction_payloads[country]["predictions"]:
            key = f"{prediction['target_site_id']}:{prediction['bin_id']}"
            observed = outcomes["sites"].get(key)
            if observed is None or observed["closed_nisp"] <= 0:
                continue
            for method in (prediction["method"],):
                estimate = prediction["prediction_fractions"]
                result = score_pollen(estimate, observed["counts"])
                observed_fractions = {
                    taxon: count / observed["closed_nisp"]
                    for taxon, count in observed["counts"].items()
                }
                scores.append(
                    {
                        "country": country,
                        "target_site_id": prediction["target_site_id"],
                        "target_site_name": target_site_names[
                            prediction["target_site_id"]
                        ],
                        "bin_id": prediction["bin_id"],
                        "bin_lower_bp": prediction["bin_id"] * AGE_WIDTH,
                        "bin_upper_bp_exclusive": (prediction["bin_id"] + 1)
                        * AGE_WIDTH,
                        "method": method,
                        "status": result.status,
                        "mae_fraction": result.mae_fraction,
                        "hellinger_distance": hellinger_distance(
                            estimate, observed_fractions
                        ),
                        "target_sample_count": len(set(observed["sample_ids"])),
                        "target_closed_nisp": observed["closed_nisp"],
                        "target_all_pollen_nisp": observed["all_pollen_nisp"],
                        "training_site_ids": ";".join(prediction["training_site_ids"]),
                        "prediction_sha256": prediction_hashes[country],
                    }
                )
    if not scores:
        raise ValueError(
            "no country-held-out targets had a scorable closed pollen profile"
        )

    coverage_rows: list[dict[str, Any]] = []
    for country in COUNTRIES:
        candidates = {
            (site["site_id"], int(bin_id))
            for site in target_metadata[country]["sites"]
            for bin_id in site["candidate_bin_ids"]
        }
        outcome_bins = target_outcomes[country]["sites"]
        positive_closed = {
            (key.rsplit(":", 1)[0], int(key.rsplit(":", 1)[1]))
            for key, row in outcome_bins.items()
            if row["closed_nisp"] > 0
        }
        predicted = {
            (row["target_site_id"], row["bin_id"])
            for row in prediction_payloads[country]["predictions"]
        }
        scored = {
            (row["target_site_id"], row["bin_id"])
            for row in scores
            if row["country"] == country and row["method"] == METHODS[0]
        }
        names = {
            site["site_id"]: site["site_name"]
            for site in target_metadata[country]["sites"]
        }
        for site_id in sorted(names):
            site_candidates = {pair for pair in candidates if pair[0] == site_id}
            site_eligible = {pair for pair in positive_closed if pair[0] == site_id}
            site_predicted = {pair for pair in predicted if pair[0] == site_id}
            site_scored = {pair for pair in scored if pair[0] == site_id}
            coverage_rows.append(
                {
                    "country": country,
                    "site_id": site_id,
                    "site_name": names[site_id],
                    "candidate_age_count_bins": len(site_candidates),
                    "positive_closed_taxon_bins": len(site_eligible),
                    "predicted_bins": len(site_predicted),
                    "scored_bins": len(site_scored),
                    "empty_or_refused_outcome_bins": len(
                        site_candidates - site_eligible
                    ),
                    "eligible_bins_without_prediction": len(
                        site_eligible - site_predicted
                    ),
                }
            )

    stats: list[dict[str, Any]] = []
    for country in COUNTRIES:
        country_rows = [row for row in scores if row["country"] == country]
        for method in METHODS:
            method_rows = [row for row in country_rows if row["method"] == method]
            by_site: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for row in method_rows:
                by_site[row["target_site_id"]].append(row)
            per_site = []
            for site_id, site_rows in sorted(by_site.items()):
                per_site.append(
                    {
                        "country": country,
                        "site_id": site_id,
                        "site_name": site_rows[0]["target_site_name"],
                        "method": method,
                        "scored_bins": len(site_rows),
                        "site_macro_mae_fraction": sum(
                            row["mae_fraction"] for row in site_rows
                        )
                        / len(site_rows),
                        "site_macro_hellinger": sum(
                            row["hellinger_distance"] for row in site_rows
                        )
                        / len(site_rows),
                    }
                )
            stats.append(
                {
                    "country": country,
                    "method": method,
                    "attempted_predictions": sum(
                        row["method"] == method
                        for row in prediction_payloads[country]["predictions"]
                    ),
                    "scored_bins": len(method_rows),
                    "scored_sites": len(per_site),
                    "site_macro_mae_fraction": (
                        sum(row["site_macro_mae_fraction"] for row in per_site)
                        / len(per_site)
                        if per_site
                        else None
                    ),
                    "site_macro_hellinger": (
                        sum(row["site_macro_hellinger"] for row in per_site)
                        / len(per_site)
                        if per_site
                        else None
                    ),
                }
            )
    _prepared_relational_file_pins(relational_root, prepared_pins)
    _csv_write(workdir / "scores.csv", scores)
    _csv_write(workdir / "site-scores.csv", stats)
    _csv_write(workdir / "coverage.csv", coverage_rows)
    training_source_rows: list[dict[str, Any]] = []
    for held_out_country in COUNTRIES:
        training = training_profiles[held_out_country]
        for profile in training.values():
            available_bins = ";".join(
                bin_id
                for bin_id, cell in sorted(
                    profile["bins"].items(), key=lambda pair: int(pair[0])
                )
                if cell["closed_nisp"] > 0
            )
            if "dataset_ids" in profile:
                dataset_details = profile["dataset_details"]
                sources = [
                    {
                        "dataset_id": dataset_id,
                        "dataset_name": detail["dataset_name"],
                        "source_dois": detail["source_dois"],
                        "contributors": detail["contributors"],
                    }
                    for dataset_id, detail in sorted(dataset_details.items())
                ]
            else:
                sources = [
                    {
                        "dataset_id": profile["dataset_id"],
                        "dataset_name": profile["dataset_name"],
                        "source_dois": profile["source_dois"],
                        "contributors": profile["contributors"],
                    }
                ]
            for source in sources:
                training_source_rows.append(
                    {
                        "held_out_country": held_out_country,
                        "training_country": profile["country"],
                        "site_id": profile["site_id"],
                        "site_name": profile["site_name"],
                        "dataset_id": source["dataset_id"],
                        "dataset_name": source["dataset_name"],
                        "source_database": "European Pollen Database",
                        "dataset_dois": ";".join(source["source_dois"]),
                        "contributors": ";".join(source["contributors"]),
                        "training_samples": profile["sample_count"],
                        "positive_closed_taxon_bins": available_bins,
                    }
                )
    _csv_write(workdir / "training-sources.csv", training_source_rows)
    prediction_rows = []
    for country in COUNTRIES:
        for row in prediction_payloads[country]["predictions"]:
            prediction_rows.append(
                {
                    "country": country,
                    "target_site_id": row["target_site_id"],
                    "target_site_name": row["target_site_name"],
                    "bin_id": row["bin_id"],
                    "method": row["method"],
                    "predicted_fractions": json.dumps(
                        row["prediction_fractions"], sort_keys=True
                    ),
                    "training_site_ids": ";".join(row["training_site_ids"]),
                    "prediction_sha256": prediction_hashes[country],
                }
            )
    _csv_write(workdir / "predictions.csv", prediction_rows)
    cohort_rows: list[dict[str, Any]] = []
    for country in COUNTRIES:
        for site in target_metadata[country]["sites"]:
            cohort_rows.append(
                {
                    "country": country,
                    "site_id": site["site_id"],
                    "site_name": site["site_name"],
                    "candidate_samples": len(site["candidate_sample_ids"]),
                    "candidate_age_bins": ";".join(site["candidate_bin_ids"]),
                    "coordinate_source": "Neotoma site geometry centroid (WGS84)",
                    "dataset_ids": ";".join(sorted(site["dataset_details"])),
                    "dataset_names": ";".join(
                        str(detail["dataset_name"] or "")
                        for _, detail in sorted(site["dataset_details"].items())
                    ),
                    "dataset_dois": ";".join(
                        doi
                        for _, detail in sorted(site["dataset_details"].items())
                        for doi in detail["source_dois"]
                    ),
                    "contributors": ";".join(
                        contributor
                        for _, detail in sorted(site["dataset_details"].items())
                        for contributor in detail["contributors"]
                    ),
                }
            )
    _csv_write(workdir / "cohort.csv", cohort_rows)
    _publish_results(
        publish_dir,
        workdir,
        stats,
        coverage_rows,
        training_source_rows,
        scores,
        prediction_payloads,
        prediction_hashes,
        input_manifest,
        target_metadata,
        prediction_capture_origin=origin,
    )
    print(
        json.dumps(
            {
                "scored_rows": len(scores),
                "country_method_summary": stats,
                "published_to": str(publish_dir),
            },
            indent=2,
        )
    )


def _publish_results(
    publish_dir: Path,
    workdir: Path,
    stats: list[dict[str, Any]],
    coverage_rows: list[dict[str, Any]],
    training_source_rows: list[dict[str, Any]],
    scores: list[dict[str, Any]],
    predictions: dict[str, dict[str, Any]],
    prediction_hashes: dict[str, str],
    input_manifest: dict[str, Any],
    target_metadata: dict[str, Any],
    *,
    prediction_capture_origin: str,
) -> None:
    publish_dir.mkdir(parents=True, exist_ok=True)
    for name in (
        "scores.csv",
        "site-scores.csv",
        "coverage.csv",
        "training-sources.csv",
        "predictions.csv",
        "cohort.csv",
    ):
        (publish_dir / name).write_bytes((workdir / name).read_bytes())
    for country in COUNTRIES:
        path = publish_dir / f"predictions-{country}.json"
        _json_write(path, predictions[country])
    cohort_counts = {
        country: {
            "candidate_samples": target_metadata[country]["candidate_samples"],
            "candidate_sites": len(target_metadata[country]["sites"]),
        }
        for country in COUNTRIES
    }
    lines = [
        "# Nordic country-held-out direct-pollen predictions",
        "",
        "This is a prior-exposed exploratory prediction of a closed 16-label, exact-name Neotoma pollen subcomposition. It predicts observed pollen composition; it is not an LRA reconstruction, measured vegetation estimate, or confirmatory test.",
        "",
        "The entire target country is omitted from each prediction's training set. Denmark, Finland and Norway contribute the source-backed physical site groups counted below; Sweden contributes the three previously admitted Neotoma training sites. Targets use selected sample-owned Neotoma ages and site coordinates only. Prediction files are saved and hashed before the scoring command reads held-out count profiles.",
        "",
        "The fixed methods are training mean, nearest site, inverse-distance-squared, and the existing CLR/WGS84 RBF-ridge (half-count smoothing on training cells, median positive training-distance scale, ridge 0.01). They are comparisons, not a Nordic-tuned winner search. No target-country outcome is used to choose taxa: the 16 literal labels are inherited from the earlier Swedish direct-pollen cohort.",
        "",
        "The exact axis is a closed subcomposition. A missing literal Neotoma NISP row is treated as an unreported zero cell under the documented Neotoma count-matrix workflow. All remaining pollen labels are outside the response and are not interpreted as absent vegetation. Coordinates for source polygon geometries use their WGS84 geometric centroids; source point geometries are retained as points.",
        "",
        "| Held-out country | Candidate samples | Candidate sites | Candidate bins | Positive 16-label bins | Predicted bins | Scored bins | Refused bins |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for country in COUNTRIES:
        country_coverage = [row for row in coverage_rows if row["country"] == country]
        candidate_bins = sum(
            row["candidate_age_count_bins"] for row in country_coverage
        )
        eligible_bins = sum(
            row["positive_closed_taxon_bins"] for row in country_coverage
        )
        predicted_bins = sum(row["predicted_bins"] for row in country_coverage)
        scored_bins = sum(row["scored_bins"] for row in country_coverage)
        refused_bins = candidate_bins - scored_bins
        lines.append(
            f"| {country} | {cohort_counts[country]['candidate_samples']} | {cohort_counts[country]['candidate_sites']} | {candidate_bins} | {eligible_bins} | {predicted_bins} | {scored_bins} | {refused_bins} |"
        )
    lines.extend(
        [
            "",
            "| Country | Method | Attempted predictions | Scored bins | Scored sites | Site-macro MAE | Site-macro Hellinger |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in stats:
        mae = (
            "—"
            if row["site_macro_mae_fraction"] is None
            else f"{row['site_macro_mae_fraction']:.6f}"
        )
        hellinger = (
            "—"
            if row["site_macro_hellinger"] is None
            else f"{row['site_macro_hellinger']:.6f}"
        )
        lines.append(
            f"| {row['country']} | {row['method']} | {row['attempted_predictions']} | {row['scored_bins']} | {row['scored_sites']} | {mae} | {hellinger} |"
        )
    baseline_rows = [
        row
        for payload in predictions.values()
        for row in payload["predictions"]
        if row["method"] in BASELINE_METHODS
    ]
    with_contributors = sum("baseline_contributors" in row for row in baseline_rows)
    lines.extend(
        [
            "",
            "## Baseline contributors",
            "",
            f"The country prediction JSON files contain captured contributor records for {with_contributors} of {len(baseline_rows)} baseline predictions. Where present, each record retains selected group and site IDs, the represented unnormalized coefficients and their denominator, the closed input compositions, and the target distances. A zero coefficient remains visible even when a selected weight underflows. Training-mean distances are contextual and were not used in its calculation.",
            "",
            "These are computational contributors to the represented pollen baseline, not causal ecological influence or an effective sample size. Their presence alone is not an independent reconstruction or numerical error bound. The ridge model is not described as a weighted mixture. Historical prediction files may predate contributor capture.",
        ]
    )
    lines.extend(
        [
            "",
            "Site-macro scores average bins within each physical site and then weight sites equally within country. Denmark has one physical site group and cannot estimate between-site Danish variation. Country-held-out scores are descriptive transfer results from this captured EPD subset, not evidence for all Nordic landscapes or all time periods. `coverage.csv` retains site-level age/count candidate bins and separates positive closed-axis outcomes, predicted bins, scored bins, empty/refused target outcomes, and eligible bins without a prediction.",
            "",
            "## Source and limits",
            "",
            "The Danish, Finnish, Norwegian and Swedish cohorts come from European Pollen Database datasets distributed through Neotoma. The [Neotoma source review](../../../../public/pollenomics-data/sources/neotoma.md) records EPD reuse under CC BY 4.0 with Neotoma, EPD, and original investigator attribution. Dataset identifiers, DOIs, and contributors are retained in `cohort.csv` and `training-sources.csv`. No PPE, fall-speed, basin-area, or vegetation-reference assumption is needed for observed-pollen prediction; those inputs remain blocked for LRA and measured-vegetation claims.",
            "",
            "All selected candidates have one source-owned comparable sample-age claim after the declared chronology rule: when several comparable claims exist, use the unique source-flagged default for its age type; otherwise refuse the sample. Neotoma permits one default chronology per age type, so a radiocarbon and a calibrated chronology can both be flagged without contradicting each other ([Neotoma chronology manual](https://open.neotomadb.org/manual/chronology-age-related-tables-1.html)). The corrected source projection removes false cross-age-type conflicts while retaining genuine same-age-type conflicts. Sample age type labels remain in the input profiles. Source uncertainty bounds vary by record and are not propagated into the exploratory fixed 500-year bins.",
            "",
            "Target bins lacking two positive-count training sites, bins with no positive count on the fixed 16-label axis, and predictions without target outcomes remain unscored; the CSV files retain the actual prediction and scoring denominators. Spatial coordinates from polygon geometry centroids are approximate source locations. No independent vegetation truth was used.",
            "",
            "## Reproduction",
            "",
            "From the repository root, run `PYTHONPATH=packages/bijux-pollenomics/src:packages/bijux-pollenomics-dev/src .venv/bin/python -m bijux_pollenomics_dev.source_completion.nordic_direct_pollen prepare --relational-root data/neotoma/relational --raw-root data/neotoma/raw/neotoma_pollen_dataset_downloads --workdir artifacts/nordic-direct-pollen`, then run `predict` separately for `DK`, `FI` and `NO`, then run `score` with `--relational-root data/neotoma/relational --workdir artifacts/nordic-direct-pollen --publish-dir docs/report/regions/nordic/direct-pollen`. The prediction commands do not read the held-out outcome inputs. Input and prediction hashes are retained in `manifest.json`.",
            "",
        ]
    )
    report_path = publish_dir / "RESULTS.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    _json_write(
        publish_dir / "manifest.json",
        {
            "schema_version": "nordic-direct-pollen-results.v1",
            "source_snapshot_id": SOURCE_SNAPSHOT,
            "prediction_capture_origin": prediction_capture_origin,
            "input_identity": input_manifest,
            "prediction_sha256": prediction_hashes,
            "scores_sha256": _sha(publish_dir / "scores.csv"),
            "site_scores_sha256": _sha(publish_dir / "site-scores.csv"),
            "coverage_sha256": _sha(publish_dir / "coverage.csv"),
            "training_sources_sha256": _sha(publish_dir / "training-sources.csv"),
            "prediction_table_sha256": _sha(publish_dir / "predictions.csv"),
            "cohort_sha256": _sha(publish_dir / "cohort.csv"),
            "results_sha256": _sha(report_path),
            "prediction_counts": {
                country: len(predictions[country]["predictions"])
                for country in COUNTRIES
            },
            "scored_rows": len(scores),
        },
    )


def main() -> None:
    """Run a source-bound, country-held-out comparison of observed pollen counts."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--relational-root", type=Path, required=True)
    prepare_parser.add_argument("--raw-root", type=Path, required=True)
    prepare_parser.add_argument("--workdir", type=Path, required=True)
    predict_parser = commands.add_parser("predict")
    predict_parser.add_argument("--country", choices=COUNTRIES, required=True)
    predict_parser.add_argument("--workdir", type=Path, required=True)
    score_parser = commands.add_parser("score")
    score_parser.add_argument("--relational-root", type=Path, required=True)
    score_parser.add_argument("--workdir", type=Path, required=True)
    score_parser.add_argument("--publish-dir", type=Path, required=True)
    score_parser.add_argument("--retained-correspondence", type=Path)
    score_parser.add_argument("--stage-custody", type=json.loads)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.relational_root, args.raw_root, args.workdir)
    elif args.command == "predict":
        predict_country(args.workdir, args.country)
    else:
        score(
            args.relational_root,
            args.workdir,
            args.publish_dir,
            retained_correspondence=args.retained_correspondence,
            stage_custody=args.stage_custody,
        )


if __name__ == "__main__":
    main()
