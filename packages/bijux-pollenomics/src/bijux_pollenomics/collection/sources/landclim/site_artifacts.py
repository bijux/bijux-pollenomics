"""Repository paths for source-owned LandClim site inventories."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from ...contracts.artifacts import DataArtifactContract
from ...contracts.models import ContextPointRecord

LANDCLIM_SITE_INVENTORY_CSV = DataArtifactContract(
    source="landclim",
    label="LandClim source-owned site inventory CSV",
    relative_parts=("normalized", "nordic_pollen_site_inventory.csv"),
)
LANDCLIM_SITE_INVENTORY_GEOJSON = DataArtifactContract(
    source="landclim",
    label="LandClim source-owned site inventory GeoJSON",
    relative_parts=("normalized", "nordic_pollen_site_inventory.geojson"),
)
LANDCLIM_SITE_INVENTORY_REVIEW = DataArtifactContract(
    source="landclim",
    label="LandClim site coordinate dispositions",
    relative_parts=("review", "site_inventory.json"),
)


def has_current_site_inventory(data_root: Path) -> bool:
    """Route even partially present current products to the strict reader."""
    paths = (
        contract.path_under(data_root)
        for contract in (
            LANDCLIM_SITE_INVENTORY_CSV,
            LANDCLIM_SITE_INVENTORY_GEOJSON,
            LANDCLIM_SITE_INVENTORY_REVIEW,
        )
    )
    return any(path.exists() or path.is_symlink() for path in paths)


def site_inventory_review(
    records: list[ContextPointRecord],
    bbox: tuple[float, float, float, float],
    coordinate_dispositions: list[dict[str, object]],
) -> dict[str, object]:
    """Account for produced sites and malformed source coordinates separately."""
    return {
        "schema_version": "landclim-site-inventory-review.v1",
        "bounding_box": list(bbox),
        "projected_site_sequences": len(records),
        "projected_by_edition": dict(
            sorted(
                Counter(
                    record.record_id.partition(":")[0] for record in records
                ).items()
            )
        ),
        "coordinate_dispositions": coordinate_dispositions,
    }
