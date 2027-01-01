"""Trace observed Swedish pollen sites into published LandClim grid metadata."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any, cast

from bijux_pollenomics.analysis.fieldwork.land_use.inputs import (
    target_landclim_features,
)
from bijux_pollenomics.analysis.fieldwork.land_use.models import GOVERNED_NAMED_TARGETS
from bijux_pollenomics.analysis.fieldwork.land_use.spatial import (
    polygon_contains,
    require_unique_grid_windows,
)
from bijux_pollenomics.collection.sources.landclim.catalog import (
    time_window_from_tw_filename,
)
from bijux_pollenomics.core.geospatial.distance import haversine_km

COHORT = Path("docs/report/pollen-reconstruction/swedish-direct-pollen/cohort.csv")
SITES = Path("data/landclim/normalized/nordic_pollen_site_sequences.geojson")
SYNTHESIS = Path("docs/report/countries/sweden/sweden_land_use_synthesis_v66.csv")
MODELED_WINDOWS = Path(
    "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson"
)
_REQUIRED_SITE_LABELS = (
    "Pollen samples",
    "Sequence file",
    "LCGRID_ID",
    "Access posture",
)


# These IDs name the declared direct-pollen cohort; the grid join does not
# authenticate individual pollen samples or establish independent validation.
EXPECTED_COHORT = {
    "ABBO": (19913, 13338, "Abborrtjärnen"),
    "BUS": (53995, 28869, "Bussjösjön"),
    "BOKE": (54001, 28872, "Bökesjön"),
}
NAMED_LAKE_RECORDS = frozenset({"937075:BUS", "937075:BOKE"})


def _declared_windows() -> set[tuple[int, int]]:
    """Use the published LandClim II window declarations, not projected rows."""
    result = set()
    for index in range(1, 26):
        label = time_window_from_tw_filename(f"TW{index}.csv").removesuffix(" BP")
        younger, older = label.split("-", 1)
        result.add((int(younger), int(older)))
    return result


def _distance_km(lat_a: float, lon_a: float, lat_b: float, lon_b: float) -> float:
    return haversine_km(
        latitude_a=lat_a, longitude_a=lon_a, latitude_b=lat_b, longitude_b=lon_b
    )


def _axis(value: object, field: str, limit: int) -> float:
    if isinstance(value, str):
        value = float(value)
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not -limit <= value <= limit
    ):
        raise ValueError(f"Swedish lineage has an invalid {field} coordinate")
    return float(value)


def _site_point(latitude: object, longitude: object) -> tuple[float, float]:
    return _axis(latitude, "latitude", 90), _axis(longitude, "longitude", 180)


def _count(value: object, field: str) -> int:
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        return int(value)
    raise ValueError(f"Swedish lineage requires an unsigned integer for {field}")


def _site_popup(rows: list[dict[str, Any]]) -> dict[str, Any]:
    popup = {}
    for label in _REQUIRED_SITE_LABELS:
        values = [row["value"] for row in rows if row["label"] == label]
        if len(values) != 1:
            raise ValueError(f"LandClim site popup requires exactly one {label} field")
        popup[label] = values[0]
    return popup


def _modeled_target_rows(
    rows: list[dict[str, str]], features: list[dict[str, Any]]
) -> dict[str, dict[str, str]]:
    targets = {target.requested_name: target for target in GOVERNED_NAMED_TARGETS}
    expected: dict[tuple[str, int, int], tuple[str, str]] = {}
    for name, target in targets.items():
        selected = target_landclim_features(
            target, features, dataset_id="937075", contains=polygon_contains
        )
        require_unique_grid_windows(target, selected)
        for feature in selected:
            properties = feature["properties"]
            if not isinstance(properties, dict):
                raise ValueError(f"LandClim window properties are malformed: {name}")
            key = (
                name,
                _count(properties["time_start_bp"], "LandClim younger boundary"),
                _count(properties["time_end_bp"], "LandClim older boundary"),
            )
            grid = properties["parent_grid_record_id"]
            record = properties["record_id"]
            if not isinstance(grid, str) or not isinstance(record, str):
                raise ValueError(f"LandClim window requires source identities: {key}")
            if record != f"937075:{grid}:{key[1]}-{key[2]}-bp":
                raise ValueError(
                    f"LandClim window record identity differs from grid and bounds: {key}"
                )
            expected[key] = (grid, record)
        if {
            (key[1], key[2]) for key in expected if key[0] == name
        } != _declared_windows():
            raise ValueError(f"LandClim source window roster is incomplete: {name}")
    seen: set[tuple[str, int, int]] = set()
    by_target: dict[str, dict[str, str]] = {}
    for row in rows:
        name = row["target_name"]
        key = (
            name,
            _count(row["time_start_bp"], "younger window boundary"),
            _count(row["time_end_bp"], "older window boundary"),
        )
        if key in seen:
            raise ValueError(f"Swedish synthesis repeats a target/window: {key}")
        source = (row["landclim_grid_record_id"], row["landclim_record_id"])
        if key not in expected or source != expected[key]:
            raise ValueError(
                f"Swedish synthesis target/window differs from LandClim: {key}"
            )
        target = targets[name]
        if _site_point(row["latitude"], row["longitude"]) != (
            target.latitude,
            target.longitude,
        ):
            raise ValueError(f"Swedish synthesis target coordinates differ: {name}")
        seen.add(key)
        by_target.setdefault(name, row)
    if seen != set(expected) or by_target.keys() != targets.keys():
        raise ValueError("Swedish synthesis omits a governed target or source window")
    return by_target


def publish(repository: Path, output: Path) -> dict[str, Any]:
    """Report exact metadata overlaps without asserting sample-level identity."""
    repository = repository.resolve()
    cohort_path, sites_path, synthesis_path = (
        repository / COHORT,
        repository / SITES,
        repository / SYNTHESIS,
    )
    modeled_path = repository / MODELED_WINDOWS
    paths = (cohort_path, sites_path, synthesis_path, modeled_path)
    source_bytes = {path: path.read_bytes() for path in paths}
    cohort = list(
        csv.DictReader(
            io.StringIO(source_bytes[cohort_path].decode("utf-8"), newline="")
        )
    )
    site_features = json.loads(source_bytes[sites_path])["features"]
    synthesis = list(
        csv.DictReader(
            io.StringIO(source_bytes[synthesis_path].decode("utf-8"), newline="")
        )
    )
    actual_cohort = {
        row["collection_unit"]: (
            int(row["neotoma_dataset_id"]),
            int(row["neotoma_site_id"]),
            row["site"],
        )
        for row in cohort
    }
    if len(cohort) != len(actual_cohort) or actual_cohort != EXPECTED_COHORT:
        raise ValueError("Swedish cohort identities changed")
    features: dict[str, Any] = {}
    for feature in site_features:
        record = feature["properties"]["record_id"]
        if record.startswith("937075:"):
            if record in features:
                raise ValueError(f"LandClim site metadata repeats an owner: {record}")
            features[record] = feature
    sites: list[dict[str, object]] = []
    coordinates: dict[int, tuple[float, float]] = {}
    for row in cohort:
        key = f"937075:{row['collection_unit'].replace('ABBO', 'ABB')}"
        feature = features[key]
        properties = feature["properties"]
        popup = _site_popup(properties["popup_rows"])
        geometry = feature["geometry"]
        if geometry.get("type") != "Point":
            raise ValueError(f"LandClim site requires a point geometry: {key}")
        lon, lat = geometry["coordinates"]
        if type(lon) not in (int, float) or type(lat) not in (int, float):
            raise ValueError(f"LandClim site requires numeric point coordinates: {key}")
        site_id = int(row["neotoma_site_id"])
        centre = _site_point(row["latitude_wgs84"], row["longitude_wgs84"])
        coordinates[site_id] = centre
        distance = _distance_km(*centre, *_site_point(lat, lon))
        sample_count = _count(row["sample_count"], "Neotoma sample count")
        matching_count = (
            _count(popup["Pollen samples"], "LandClim pollen samples") == sample_count
        )
        if not matching_count or distance > 0.001 or popup["Sequence file"] != key[7:]:
            raise ValueError(f"LandClim/Neotoma site metadata mismatch: {key}")
        sites.append(
            {
                "neotoma_site_id": int(row["neotoma_site_id"]),
                "neotoma_dataset_id": int(row["neotoma_dataset_id"]),
                "landclim_record_id": key,
                "site": row["site"],
                "sample_count_each": sample_count,
                "coordinate_distance_km": round(distance, 6),
                "landclim_grid_record_id": _count(
                    popup["LCGRID_ID"], "LandClim grid identity"
                ),
                "landclim_access_marker": popup["Access posture"],
                "conclusion": "same_site_metadata_not_authenticated_sample_identity",
            }
        )
    by_target = _modeled_target_rows(
        synthesis, json.loads(source_bytes[modeled_path])["features"]
    )
    targets: list[dict[str, object]] = []
    for name, row in sorted(by_target.items()):
        grid = int(row["landclim_grid_record_id"])
        matching = [site for site in sites if site["landclim_grid_record_id"] == grid]
        targets.append(
            {
                "target": name,
                "landclim_grid_record_id": grid,
                "shared_input_site_records": [
                    site["landclim_record_id"] for site in matching
                ],
                "distances_to_matching_sites_km": {
                    str(site["landclim_record_id"]): round(
                        _distance_km(
                            *_site_point(row["latitude"], row["longitude"]),
                            *coordinates[cast(int, site["neotoma_site_id"])],
                        ),
                        3,
                    )
                    for site in matching
                },
                "independent_model_validation": (
                    "unestablished_input_reuse_risk" if matching else "unassessed"
                ),
            }
        )
    shared_count = sum(
        NAMED_LAKE_RECORDS.issubset(
            cast(list[str], target["shared_input_site_records"])
        )
        for target in targets
    )
    if shared_count != 5:
        raise ValueError("BUS/BOKE shared-grid lineage requires new review")
    report: dict[str, Any] = {
        "schema_version": "swedish-pollen-landclim-input-lineage.v1",
        "question": "Can the current southern Sweden LandClim model rows independently validate the Swedish Neotoma pollen sites?",
        "answer": "No independent validation is established: the LandClim metadata place the matching BUS and BOKE site records in the grid used by five synthesis targets. Exact sample-level reuse and model influence require separate source proof.",
        "matched_site_count": len(sites),
        "target_count": len(targets),
        "targets_sharing_bus_boke_grid": shared_count,
        "sites": sites,
        "targets": targets,
        "source_roles": {
            "neotoma": "observed pollen site/count metadata",
            "landclim_sites": "published model input site metadata; not independently measured vegetation",
            "synthesis": "modeled cover by published grid/time window",
        },
        "inputs": [
            {
                "path": str(path.relative_to(repository)),
                "sha256": hashlib.sha256(source_bytes[path]).hexdigest(),
            }
            for path in paths
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    """Run the CLI to trace observed Swedish pollen sites into published LandClim grid metadata."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(publish(args.repository, args.output), ensure_ascii=False))


if __name__ == "__main__":
    main()
