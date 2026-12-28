"""Replay the current site inventory against its receipt-bound workbook rows."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from .....config import NORDIC_BBOX
from .....core.files import write_json
from .....core.filesystem import read_regular_file
from ....contracts.models import ContextPointRecord
from ....exports.context_points import (
    context_points_geojson,
    write_context_points_csv,
    write_context_points_geojson,
)
from ...boundaries.store import load_repository_country_boundaries
from ..publication_rows import WORKSHEETS
from ..site_artifacts import (
    LANDCLIM_SITE_INVENTORY_CSV,
    LANDCLIM_SITE_INVENTORY_GEOJSON,
    LANDCLIM_SITE_INVENTORY_REVIEW,
    site_inventory_review,
)
from ..sites import build_landclim_site_records
from .receipt.validation import object_rows, validate_landclim_raw_receipt


@dataclass(frozen=True)
class SiteInventory:
    """Records and the exact reviewed bytes that can be staged for rendering."""

    records: list[ContextPointRecord]
    geojson: dict[str, object]
    geojson_bytes: bytes


def build_repository_site_inventory(
    data_root: Path,
) -> tuple[list[ContextPointRecord], list[dict[str, object]]]:
    """Project the declared source edition and check the bytes actually decoded."""
    raw = data_root / "landclim" / "raw"
    receipt = validate_landclim_raw_receipt(raw)
    paths = {filename: raw / filename for _, filename, _, _ in WORKSHEETS}
    expected = {
        f"data/landclim/raw/{asset['filename']}": asset["sha256"]
        for asset in object_rows(receipt.get("assets"), field_name="assets")
        if asset["filename"] in paths
    }
    dispositions: list[dict[str, object]] = []
    records = build_landclim_site_records(
        paths,
        NORDIC_BBOX,
        load_repository_country_boundaries(data_root),
        coordinate_dispositions=dispositions,
    )
    owners = [item["owner"] for item in dispositions]
    for record in records:
        assert record.source_record is not None
        row_owners = record.source_record["landclim_workbook_rows"]
        assert isinstance(row_owners, list)
        owners.extend(row_owners)
    represented = set()
    for owner in owners:
        assert isinstance(owner, dict)
        if owner["sha256"] != expected.get(owner["path"]):
            raise ValueError("LandClim site workbook edition changed during projection")
        represented.add(owner["path"])
    if represented != expected.keys() or validate_landclim_raw_receipt(raw) != receipt:
        raise ValueError("LandClim site workbook edition changed during projection")
    return records, dispositions


def read_repository_site_inventory(data_root: Path) -> SiteInventory:
    """Accept and retain the same current GeoJSON bytes reconstructed from source."""
    data_root = data_root.resolve(strict=True)
    path = LANDCLIM_SITE_INVENTORY_GEOJSON.path_under(data_root)
    review = LANDCLIM_SITE_INVENTORY_REVIEW.path_under(data_root)
    raw_features = read_regular_file(path, max_bytes=16 * 1024**2)
    raw_review = read_regular_file(review, max_bytes=1024**2)
    records, dispositions = build_repository_site_inventory(data_root)
    geojson = context_points_geojson(records)
    if raw_features != _product_bytes(geojson) or raw_review != _product_bytes(
        site_inventory_review(records, NORDIC_BBOX, dispositions)
    ):
        raise ValueError("Current LandClim site inventory differs from its source rows")
    return SiteInventory(records, geojson, raw_features)


def _product_bytes(payload: dict[str, object]) -> bytes:
    return json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False).encode(
        "utf-8"
    )


def materialize_landclim_site_inventory(data_root: Path) -> tuple[Path, Path, Path]:
    """Publish current site context and coordinate dispositions from the raw receipt."""
    data_root = Path(data_root)
    records, dispositions = build_repository_site_inventory(data_root)
    return publish_site_inventory(
        data_root / "landclim", records, NORDIC_BBOX, dispositions
    )


def publish_site_inventory(
    output_root: Path,
    site_records: list[ContextPointRecord],
    bbox: tuple[float, float, float, float],
    coordinate_dispositions: list[dict[str, object]],
) -> tuple[Path, Path, Path]:
    """Write the current site inventory and its coordinate review together."""
    sites_csv = LANDCLIM_SITE_INVENTORY_CSV.source_path_under(output_root)
    sites_geojson = LANDCLIM_SITE_INVENTORY_GEOJSON.source_path_under(output_root)
    review = LANDCLIM_SITE_INVENTORY_REVIEW.source_path_under(output_root)
    sites_csv.parent.mkdir(parents=True, exist_ok=True)
    review.parent.mkdir(parents=True, exist_ok=True)
    write_context_points_csv(sites_csv, site_records)
    write_json(
        review, site_inventory_review(site_records, bbox, coordinate_dispositions)
    )
    write_context_points_geojson(sites_geojson, site_records)
    return sites_csv, sites_geojson, review
