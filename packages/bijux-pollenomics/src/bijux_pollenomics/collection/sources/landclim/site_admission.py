"""Admission of current LandClim site metadata to public maps."""

from __future__ import annotations

import re

from .catalog import LANDCLIM_DATASET_METADATA
from .sites import landclim_site_temporal_semantics

_MARQUER_POPUP_LABELS = {
    "Dataset",
    "DOI",
    "Country",
    "Grid group",
    "Site type",
    "Elevation",
    "Site area (ha)",
    "Age/depth model",
    "Ages for age/depth model",
    "Record count scope",
    "Sequence chronology",
}


def _marquer_source_locator(
    source_record: object, historical: str, expected_path: str
) -> str | None:
    if source_record is None:
        return historical
    if not isinstance(source_record, dict) or set(source_record) != {
        "landclim_workbook_rows"
    }:
        return None
    owners = source_record["landclim_workbook_rows"]
    if (
        not isinstance(owners, list)
        or len(owners) != 1
        or not isinstance(owners[0], dict)
    ):
        return None
    owner = owners[0]
    row = owner.get("row")
    digest = owner.get("sha256")
    if (
        set(owner) != {"path", "sha256", "sheet", "row"}
        or owner.get("path") != expected_path
        or owner.get("sheet") != "Metadata"
        or type(row) is not int
        or row < 2
        or not isinstance(digest, str)
        or re.fullmatch(r"[0-9a-f]{64}", digest) is None
    ):
        return None
    return f"Metadata!{row}"


def validate_marquer_site_map_record(
    properties: dict[str, object], *, layer_key: str
) -> None:
    """Refuse site claims outside the current metadata-only producer contract.

    This is an admission check, not verification of the workbook or its custody.
    A future source of per-site chronology requires a corresponding contract.
    """
    record_id = properties.get("record_id")
    name = properties.get("name")
    semantics = properties.get("temporal_semantics")
    historical = f"Metadata:{name}"
    path = "data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx"
    locator = _marquer_source_locator(properties.get("source_record"), historical, path)
    expected = landclim_site_temporal_semantics(
        dataset_id="900966",
        interval=None,
        summary_label="",
        provenance_locator=locator or historical,
    )
    rows = properties.get("popup_rows")
    raw_rows = rows
    popup: dict[str, str] = {}
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                break
            label, value = row.get("label"), row.get("value")
            if (
                not isinstance(label, str)
                or not isinstance(value, str)
                or label in popup
            ):
                break
            popup[label] = value
        else:
            rows = None
    metadata = LANDCLIM_DATASET_METADATA["900966"]
    source_signals = (
        isinstance(record_id, str) and record_id.startswith("900966:"),
        properties.get("dataset_id") == "900966",
        properties.get("source_url") == metadata["doi"],
        isinstance(semantics, dict)
        and semantics.get("provenance_path") == expected["provenance_path"],
        isinstance(raw_rows, list)
        and any(
            isinstance(row, dict)
            and (
                (row.get("label") == "DOI" and row.get("value") == metadata["doi"])
                or (
                    row.get("label") == "Dataset"
                    and row.get("value") == metadata["label"]
                )
            )
            for row in raw_rows
        ),
    )
    if not any(source_signals):
        return
    parts = record_id.split(":", 2) if isinstance(record_id, str) else []
    grid = parts[1] if len(parts) == 3 else None
    valid = (
        locator is not None
        and isinstance(name, str)
        and bool(name.strip())
        and len(parts) == 3
        and parts[0] == "900966"
        and parts[2] == name
        and layer_key == "landclim-sites"
        and properties.get("layer_key") == layer_key
        and properties.get("dataset_id", "900966") == "900966"
        and properties.get("source") == "LandClim"
        and properties.get("source_url") == metadata["doi"]
        and type(properties.get("record_count")) is int
        and properties.get("record_count") == 1
        and all(
            properties.get(key) is None
            for key in ("time_start_bp", "time_end_bp", "time_mean_bp", "time_year_bp")
        )
        and properties.get("time_label", "") == ""
        and not any(
            key in properties
            for key in (
                "source_calendar_support",
                "declared_calendar_support",
                "sample_chronologies",
                "sample_chronology",
                "schema_version",
            )
        )
        and isinstance(semantics, dict)
        and all(semantics.get(key) == value for key, value in expected.items())
        and rows is None
        and popup.keys() <= _MARQUER_POPUP_LABELS
        and popup.get("Dataset") == metadata["label"]
        and popup.get("DOI") == metadata["doi"]
        and popup.get("Country") == properties.get("country")
        and isinstance(properties.get("country"), str)
        and bool(properties.get("country"))
        and (popup.get("Grid group") == grid if grid else "Grid group" not in popup)
        and popup.get("Record count scope") == "One site metadata row"
        and popup.get("Sequence chronology") == "Not reported in site metadata"
    )
    if not valid:
        raise ValueError(
            f"Marquer site {record_id!r} does not satisfy the current metadata-only map contract"
        )
