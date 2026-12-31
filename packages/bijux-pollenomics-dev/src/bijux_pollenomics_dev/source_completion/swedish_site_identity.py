"""Compare pinned Swedish site identities without transferring basin geometry."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal
import hashlib
from io import BytesIO
import json
from math import atan2, cos, hypot, radians, sin
from pathlib import Path
import re
from typing import Any
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .swedish_source_use.neotoma_json import (
    decode_neotoma_source,
    unique_neotoma_members,
)

XML = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
# One displayed distance increment (1 mm), used only to retain ambiguous leads.
DISTANCE_RESOLUTION_KM = 0.000001


def digest(path: Path) -> str:
    """Hash one source file for a pinned site-identity comparison."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized_name(name: str) -> str:
    """Normalize a site name for conservative text comparison."""
    return unicodedata.normalize("NFC", name).strip().casefold()


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance between (longitude, latitude) WGS84 point labels."""
    lon_a, lat_a = map(radians, a)
    lon_b, lat_b = map(radians, b)
    delta_lon = lon_b - lon_a
    east = cos(lat_b) * sin(delta_lon)
    north = cos(lat_a) * sin(lat_b) - sin(lat_a) * cos(lat_b) * cos(delta_lon)
    dot = sin(lat_a) * sin(lat_b) + cos(lat_a) * cos(lat_b) * cos(delta_lon)
    return 6371.0088 * atan2(hypot(east, north), dot)


def exact_point_geometry(payload: dict[str, object]) -> tuple[Decimal, Decimal] | None:
    """Preserve the numeric tokens in a complete source point."""
    raw = payload.get("geography")
    if not isinstance(raw, str):
        return None
    geometry = decode_neotoma_source(raw)
    if geometry.get("type") != "Point":
        return None
    if geometry.get("crs", {}).get("properties", {}).get("name") != "EPSG:4326":
        raise ValueError("Neotoma point CRS is not EPSG:4326")
    coordinates = geometry["coordinates"]
    if not isinstance(coordinates, list) or len(coordinates) != 2:
        raise ValueError("Neotoma point axis differs")
    longitude, latitude = (
        Decimal(value) if type(value) is int else value for value in coordinates
    )
    if (
        not isinstance(longitude, Decimal)
        or not isinstance(latitude, Decimal)
        or not longitude.is_finite()
        or not latitude.is_finite()
        or not (-180 <= longitude <= 180 and -90 <= latitude <= 90)
    ):
        raise ValueError("Neotoma point is outside geographic bounds")
    return longitude, latitude


def point_geometry(payload: dict[str, object]) -> tuple[float, float] | None:
    """Read point coordinates only when source geometry is complete."""
    point = exact_point_geometry(payload)
    return (float(point[0]), float(point[1])) if point is not None else None


def _nearest_leads(
    point: tuple[float, float] | None,
    exact_point: tuple[Decimal, Decimal] | None,
    sites: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], float | None, str]:
    """Retain indistinguishable display-resolution leads without asserting equality."""
    if point is None or exact_point is None or not sites:
        return [], None, "not_evaluated"
    distances = [(distance_km(point, site["point"]), site) for site in sites]
    minimum = min(distance for distance, _ in distances)
    leads = sorted(
        (
            site
            for distance, site in distances
            if distance - minimum <= DISTANCE_RESOLUTION_KM
        ),
        key=lambda site: (site["sequence"], site["row"]),
    )
    if len(leads) > 1:
        status = (
            "represented_coordinate_tie"
            if all(site["point_exact"] == leads[0]["point_exact"] for site in leads)
            else "computed_distance_ambiguous"
        )
    else:
        status = "single_computed_lead"
    return leads, minimum, status


def sheet_rows(archive: ZipFile, member: str) -> list[tuple[int, dict[str, str]]]:
    """Read worksheet rows with the workbook shared-string table."""
    shared = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    strings = [
        "".join(node.text or "" for node in item.findall(".//x:t", XML))
        for item in shared.findall("x:si", XML)
    ]
    sheet = ET.fromstring(archive.read(member))
    result = []
    seen_rows: set[int] = set()
    for row in sheet.findall(".//x:sheetData/x:row", XML):
        row_number = int(row.attrib["r"])
        if row_number in seen_rows:
            raise ValueError("Worksheet has duplicate row identity")
        seen_rows.add(row_number)
        cells = {}
        seen_columns: set[str] = set()
        for cell in row.findall("x:c", XML):
            reference = re.fullmatch(r"([A-Z]+)([1-9][0-9]*)", cell.attrib.get("r", ""))
            if reference is None or int(reference.group(2)) != row_number:
                raise ValueError("Worksheet cell reference does not match its row")
            column = reference.group(1)
            if column in seen_columns:
                raise ValueError("Worksheet row has duplicate cells")
            seen_columns.add(column)
            value = cell.find("x:v", XML)
            if value is None or value.text is None:
                continue
            value_text = value.text
            if cell.attrib.get("t") == "b":
                raise ValueError("Boolean worksheet values are not supported")
            if cell.attrib.get("t") == "s":
                if not value_text.isascii() or not value_text.isdecimal():
                    raise ValueError("Invalid shared-string reference")
                index = int(value_text)
                if index >= len(strings):
                    raise ValueError("Invalid shared-string reference")
                value_text = strings[index]
            cells[column] = value_text
        result.append((row_number, cells))
    return result


def published_sites(workbook: Path, receipt_path: Path) -> list[dict[str, Any]]:
    """Read published site rows from a pinned workbook and receipt."""
    return _published_sites(
        workbook.name, workbook.read_bytes(), receipt_path.read_bytes()
    )


def _published_sites(
    filename: str, workbook: bytes, receipt_content: bytes
) -> list[dict[str, Any]]:
    receipt = decode_neotoma_source(receipt_content)
    assets = [
        row
        for row in receipt["assets"]
        if row["filename"] == filename and row["dataset_id"] == "937075"
    ]
    if len(assets) != 1:
        raise ValueError("LandClim II workbook requires one matching receipt member")
    if hashlib.sha256(workbook).hexdigest() != assets[0]["sha256"]:
        raise ValueError("Pinned LandClim II workbook digest differs")
    with ZipFile(BytesIO(workbook)) as archive:
        definitions: dict[str, str | None] = {}
        for _, row in sheet_rows(archive, "xl/worksheets/sheet1.xml"):
            key = row.get("A")
            if not key:
                continue
            if key in definitions:
                raise ValueError(f"Duplicate workbook definition: {key}")
            definitions[key] = row.get("B")
        if definitions.get("siteradius") != "radius of the site in meters":
            raise ValueError(
                "Published geometry unit is not documented radius in metres"
            )
        if (
            definitions.get("londd")
            != "decimal degrees longitute (WGS84)"  # codespell:ignore longitute
            or definitions.get("latdd") != "decimal degrees latitude (WGS84)"
        ):
            raise ValueError("Published coordinate reference is not declared WGS84")
        rows = sheet_rows(archive, "xl/worksheets/sheet2.xml")
    header = rows[0][1]
    if [header.get(column) for column in "ABCDEFHIK"] != [
        "SiteName",
        "csvfilename",
        "siteType",
        "siteradius",
        "londd",
        "latdd",
        "LCGRID_ID",
        "Country",
        "DataRestricted/NotRestriced",
    ]:
        raise ValueError("Published site axes differ")
    result = []
    for row_number, row in rows[1:]:
        if row.get("I") != "Sweden":
            continue
        longitude, latitude = Decimal(row["E"]), Decimal(row["F"])
        if (
            not longitude.is_finite()
            or not latitude.is_finite()
            or not (-180 <= longitude <= 180 and -90 <= latitude <= 90)
        ):
            raise ValueError("Published Swedish point is outside geographic bounds")
        result.append(
            {
                "row": row_number,
                "name": row["A"],
                "sequence": row["B"],
                "site_type": row.get("C"),
                "radius_m": row.get("D"),
                "point": (float(longitude), float(latitude)),
                "point_exact": (longitude, latitude),
                "grid": row.get("H"),
                "count_availability_label": row.get("K"),
            }
        )
    sequences = [site["sequence"] for site in result]
    if len(sequences) != len(set(sequences)):
        raise ValueError("Published Swedish sequence identity is duplicated")
    return result


def compare(
    workbook: Path, receipt_path: Path, projection_path: Path, sites_path: Path
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Compare published and source site identities without basin transfer."""
    workbook_bytes, receipt_bytes = workbook.read_bytes(), receipt_path.read_bytes()
    projection_bytes, sites_bytes = (
        projection_path.read_bytes(),
        sites_path.read_bytes(),
    )
    landclim = _published_sites(workbook.name, workbook_bytes, receipt_bytes)
    projection = json.loads(projection_bytes, object_pairs_hook=unique_neotoma_members)
    selected = {
        row["site_id"]
        for row in projection["basin_rows"]
        if row["country_code"] == "SE"
    }
    if projection["denominators"]["accepted_samples"] != 0 or not selected:
        raise ValueError("Swedish candidate projection is not a refused cohort")
    site_capture = json.loads(sites_bytes, object_pairs_hook=unique_neotoma_members)
    source_sites: dict[str, dict[str, Any]] = {}
    for row in site_capture["rows"]:
        site_id = row["site_id"]
        if site_id in source_sites and json.dumps(
            source_sites[site_id], sort_keys=True, allow_nan=False
        ) != json.dumps(row, sort_keys=True, allow_nan=False):
            raise ValueError(f"Conflicting native site records: {site_id}")
        source_sites[site_id] = row
    if not selected <= source_sites.keys():
        raise ValueError("Selected Neotoma site identity is absent")
    rows: list[dict[str, Any]] = []
    within_10m = 0
    within_1km = 0
    for site_id in sorted(selected, key=lambda value: int(value.rsplit(":", 1)[1])):
        owner = source_sites[site_id]
        source = owner["source_payload"]
        native_id = source.get("siteid")
        projected_id = owner.get("source_site_id")
        if (
            type(native_id) is not int
            or native_id <= 0
            or type(projected_id) is not int
            or projected_id != native_id
            or site_id != f"neotoma:site:{native_id}"
        ):
            raise ValueError(
                f"Neotoma site wrapper and native identity differ: {site_id}"
            )
        name = source["sitename"]
        exact_point = exact_point_geometry(source)
        point = (float(exact_point[0]), float(exact_point[1])) if exact_point else None
        namesakes = [
            site
            for site in landclim
            if normalized_name(str(site["name"])) == normalized_name(name)
        ]
        nearest_leads, nearest_distance, nearest_status = _nearest_leads(
            point, exact_point, landclim
        )
        name_leads, name_distance, name_status = _nearest_leads(
            point, exact_point, namesakes
        )
        if name_distance is not None:
            within_10m += name_distance < 0.01
            within_1km += name_distance < 1
        nearest = nearest_leads[0] if len(nearest_leads) == 1 else None
        name_match = name_leads[0] if len(name_leads) == 1 else None
        rows.append(
            {
                "neotoma_site_id": site_id,
                "neotoma_name": name,
                "neotoma_lon": point[0] if point else None,
                "neotoma_lat": point[1] if point else None,
                "neotoma_altitude_m": source.get("altitude"),
                "neotoma_geometry_type": "Point" if point else "non_point_or_missing",
                "nearest_landclim_sequence": nearest["sequence"] if nearest else None,
                "nearest_landclim_candidates": [
                    site["sequence"] for site in nearest_leads
                ],
                "nearest_landclim_candidate_rows": [
                    {"sequence": site["sequence"], "source_row": site["row"]}
                    for site in nearest_leads
                ],
                "nearest_landclim_status": nearest_status,
                "nearest_landclim_target_coincident": (
                    any(site["point_exact"] == exact_point for site in nearest_leads)
                    if exact_point is not None
                    else None
                ),
                "nearest_landclim_distance_km": (
                    round(nearest_distance, 6) if nearest_distance is not None else None
                ),
                "same_name_count": len(namesakes),
                "same_name_sequence": name_match["sequence"] if name_match else None,
                "same_name_candidates": [site["sequence"] for site in name_leads],
                "same_name_candidate_rows": [
                    {"sequence": site["sequence"], "source_row": site["row"]}
                    for site in name_leads
                ],
                "same_name_status": name_status,
                "same_name_distance_km": (
                    round(name_distance, 6) if name_distance is not None else None
                ),
                "same_name_within_10m": name_distance < 0.01
                if name_distance is not None
                else None,
                "same_name_within_1km": name_distance < 1
                if name_distance is not None
                else None,
                "same_name_radius_m": name_match["radius_m"] if name_match else None,
                "same_name_site_type": name_match["site_type"] if name_match else None,
                "same_name_source_row": name_match["row"] if name_match else None,
                "same_name_count_availability_label": name_match[
                    "count_availability_label"
                ]
                if name_match
                else None,
                "identity_decision": "not_established",
                "radius_transfer": "refused",
            }
        )
    klot = next(row for row in rows if row["neotoma_site_id"] == "neotoma:site:13336")
    if klot["same_name_sequence"] != "KLO":
        raise ValueError("Klotjärnen source comparison did not close")
    report = {
        "schema_version": "swedish-cross-source-site-comparison.v3",
        "landclim_workbook_sha256": hashlib.sha256(workbook_bytes).hexdigest(),
        "landclim_receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
        "neotoma_projection_sha256": hashlib.sha256(projection_bytes).hexdigest(),
        "neotoma_sites_part_sha256": hashlib.sha256(sites_bytes).hexdigest(),
        "neotoma_swedish_candidate_sites": len(rows),
        "landclim_swedish_sequences": len(landclim),
        "neotoma_point_sites": sum(
            row["neotoma_geometry_type"] == "Point" for row in rows
        ),
        "same_name_candidates": sum(bool(row["same_name_count"]) for row in rows),
        "same_name_point_candidates": sum(
            row["same_name_distance_km"] is not None for row in rows
        ),
        "same_name_within_10m": within_10m,
        "same_name_within_1km": within_1km,
        "nearest_tied_sites": sum(
            len(row["nearest_landclim_candidates"]) > 1 for row in rows
        ),
        "same_name_tied_sites": sum(
            len(row["same_name_candidates"]) > 1 for row in rows
        ),
        "identity_admitted": 0,
        "lra_samples_admitted": 0,
        "klotjarnen": klot,
        "distance_method": "spherical_atan2_wgs84_point_labels_km",
        "identity_rule": "name_and_coordinates_are_review_leads_not_transfer_authority",
    }
    return rows, report


def main() -> int:
    """Run the CLI to compare pinned Swedish site identities without transferring basin geometry."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workbook", "receipt", "projection", "sites"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output
    rows, report = compare(args.workbook, args.receipt, args.projection, args.sites)
    output.mkdir(parents=True, exist_ok=False)
    with (output / "site-comparison.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: json.dumps(value, ensure_ascii=False)
                    if isinstance(value, list)
                    else value
                    for key, value in row.items()
                }
            )
    (output / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    )
    tied = [
        row
        for row in rows
        if len(row["nearest_landclim_candidates"]) > 1
        or len(row["same_name_candidates"]) > 1
    ]
    tie_report = {
        "schema_version": "swedish-site-nearest-ties.v1",
        "producer_sha256": digest(Path(__file__)),
        "landclim_workbook_sha256": report["landclim_workbook_sha256"],
        "landclim_receipt_sha256": report["landclim_receipt_sha256"],
        "neotoma_projection_sha256": report["neotoma_projection_sha256"],
        "neotoma_sites_part_sha256": report["neotoma_sites_part_sha256"],
        "candidate_sites": report["neotoma_swedish_candidate_sites"],
        "point_sites": report["neotoma_point_sites"],
        "landclim_sequences": report["landclim_swedish_sequences"],
        "nearest_tied_sites": report["nearest_tied_sites"],
        "same_name_tied_sites": report["same_name_tied_sites"],
        "tied_sites": [
            {
                "neotoma_site_id": row["neotoma_site_id"],
                "candidates": row["nearest_landclim_candidate_rows"],
                "status": row["nearest_landclim_status"],
                "target_coincident": row["nearest_landclim_target_coincident"],
                "distance_km_display": row["nearest_landclim_distance_km"],
                "same_name_candidates": row["same_name_candidate_rows"],
                "same_name_status": row["same_name_status"],
                "identity_decision": row["identity_decision"],
                "radius_transfer": row["radius_transfer"],
            }
            for row in tied
        ],
        "scope": (
            "Leads within 1 mm of the minimum computed distance are retained "
            "as unresolved; the cutoff is display resolution, not a numerical "
            "error bound. Equal source point labels do not establish physical "
            "identity or coordinate uncertainty."
        ),
    }
    (output / "nearest-ties.json").write_text(
        json.dumps(tie_report, indent=2, ensure_ascii=False) + "\n"
    )
    klot = report["klotjarnen"]
    (output / "REPORT.md").write_text(
        "# Swedish cross-source site comparison\n\n"
        f"The pinned LandClim II metadata has {report['landclim_swedish_sequences']} "
        f"Swedish sequences; the retained Neotoma prerequisite projection has "
        f"{report['neotoma_swedish_candidate_sites']} Swedish candidate sites, "
        f"{report['neotoma_point_sites']} with point coordinates. "
        f"{report['same_name_point_candidates']} have a same-name published "
        f"sequence with comparable point coordinates; "
        f"{report['same_name_within_10m']} are within 10 m. These are "
        "identity review leads, not admitted cross-source joins.\n\n"
        f"For Klotjärnen, Neotoma site 13336 is at "
        f"({klot['neotoma_lon']}, {klot['neotoma_lat']}) and altitude "
        f"{klot['neotoma_altitude_m']} m. LandClim II sequence KLO "
        f"(workbook row {klot['same_name_source_row']}) documents a "
        f"{klot['same_name_radius_m']} m site radius but is "
        f"{klot['same_name_distance_km']:.3f} km away. The radius cannot "
        "be transferred to the Neotoma site from its name.\n\n"
        "The workbook defines `siteradius` as metres; the source receipt "
        "authenticates the workbook. Site names and coordinates do not "
        "establish matching cores, source rights, chronological support or "
        "pollen-count denominators. No LRA samples are admitted by this "
        "comparison. `site-comparison.csv` retains each source lead and "
        "the refusal status.\n"
    )
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "neotoma_swedish_candidate_sites",
                    "landclim_swedish_sequences",
                    "neotoma_point_sites",
                    "same_name_candidates",
                    "same_name_within_10m",
                    "klotjarnen",
                )
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
