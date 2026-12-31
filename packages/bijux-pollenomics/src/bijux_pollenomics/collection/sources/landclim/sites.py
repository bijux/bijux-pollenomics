"""Project site-context points from physical LandClim worksheet rows."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from decimal import Decimal, InvalidOperation
import math
from pathlib import Path
import re
from typing import Literal

from ....core.bp_time import (
    build_bp_interval_label,
    mean_bp_year_from_interval,
    merge_bp_intervals,
    parse_bp_window_label,
)
from ....core.temporal_semantics import (
    BpIntervalAdmission,
    admit_bp_interval,
    build_temporal_semantics,
)
from ....core.text import clean_optional_text
from ...contracts.models import ContextPointRecord
from ...intake.bounded_workbooks import read_xlsx_sheet_rows
from ...spatial import classify_country, point_in_bbox
from .catalog import LANDCLIM_DATASET_METADATA
from .site_worksheet import (
    SiteWorksheet,
    marquer_grid_group,
    read_site_worksheet,
    site_row_digest,
    site_windows,
)

__all__ = [
    "LANDCLIM_BASIN_TYPE_LABELS",
    "LANDCLIM_COUNTRY_HINTS",
    "LANDCLIM_SITE_LAYER_KEY",
    "basin_type_label",
    "build_landclim_site_records",
    "landclim_i_site_records",
    "landclim_ii_site_records",
    "landclim_time_windows_interval",
    "parse_coordinate",
    "parse_float",
    "resolve_landclim_country",
    "summarize_time_windows",
]


LANDCLIM_SITE_LAYER_KEY = "landclim-sites"
LANDCLIM_BASIN_TYPE_LABELS = {
    "B": "Bog",
    "L": "Lake",
}
LANDCLIM_COUNTRY_HINTS = {
    "denmark": "Denmark",
    "dnk": "Denmark",
    "fin": "Finland",
    "finland": "Finland",
    "nor": "Norway",
    "norway": "Norway",
    "swe": "Sweden",
    "sweden": "Sweden",
}


def build_landclim_site_records(
    raw_paths: dict[str, Path],
    bbox: tuple[float, float, float, float],
    country_boundaries: Mapping[str, Mapping[str, object]],
    *,
    coordinate_dispositions: list[dict[str, object]] | None = None,
) -> list[ContextPointRecord]:
    """Build all Nordic LandClim pollen-site point records."""
    records_by_id: dict[str, ContextPointRecord] = {}
    for record in [
        *marquer_site_records(
            raw_paths["marquer_2017_reveals_taxa_grid_cells.xlsx"],
            bbox,
            country_boundaries,
        ),
        *landclim_i_site_records(
            raw_paths["landclim_i_land_cover_types.xlsx"],
            bbox,
            country_boundaries,
            coordinate_dispositions=coordinate_dispositions,
        ),
        *landclim_i_site_records(
            raw_paths["landclim_i_plant_functional_types.xlsx"],
            bbox,
            country_boundaries,
            coordinate_dispositions=coordinate_dispositions,
        ),
        *landclim_ii_site_records(
            raw_paths["landclim_ii_site_metadata.xlsx"], bbox, country_boundaries
        ),
    ]:
        previous = records_by_id.get(record.record_id)
        if previous is None:
            records_by_id[record.record_id] = record
        else:
            records_by_id[record.record_id] = _merge_mirrored_site(previous, record)
    return sorted(
        records_by_id.values(),
        key=lambda record: (record.name.casefold(), record.record_id),
    )


def _merge_mirrored_site(
    previous: ContextPointRecord, record: ContextPointRecord
) -> ContextPointRecord:
    # The LCT workbook supplies the deterministic primary locator only after
    # the two distinct workbook owners agree on the literal site evidence.
    left = previous.source_record or {}
    right = record.source_record or {}
    left_rows = left.get("landclim_workbook_rows")
    right_rows = right.get("landclim_workbook_rows")
    if (
        not record.record_id.startswith("897303:")
        or not isinstance(left_rows, list)
        or not isinstance(right_rows, list)
        or len(left_rows) != 1
        or len(right_rows) != 1
        or {Path(left_rows[0]["path"]).name, Path(right_rows[0]["path"]).name}
        != {
            "landclim_i_land_cover_types.xlsx",
            "landclim_i_plant_functional_types.xlsx",
        }
        or left["landclim_source_row_sha256"] != right["landclim_source_row_sha256"]
    ):
        raise ValueError(
            f"Conflicting LandClim sequence rows: {record.record_id}: {left_rows}, {right_rows}"
        )
    primary = (
        previous
        if left_rows[0]["path"].endswith("/landclim_i_land_cover_types.xlsx")
        else record
    )
    assert primary.source_record is not None
    owners = sorted([*left_rows, *right_rows], key=lambda owner: owner["path"])
    return replace(
        primary,
        source_record={**primary.source_record, "landclim_workbook_rows": owners},
    )


def marquer_site_records(
    path: Path,
    bbox: tuple[float, float, float, float],
    country_boundaries: Mapping[str, Mapping[str, object]],
) -> list[ContextPointRecord]:
    """Parse Marquer sites; omit missing coordinates and refuse unsupported ones."""
    worksheet = read_site_worksheet(path, ("Metadata",))
    records: list[ContextPointRecord] = []
    current_grid_group = ""
    for number, cells in worksheet.rows:
        if number <= 1:
            continue
        heading = clean_optional_text(cells.get("A", ""))
        if heading:
            current_grid_group = marquer_grid_group(heading, worksheet.locator(number))
        site_name = clean_optional_text(cells.get("B", ""))
        if not site_name:
            continue
        if not current_grid_group:
            raise ValueError(
                f"Marquer site has no grid group: {worksheet.locator(number)}"
            )
        row = [cells.get(column, "") for column in "ABCDEFGHIJ"]
        latitude = _parse_marquer_coordinate(row[3], axis="latitude")
        longitude = _parse_marquer_coordinate(row[4], axis="longitude")
        if (
            latitude is None
            or longitude is None
            or not point_in_bbox(longitude, latitude, bbox)
        ):
            continue
        country = classify_country(longitude, latitude, country_boundaries)
        if not country:
            continue
        basin_type = clean_optional_text(row[7])
        popup_rows = [
            ("Dataset", LANDCLIM_DATASET_METADATA["900966"]["label"]),
            ("DOI", LANDCLIM_DATASET_METADATA["900966"]["doi"]),
            ("Country", country),
        ]
        if current_grid_group:
            popup_rows.append(("Grid group", current_grid_group))
        if basin_type:
            popup_rows.append(("Site type", basin_type))
        if clean_optional_text(row[5]):
            popup_rows.append(("Elevation", clean_optional_text(row[5])))
        if clean_optional_text(row[6]):
            popup_rows.append(("Site area (ha)", clean_optional_text(row[6])))
        if len(row) > 8 and clean_optional_text(row[8]):
            popup_rows.append(("Age/depth model", clean_optional_text(row[8])))
        if len(row) > 9 and clean_optional_text(row[9]):
            popup_rows.append(("Ages for age/depth model", clean_optional_text(row[9])))
        popup_rows.append(("Record count scope", "One site metadata row"))
        popup_rows.append(("Sequence chronology", "Not reported in site metadata"))
        records.append(
            ContextPointRecord(
                source="LandClim",
                layer_key=LANDCLIM_SITE_LAYER_KEY,
                layer_label="LandClim pollen sites",
                category="Pollen sequence",
                country=country,
                record_id=f"900966:{current_grid_group}:{site_name}",
                name=site_name,
                latitude=latitude,
                longitude=longitude,
                geometry_type="Point",
                subtitle="Pollen site sequences used in LandClim reconstructions",
                description="LandClim I sequence metadata from the Marquer et al. REVEALS taxa workbook.",
                source_url=LANDCLIM_DATASET_METADATA["900966"]["doi"],
                record_count=1,
                temporal_semantics=landclim_site_temporal_semantics(
                    dataset_id="900966",
                    interval=None,
                    summary_label="",
                    provenance_locator=f"{worksheet.sheet}!{number}",
                    provenance_path=f"data/landclim/raw/{worksheet.workbook}",
                ),
                source_record={"landclim_workbook_rows": [worksheet.owner(number)]},
                popup_rows=tuple(popup_rows),
            )
        )
    return records


def landclim_i_site_records(
    path: Path,
    bbox: tuple[float, float, float, float],
    country_boundaries: Mapping[str, Mapping[str, object]],
    *,
    coordinate_dispositions: list[dict[str, object]] | None = None,
    sheet_names: tuple[str, ...] = ("SiteData", "Site Data"),
) -> list[ContextPointRecord]:
    """Resolve the native LandClim I rows and retain only their marked support."""
    worksheet = read_site_worksheet(path, sheet_names)
    windows, columns = site_windows(worksheet)
    records: list[ContextPointRecord] = []
    for number, cells in worksheet.rows:
        site_name = clean_optional_text(cells.get("B", ""))
        if number <= 2 or not site_name:
            continue
        coordinate = _landclim_i_coordinate(
            worksheet, number, cells, bbox, coordinate_dispositions
        )
        if coordinate is None:
            continue
        latitude, longitude = coordinate
        country = resolve_landclim_country(
            longitude=longitude,
            latitude=latitude,
            country_boundaries=country_boundaries,
            reported_country=cells.get("A", ""),
        )
        if not country:
            continue
        if any(
            clean_optional_text(cells.get(column, ""))
            for column in columns - windows.keys()
        ):
            raise ValueError(
                f"LandClim I site has an unlabeled time window: {worksheet.locator(number)}"
            )
        marked = [
            window
            for column, window in windows.items()
            if clean_optional_text(cells.get(column, ""))
        ]
        for window in marked:
            if (
                clean_optional_text(cells[window.column])
                not in LANDCLIM_BASIN_TYPE_LABELS
            ):
                raise ValueError(
                    f"Invalid LandClim I marked window at {worksheet.locator(number)} "
                    f"column {window.column}: {cells[window.column]!r}"
                )
        available_windows = [
            build_bp_interval_label(window.younger_bp, window.older_bp)
            for window in marked
        ]
        time_interval = merge_bp_intervals(
            *((window.younger_bp, window.older_bp) for window in marked)
        )
        time_label = summarize_time_windows(available_windows)
        popup_rows = [
            ("Dataset", LANDCLIM_DATASET_METADATA["897303"]["label"]),
            ("DOI", LANDCLIM_DATASET_METADATA["897303"]["doi"]),
            ("Country", country),
        ]
        basin_windows = []
        for column, window in windows.items():
            label = build_bp_interval_label(window.younger_bp, window.older_bp)
            code = clean_optional_text(cells.get(column, ""))
            category = LANDCLIM_BASIN_TYPE_LABELS.get(code)
            value = f"{code} ({category})" if code else "blank"
            basin_windows.append(f"{label}: {value}")
        if basin_windows:
            popup_rows.append(("Basin type by time window", "; ".join(basin_windows)))
        for column, label in (
            ("A", "Reported country"),
            ("C", "Source archive"),
            ("F", "Elevation"),
            ("G", "Site area (ha)"),
        ):
            value = clean_optional_text(cells.get(column, ""))
            if value:
                popup_rows.append((label, value))
        if available_windows:
            popup_rows.append(("Time windows", ", ".join(available_windows)))
        records.append(
            ContextPointRecord(
                source="LandClim",
                layer_key=LANDCLIM_SITE_LAYER_KEY,
                layer_label="LandClim pollen sites",
                category="Pollen sequence",
                country=country,
                record_id=f"897303:{site_name}:{latitude:.6f}:{longitude:.6f}",
                name=site_name,
                latitude=latitude,
                longitude=longitude,
                geometry_type="Point",
                subtitle="Pollen site sequences used in LandClim reconstructions",
                description="LandClim I site metadata tied to REVEALS PFT and LCT grid outputs.",
                source_url=LANDCLIM_DATASET_METADATA["897303"]["doi"],
                record_count=max(len(available_windows), 1),
                time_start_bp=time_interval[0] if time_interval else None,
                time_end_bp=time_interval[1] if time_interval else None,
                time_mean_bp=mean_bp_year_from_interval(time_interval),
                time_label=time_label,
                temporal_semantics=landclim_site_temporal_semantics(
                    dataset_id="897303",
                    interval=time_interval,
                    summary_label=time_label,
                    provenance_locator=f"{worksheet.sheet}!{number}",
                    provenance_path=f"data/landclim/raw/{worksheet.workbook}",
                    original_labels=tuple(window.label for window in marked),
                    normalized_labels=tuple(available_windows),
                    comparison_note="The displayed age extent encloses the marked source windows. Gaps are not sequence support.",
                ),
                source_record={
                    "landclim_workbook_rows": [worksheet.owner(number)],
                    "landclim_source_row_sha256": site_row_digest(cells, windows),
                    "landclim_marked_windows": [
                        window.support(cells[window.column]) for window in marked
                    ],
                },
                popup_rows=tuple(
                    (label, value) for label, value in popup_rows if value
                ),
            )
        )
    return records


def _landclim_i_coordinate(
    worksheet: SiteWorksheet,
    number: int,
    cells: Mapping[str, str],
    bbox: tuple[float, float, float, float],
    dispositions: list[dict[str, object]] | None,
) -> tuple[float, float] | None:
    latitude = longitude = None
    errors: dict[str, str] = {}
    raw_latitude, raw_longitude = cells.get("D", ""), cells.get("E", "")
    try:
        latitude = parse_coordinate(raw_latitude, axis="latitude")
        if latitude is None and clean_optional_text(raw_latitude):
            errors["latitude"] = "unsupported coordinate"
    except ValueError as error:
        errors["latitude"] = str(error)
    try:
        longitude = parse_coordinate(raw_longitude, axis="longitude")
        if longitude is None and clean_optional_text(raw_longitude):
            errors["longitude"] = "unsupported coordinate"
    except ValueError as error:
        errors["longitude"] = str(error)
    outside = (latitude is not None and not bbox[1] <= latitude <= bbox[3]) or (
        longitude is not None and not bbox[0] <= longitude <= bbox[2]
    )
    if errors:
        if dispositions is not None:
            dispositions.append(
                {
                    "owner": worksheet.owner(number),
                    "site": cells["B"],
                    "reported_country": cells.get("A", ""),
                    "latitude": raw_latitude,
                    "longitude": raw_longitude,
                    "errors": errors,
                    "disposition": "outside_declared_bbox"
                    if outside
                    else "refused_invalid_coordinates",
                }
            )
        elif not outside:
            raise ValueError(
                f"Invalid LandClim I site coordinates at {worksheet.locator(number)}: {errors}"
            )
    if outside or latitude is None or longitude is None:
        return None
    return latitude, longitude


def landclim_ii_site_records(
    path: Path,
    bbox: tuple[float, float, float, float],
    country_boundaries: Mapping[str, Mapping[str, object]],
) -> list[ContextPointRecord]:
    """Parse the LandClim II site metadata workbook into context points."""
    worksheet = read_site_worksheet(path, ("LANDCLIMII metadata file",))
    header = dict(worksheet.rows).get(1)
    if header is None:
        raise ValueError(f"LandClim II site header is missing: {worksheet.locator(1)}")
    index = {name: position for position, name in enumerate(header.values())}
    records: list[ContextPointRecord] = []
    for number, cells in worksheet.rows:
        if number <= 1:
            continue
        row = [cells.get(column, "") for column in header]
        latitude = parse_decimal(row, index, "latdd")
        longitude = parse_decimal(row, index, "londd")
        if (
            latitude is None
            or longitude is None
            or not point_in_bbox(longitude, latitude, bbox)
        ):
            continue
        country = resolve_landclim_country(
            longitude=longitude,
            latitude=latitude,
            country_boundaries=country_boundaries,
            reported_country=value_from_row(row, index, "Country"),
        )
        if not country:
            continue
        source_top_bp = value_from_row(row, index, "TopBP")
        source_bottom_bp = value_from_row(row, index, "BotBP")
        time_admission = _admit_landclim_ii_bounds(source_top_bp, source_bottom_bp)
        time_interval = time_admission.as_tuple()
        source_interval_labels = tuple(
            label
            for label in (
                f"Top BP: {source_top_bp}" if source_top_bp else "",
                f"Bottom BP: {source_bottom_bp}" if source_bottom_bp else "",
            )
            if label
        )
        popup_rows = [
            ("Dataset", LANDCLIM_DATASET_METADATA["937075"]["label"]),
            ("DOI", LANDCLIM_DATASET_METADATA["937075"]["doi"]),
            ("Country", country),
            ("Reported country", value_from_row(row, index, "Country")),
            ("Site type", value_from_row(row, index, "siteType")),
            ("Sequence file", value_from_row(row, index, "csvfilename")),
            ("LCGRID_ID", value_from_row(row, index, "LCGRID_ID")),
            ("Pollen samples", value_from_row(row, index, "nPollenSamples")),
            ("Time windows", value_from_row(row, index, "nTWs")),
            ("Top BP", value_from_row(row, index, "TopBP")),
            ("Bottom BP", value_from_row(row, index, "BotBP")),
            ("Elevation", value_from_row(row, index, "Elevation")),
            (
                "Data owner or collector",
                value_from_row(row, index, "Database/Authorname and/or data collector"),
            ),
            (
                "Access posture",
                value_from_row(row, index, "DataRestricted/NotRestriced"),
            ),
            ("Chronology basis", value_from_row(row, index, "chronologySource")),
            ("Chronology notes", value_from_row(row, index, "ChronologyNotes")),
            ("LandClim project", value_from_row(row, index, "LandClimProject")),
        ]
        records.append(
            ContextPointRecord(
                source="LandClim",
                layer_key=LANDCLIM_SITE_LAYER_KEY,
                layer_label="LandClim pollen sites",
                category="Pollen sequence",
                country=country,
                record_id=f"937075:{value_from_row(row, index, 'csvfilename')}",
                name=value_from_row(row, index, "SiteName"),
                latitude=latitude,
                longitude=longitude,
                geometry_type="Point",
                subtitle="Pollen site sequences used in LandClim reconstructions",
                description="LandClim II site metadata for REVEALS grid reconstruction inputs.",
                source_url=LANDCLIM_DATASET_METADATA["937075"]["doi"],
                record_count=max(parse_int(value_from_row(row, index, "nTWs")) or 0, 1),
                time_start_bp=time_interval[0] if time_interval else None,
                time_end_bp=time_interval[1] if time_interval else None,
                time_mean_bp=mean_bp_year_from_interval(time_interval),
                time_label=build_bp_interval_label(time_interval[0], time_interval[1])
                if time_interval is not None
                else "",
                temporal_semantics=landclim_site_temporal_semantics(
                    dataset_id="937075",
                    interval=time_interval,
                    summary_label=build_bp_interval_label(
                        time_interval[0], time_interval[1]
                    )
                    if time_interval is not None
                    else "",
                    provenance_locator=f"{worksheet.sheet}!{number}",
                    provenance_path=f"data/landclim/raw/{worksheet.workbook}",
                    refusal_reason_code=time_admission.refusal_reason_code,
                    original_labels=source_interval_labels,
                ),
                source_record={"landclim_workbook_rows": [worksheet.owner(number)]},
                popup_rows=tuple(
                    (label, value) for label, value in popup_rows if value
                ),
            )
        )
    return records


def _admit_landclim_ii_bounds(top: str, bottom: str) -> BpIntervalAdmission:
    """Admit exact source decimals before integer-year projection."""
    texts = (top, bottom)
    present = [text not in ("", "No data") for text in texts]
    if not any(present):
        return admit_bp_interval(None, None)
    if not all(present):
        return BpIntervalAdmission(None, "partial_interval")
    values = tuple(_landclim_decimal(text) for text in texts)
    if any(value is None for value in values):
        return BpIntervalAdmission(None, "invalid_source_bp")
    younger, older = values
    assert younger is not None and older is not None
    if not younger.is_finite() or not older.is_finite():
        return BpIntervalAdmission(None, "non_finite")
    if younger < 0 or older < 0:
        return BpIntervalAdmission(None, "negative_bp")
    if younger > 2**53 - 1 or older > 2**53 - 1:
        return BpIntervalAdmission(None, "unsafe_integer_bp")
    if younger > older:
        return BpIntervalAdmission(None, "reversed_interval")
    if younger != younger.to_integral_value() or older != older.to_integral_value():
        return BpIntervalAdmission(None, "fractional_bp")
    return admit_bp_interval(int(younger), int(older))


def _landclim_decimal(text: str) -> Decimal | None:
    # Preserve the prior float parser's token grammar without using its value
    # for interval decisions.
    try:
        float(text)
    except (ValueError, OverflowError):
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        # Decimal limits exponent size; retain true zero when the token is
        # otherwise numeric without turning an underflowing value into zero.
        mantissa = text.lower().split("e", 1)[0]
        digits = [int(character) for character in mantissa if character.isdecimal()]
        if digits and all(digit == 0 for digit in digits) and float(text) == 0:
            return Decimal(0)
        return None


def read_landclim_i_site_rows(path: Path) -> list[list[str]]:
    """Read the LandClim I site sheet while tolerating workbook sheet-name variants."""
    for sheet_name in ("SiteData", "Site Data"):
        try:
            return read_xlsx_sheet_rows(path, sheet_name)
        except KeyError:
            continue
    raise KeyError(f"LandClim I site sheet not found in {path.name}")


def resolve_landclim_country(
    longitude: float,
    latitude: float,
    country_boundaries: Mapping[str, Mapping[str, object]],
    reported_country: object,
) -> str:
    """Resolve a LandClim country from geometry first, then from reported metadata."""
    country = classify_country(longitude, latitude, country_boundaries)
    if country:
        return country
    return normalize_landclim_country_hint(reported_country)


def normalize_landclim_country_hint(value: object) -> str:
    """Normalize a LandClim country field into one tracked Nordic country name."""
    text = clean_optional_text(value)
    if not text:
        return ""
    normalized = (
        text.casefold().replace("(", " ").replace(")", " ").replace("/", " ").split()[0]
    )
    return LANDCLIM_COUNTRY_HINTS.get(normalized, "")


def parse_coordinate(
    value: str, *, axis: Literal["latitude", "longitude"] | None = None
) -> float | None:
    """Parse decimal or source DMS coordinates, checking a supplied axis.

    DMS uses degree.minute.second[.fraction] and an axis hemisphere. Negative
    source degrees remain negative even with a positive-axis suffix; W/S also
    indicate negative direction. An explicit positive sign with W/S is refused.
    Unsupported spellings return None; malformed segments and out-of-axis
    coordinates are refused.
    """
    text = clean_optional_text(value)
    if not text:
        return None
    if re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", text):
        try:
            value_decimal = Decimal(text)
        except InvalidOperation as error:
            raise ValueError(
                "LandClim coordinate has an unsupported exponent"
            ) from error
        limit = 90 if axis == "latitude" else 180
        if axis is not None and value_decimal.copy_abs() > limit:
            raise ValueError(
                f"LandClim {axis} coordinate is outside geographic support"
            )
        coordinate = float(value_decimal)
        if not math.isfinite(coordinate):
            raise ValueError("LandClim coordinate must be finite")
        return coordinate
    if "_" in text or text.lower().lstrip("+-") in {"inf", "infinity", "nan"}:
        raise ValueError("LandClim coordinate token is invalid")
    hemisphere = text[-1].upper()
    core = text[:-1]
    parts = [part.strip() for part in core.split(".")]
    if any(not part for part in parts):
        raise ValueError("LandClim coordinate has an empty segment")
    if len(parts) not in (3, 4):
        return None
    if not re.fullmatch(r"[+-]?[0-9]+", parts[0]) or not all(
        re.fullmatch(r"[0-9]+", part) for part in parts[1:]
    ):
        raise ValueError("LandClim coordinate segments are invalid")
    degrees, minutes = abs(int(parts[0])), int(parts[1])
    seconds = Decimal(".".join(parts[2:]))
    # A literal 60 seconds occurs in the source and carries into the next minute.
    if not 0 <= minutes < 60 or not 0 <= seconds <= 60:
        raise ValueError("LandClim coordinate minutes or seconds are invalid")
    if hemisphere not in {"N", "S", "E", "W"}:
        raise ValueError("LandClim coordinate hemisphere is invalid")
    if (axis == "latitude" and hemisphere not in {"N", "S"}) or (
        axis == "longitude" and hemisphere not in {"E", "W"}
    ):
        raise ValueError("LandClim coordinate hemisphere does not match axis")
    if parts[0].startswith("+") and hemisphere in {"S", "W"}:
        raise ValueError("LandClim coordinate sign contradicts hemisphere")
    limit = 90 if hemisphere in {"N", "S"} else 180
    remaining_seconds = (limit - degrees) * 3600 - minutes * 60
    if seconds > remaining_seconds:
        raise ValueError(
            f"LandClim {axis or hemisphere} coordinate is outside geographic support"
        )
    coordinate = degrees + minutes / 60 + float(seconds) / 3600
    if parts[0].startswith("-") or hemisphere in {"S", "W"}:
        coordinate = -coordinate
    return coordinate


def _parse_marquer_coordinate(
    value: str, *, axis: Literal["latitude", "longitude"]
) -> float | None:
    """Refuse nonmissing unsupported Marquer coordinates instead of dropping sites."""
    text = clean_optional_text(value)
    if text and text[-1].upper() in {"N", "S", "E", "W"}:
        parts = text[:-1].split(".")
        if len(parts) not in (3, 4) or any(not part.strip() for part in parts):
            raise ValueError(f"Marquer {axis} coordinate is unsupported")
    result = parse_coordinate(value, axis=axis)
    if result is None and clean_optional_text(value):
        raise ValueError(f"Marquer {axis} coordinate is unsupported")
    return result


def basin_type_label(value: str) -> str:
    """Expand LandClim basin-type codes when available."""
    text = clean_optional_text(value)
    return LANDCLIM_BASIN_TYPE_LABELS.get(text, text)


def parse_float(value: str) -> float | None:
    """Parse a float from optional text."""
    text = clean_optional_text(value)
    if not text or text == "No data":
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if not math.isfinite(number):
        raise ValueError("LandClim numeric value must be finite")
    return number


def parse_int(value: str) -> int | None:
    """Parse an integer from optional text."""
    number = parse_float(value)
    if number is None:
        return None
    return round(number)


def parse_decimal(row: list[str], index: dict[str, int], field: str) -> float | None:
    """Read one decimal value from a row by named header."""
    if field not in index or index[field] >= len(row):
        return None
    return parse_float(row[index[field]])


def value_from_row(row: list[str], index: dict[str, int], field: str) -> str:
    """Read one optional text field from a row by named header."""
    if field not in index or index[field] >= len(row):
        return ""
    return clean_optional_text(row[index[field]])


def summarize_time_windows(time_windows: list[str]) -> str:
    """Summarize ordered time-window labels for popup use."""
    if not time_windows:
        return ""
    if len(time_windows) == 1:
        return time_windows[0]
    return f"{time_windows[0]} to {time_windows[-1]}"


def landclim_time_windows_interval(time_windows: list[str]) -> tuple[int, int] | None:
    """Merge LandClim time-window labels into one BP interval."""
    return merge_bp_intervals(
        *(parse_bp_window_label(window) for window in time_windows)
    )


def landclim_top_bottom_interval(
    top_bp: int | None, bottom_bp: int | None
) -> tuple[int, int] | None:
    """Build a LandClim interval from top and bottom BP fields."""
    return admit_bp_interval(top_bp, bottom_bp).as_tuple()


def landclim_site_temporal_semantics(
    *,
    dataset_id: str,
    interval: tuple[int, int] | None,
    summary_label: str,
    provenance_locator: str,
    provenance_path: str = "",
    refusal_reason_code: str = "",
    original_labels: tuple[str, ...] = (),
    normalized_labels: tuple[str, ...] = (),
    comparison_note: str = "",
) -> dict[str, object]:
    """Build explicit temporal posture for one LandClim site sequence."""
    return build_temporal_semantics(
        source_family="landclim",
        evidence_class="pollen_site_sequence_coverage",
        precision_posture="site_sequence_interval"
        if interval is not None
        else "source_metadata_without_numeric_interval",
        comparability_posture=(
            "refused"
            if refusal_reason_code
            else "numeric_interval"
            if interval is not None
            else "unresolved"
        ),
        time_start_bp=interval[0] if interval is not None else None,
        time_end_bp=interval[1] if interval is not None else None,
        summary_label=summary_label,
        refusal_reason_code=refusal_reason_code,
        comparison_note=comparison_note
        or (
            "This interval describes sequence coverage, not a single pollen observation "
            "or an event date."
            if interval is not None
            else "The source row remains spatial pollen context until numeric sequence bounds are available."
        ),
        provenance_path=provenance_path
        or (
            "data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx"
            if dataset_id == "900966"
            else "data/landclim/raw/landclim_i_land_cover_types.xlsx"
            if dataset_id == "897303"
            else "data/landclim/raw/landclim_ii_site_metadata.xlsx"
        ),
        provenance_locator=provenance_locator,
        original_labels=original_labels or ((summary_label,) if summary_label else ()),
        normalized_labels=normalized_labels
        or ((summary_label,) if summary_label else ()),
    ).as_dict()


def normalize_landclim_time_window_label(value: str) -> str:
    """Normalize LandClim workbook labels to the shared `0-100 BP` form."""
    text = clean_optional_text(value)
    if text.endswith("BP") and not text.endswith(" BP"):
        return f"{text[:-2]} BP".strip()
    return text
