"""Compare pinned Swedish site identities without transferring basin geometry."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal
import hashlib
import json
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
from typing import Any
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import ZipFile

XML = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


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
    angle = 2 * asin(
        sqrt(
            sin((lat_b - lat_a) / 2) ** 2
            + cos(lat_a) * cos(lat_b) * sin((lon_b - lon_a) / 2) ** 2
        )
    )
    return 6371.0088 * angle


def exact_point_geometry(payload: dict[str, object]) -> tuple[Decimal, Decimal] | None:
    """Preserve the numeric tokens in a complete source point."""
    raw = payload.get("geography")
    if not isinstance(raw, str):
        return None
    geometry = json.loads(raw, parse_float=Decimal, parse_int=Decimal)
    if geometry.get("type") != "Point":
        return None
    if geometry.get("crs", {}).get("properties", {}).get("name") != "EPSG:4326":
        raise ValueError("Neotoma point CRS is not EPSG:4326")
    coordinates = geometry["coordinates"]
    if len(coordinates) != 2:
        raise ValueError("Neotoma point axis differs")
    longitude, latitude = coordinates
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
    """Keep equal unrounded distances and identify source-coordinate ties."""
    if point is None or exact_point is None or not sites:
        return [], None, "not_evaluated"
    distances = [(distance_km(point, site["point"]), site) for site in sites]
    minimum = min(distance for distance, _ in distances)
    leads = sorted(
        (site for distance, site in distances if distance == minimum),
        key=lambda site: (site["sequence"], site["row"]),
    )
    if len(leads) > 1:
        status = (
            "represented_coordinate_tie"
            if all(site["point_exact"] == leads[0]["point_exact"] for site in leads)
            else "computed_distance_tie"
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
    for row in sheet.findall(".//x:sheetData/x:row", XML):
        cells = {}
        for cell in row.findall("x:c", XML):
            value = cell.find("x:v", XML)
            if value is None or value.text is None:
                continue
            value_text = value.text
            column = "".join(letter for letter in cell.attrib["r"] if letter.isalpha())
            cells[column] = (
                strings[int(value_text)] if cell.attrib.get("t") == "s" else value_text
            )
        result.append((int(row.attrib["r"]), cells))
    return result


def published_sites(workbook: Path, receipt_path: Path) -> list[dict[str, Any]]:
    """Read published site rows from a pinned workbook and receipt."""
    receipt = json.loads(receipt_path.read_text())
    asset = next(
        row
        for row in receipt["assets"]
        if row["filename"] == workbook.name and row["dataset_id"] == "937075"
    )
    if digest(workbook) != asset["sha256"]:
        raise ValueError("Pinned LandClim II workbook digest differs")
    with ZipFile(workbook) as archive:
        definitions = {
            row.get("A"): row.get("B")
            for _, row in sheet_rows(archive, "xl/worksheets/sheet1.xml")
        }
        if definitions.get("siteradius") != "radius of the site in meters":
            raise ValueError(
                "Published geometry unit is not documented radius in metres"
            )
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
    landclim = published_sites(workbook, receipt_path)
    projection = json.loads(projection_path.read_text())
    selected = {
        row["site_id"]
        for row in projection["basin_rows"]
        if row["country_code"] == "SE"
    }
    if projection["denominators"]["accepted_samples"] != 0 or not selected:
        raise ValueError("Swedish candidate projection is not a refused cohort")
    site_capture = json.loads(sites_path.read_text())
    source_sites = {row["site_id"]: row for row in site_capture["rows"]}
    if not selected <= source_sites.keys():
        raise ValueError("Selected Neotoma site identity is absent")
    rows: list[dict[str, Any]] = []
    for site_id in sorted(selected, key=lambda value: int(value.rsplit(":", 1)[1])):
        source = source_sites[site_id]["source_payload"]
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
        "schema_version": "swedish-cross-source-site-comparison.v2",
        "landclim_workbook_sha256": digest(workbook),
        "landclim_receipt_sha256": digest(receipt_path),
        "neotoma_projection_sha256": digest(projection_path),
        "neotoma_sites_part_sha256": digest(sites_path),
        "neotoma_swedish_candidate_sites": len(rows),
        "landclim_swedish_sequences": len(landclim),
        "neotoma_point_sites": sum(
            row["neotoma_geometry_type"] == "Point" for row in rows
        ),
        "same_name_candidates": sum(bool(row["same_name_count"]) for row in rows),
        "same_name_point_candidates": sum(
            row["same_name_distance_km"] is not None for row in rows
        ),
        "same_name_within_10m": sum(
            row["same_name_distance_km"] is not None
            and row["same_name_distance_km"] < 0.01
            for row in rows
        ),
        "same_name_within_1km": sum(
            row["same_name_distance_km"] is not None
            and row["same_name_distance_km"] < 1
            for row in rows
        ),
        "nearest_tied_sites": sum(
            len(row["nearest_landclim_candidates"]) > 1 for row in rows
        ),
        "same_name_tied_sites": sum(
            len(row["same_name_candidates"]) > 1 for row in rows
        ),
        "identity_admitted": 0,
        "lra_samples_admitted": 0,
        "klotjarnen": klot,
        "distance_method": "haversine_wgs84_point_labels_km",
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
            "Ties in the unrounded computed distance; represented coordinate "
            "equality identifies equal source point labels, not physical identity "
            "or coordinate uncertainty. Other numerical near-ties are unresolved."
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
