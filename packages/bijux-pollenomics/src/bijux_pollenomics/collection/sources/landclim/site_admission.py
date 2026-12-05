"""Admission of current LandClim site metadata to public maps."""

from __future__ import annotations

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


def validate_marquer_site_map_record(properties: dict[str, object]) -> None:
    """Refuse site claims outside the current metadata-only producer contract.

    This is an admission check, not verification of the workbook or its custody.
    A future source of per-site chronology requires a corresponding contract.
    """
    record_id = properties.get("record_id")
    if properties.get("layer_key") != "landclim-sites" or not (
        isinstance(record_id, str) and record_id.startswith("900966:")
    ):
        return
    name = properties.get("name")
    semantics = properties.get("temporal_semantics")
    expected = landclim_site_temporal_semantics(
        dataset_id="900966",
        interval=None,
        summary_label="",
        provenance_locator=f"Metadata:{name}",
    )
    rows = properties.get("popup_rows")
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
    valid = (
        isinstance(name, str)
        and bool(name.strip())
        and properties.get("source") == "LandClim"
        and properties.get("source_url") == LANDCLIM_DATASET_METADATA["900966"]["doi"]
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
        and popup.get("Record count scope") == "One site metadata row"
        and popup.get("Sequence chronology") == "Not reported in site metadata"
    )
    if not valid:
        raise ValueError(
            f"Marquer site {record_id!r} does not satisfy the current metadata-only map contract"
        )
