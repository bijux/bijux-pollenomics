"""LandClim point evidence for governed boundary review."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from ......config import NORDIC_BBOX
from ......core.geospatial.geojson import feature_list
from .....contracts.models import ContextPointRecord
from ....landclim.sites import landclim_i_site_records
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
    return path, locator


def _load_landclim_points(
    root: Path,
) -> tuple[str, list[PointEvidence], list[JsonObject]]:
    normalized_path = Path(
        "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
    )
    source_paths: set[Path] = set()
    normalized = _read_json_object(root / normalized_path)
    points: list[PointEvidence] = []
    selected_lct: dict[str, ContextPointRecord] | None = None
    for index, feature in enumerate(feature_list(normalized)):
        properties, longitude, latitude = _point_feature(feature, "LandClim")
        record_id = _required_text(properties.get("record_id"), "LandClim record ID")
        raw_path, locator = _declared_site_source(properties, record_id)
        if record_id.startswith("897303:"):
            if selected_lct is None:
                boundaries = load_repository_country_boundaries(root / "data")
                selected_lct = {}
                for source_record in landclim_i_site_records(
                    root / raw_path, NORDIC_BBOX, boundaries
                ):
                    selected_lct.setdefault(source_record.record_id, source_record)
            candidate = selected_lct.get(record_id)
            if (
                candidate is None
                or candidate.name != properties.get("name")
                or candidate.country != properties.get("country")
                or candidate.latitude != latitude
                or candidate.longitude != longitude
            ):
                raise ValueError(
                    "LandClim I site does not match the selected LCT workbook"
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
    return (
        "landclim",
        points,
        _artifact_records(root, (normalized_path, *sorted(source_paths))),
    )
