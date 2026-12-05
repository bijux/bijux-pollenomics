"""LandClim point evidence for governed boundary review."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
import json
from pathlib import Path
from zipfile import BadZipFile

from ......config import NORDIC_BBOX
from ......core.geospatial.geojson import feature_list
from ......core.text import clean_optional_text
from .....intake.workbooks import read_xlsx_sheet_rows
from .....contracts.models import ContextPointRecord
from ....landclim.sites import (
    landclim_i_site_records,
    landclim_ii_site_records,
    marquer_site_records,
    parse_coordinate,
    read_landclim_i_site_rows,
    value_from_row,
)
from ...store import load_repository_country_boundaries
from ..models import JsonObject, PointEvidence
from ..serialization import _optional_text, _read_json_object, _required_text
from .records import _artifact_records, _lineage, _point_feature, _popup_value


_DATASET_SOURCES = {
    "900966": ("marquer_2017_reveals_taxa_grid_cells.xlsx", "Metadata"),
    "897303": ("landclim_i_land_cover_types.xlsx", "SiteData"),
    "937075": ("landclim_ii_site_metadata.xlsx", "LANDCLIMII metadata file"),
}


def _declared_site_source(
    properties: Mapping[str, object], record_id: str
) -> tuple[Path, str]:
    dataset, separator, source_id = record_id.partition(":")
    if not separator or not source_id or dataset not in _DATASET_SOURCES:
        raise ValueError("LandClim site dataset identity is unsupported")
    filename, sheet = _DATASET_SOURCES[dataset]
    path = Path("data/landclim/raw") / filename
    locator_value = (
        source_id
        if dataset == "937075"
        else _required_text(properties.get("name"), "LandClim site name")
    )
    locator = f"{sheet}:{locator_value}"
    semantics = properties.get("temporal_semantics")
    if (
        properties.get("source_url") != f"https://doi.org/10.1594/PANGAEA.{dataset}"
        or not isinstance(semantics, Mapping)
        or semantics.get("provenance_path") != path.as_posix()
        or semantics.get("provenance_locator") != locator
    ):
        raise ValueError("LandClim site source declaration conflicts with its identity")
    return (
        path,
        f"{sheet}[derived_record_id={json.dumps(record_id, ensure_ascii=False)}]",
    )


def _source_identity_counts(dataset: str, path: Path) -> Counter[str]:
    """Count derived identities across the complete source sheet, before selection."""
    identities: Counter[str] = Counter()
    if dataset == "900966":
        rows = read_xlsx_sheet_rows(path, "Metadata")
        grid = ""
        for row in rows[1:]:
            if len(row) < 8:
                continue
            if row[0]:
                grid = row[0].replace("-", "").strip()
            identities[f"900966:{grid}:{clean_optional_text(row[1])}"] += 1
    elif dataset == "897303":
        rows = read_landclim_i_site_rows(path)
        for row in rows[2:]:
            if len(row) < 8 or not clean_optional_text(row[1]):
                continue
            latitude = parse_coordinate(row[3], axis="latitude")
            longitude = parse_coordinate(row[4], axis="longitude")
            if latitude is not None and longitude is not None:
                identities[
                    f"897303:{clean_optional_text(row[1])}:{latitude:.6f}:{longitude:.6f}"
                ] += 1
    else:
        rows = read_xlsx_sheet_rows(path, "LANDCLIMII metadata file")
        index = {name: position for position, name in enumerate(rows[0])}
        for row in rows[1:]:
            identities[f"937075:{value_from_row(row, index, 'csvfilename')}"] += 1
    return identities


def _load_landclim_points(
    root: Path,
) -> tuple[str, list[PointEvidence], list[JsonObject]]:
    normalized_path = Path(
        "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
    )
    source_paths: set[Path] = set()
    initial_artifacts = {
        normalized_path: _artifact_records(root, (normalized_path,))[0]
    }
    normalized = _read_json_object(root / normalized_path)
    points: list[PointEvidence] = []
    selected_sources: dict[str, dict[str, list[ContextPointRecord]]] = {}
    source_identity_counts: dict[str, Counter[str]] = {}
    boundaries = None
    for index, feature in enumerate(feature_list(normalized)):
        properties, longitude, latitude = _point_feature(feature, "LandClim")
        record_id = _required_text(properties.get("record_id"), "LandClim record ID")
        raw_path, locator = _declared_site_source(properties, record_id)
        dataset = record_id.partition(":")[0]
        if dataset not in selected_sources:
            if boundaries is None:
                boundaries = load_repository_country_boundaries(root / "data")
            try:
                initial_artifacts[raw_path] = _artifact_records(root, (raw_path,))[0]
                source_identity_counts[dataset] = _source_identity_counts(
                    dataset, root / raw_path
                )
                if dataset == "900966":
                    source_records = marquer_site_records(
                        root / raw_path, NORDIC_BBOX, boundaries
                    )
                elif dataset == "897303":
                    source_records = landclim_i_site_records(
                        root / raw_path, NORDIC_BBOX, boundaries
                    )
                else:
                    source_records = landclim_ii_site_records(
                        root / raw_path, NORDIC_BBOX, boundaries
                    )
            except (OSError, KeyError, ValueError, BadZipFile) as error:
                raise ValueError(
                    f"LandClim source workbook is invalid: {raw_path}"
                ) from error
            matches: dict[str, list[ContextPointRecord]] = {}
            for source_record in source_records:
                matches.setdefault(source_record.record_id, []).append(source_record)
            selected_sources[dataset] = matches
        if source_identity_counts[dataset][record_id] != 1:
            raise ValueError(
                "LandClim source identity is missing or ambiguous in its workbook"
            )
        candidates = selected_sources[dataset].get(record_id, [])
        candidate = candidates[0] if len(candidates) == 1 else None
        if (
            candidate is None
            or candidate.name != properties.get("name")
            or candidate.country != properties.get("country")
            or candidate.latitude != latitude
            or candidate.longitude != longitude
        ):
            if dataset == "897303":
                raise ValueError(
                    "LandClim I site does not match exactly one selected LCT workbook record"
                )
            raise ValueError(
                "LandClim site does not match exactly one selected workbook record"
            )
        source_paths.add(raw_path)
        raw_country = _popup_value(properties, "Reported country")
        points.append(
            PointEvidence(
                source_family="landclim",
                source_scope="four_country_expected",
                source_record_id=f"landclim:site-sequence:{record_id}",
                longitude=longitude,
                latitude=latitude,
                raw_country=raw_country,
                published_country=_optional_text(properties.get("country")),
                lineage=(
                    _lineage(normalized_path, f"features[{index}]", "point_record"),
                    _lineage(
                        raw_path,
                        locator,
                        "source_native_workbook",
                    ),
                ),
            )
        )
    paths = (normalized_path, *sorted(source_paths))
    artifacts = _artifact_records(root, paths)
    if any(
        initial_artifacts[path] != record
        for path, record in zip(paths, artifacts, strict=True)
    ):
        raise ValueError("LandClim source bytes changed during boundary review")
    return ("landclim", points, artifacts)
