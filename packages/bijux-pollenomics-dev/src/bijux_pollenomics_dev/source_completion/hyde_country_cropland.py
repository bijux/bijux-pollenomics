"""Extract source-reported HYDE cropland totals for four Nordic countries."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
import re
from typing import Any, cast
from xml.etree import ElementTree
from zipfile import ZipFile

SCENARIOS = ("base", "lower", "upper")
COUNTRIES = {
    "DK": ("Denmark", "208"),
    "FI": ("Finland", "246"),
    "NO": ("Norway", "578"),
    "SE": ("Sweden", "752"),
}
YEARS = (500, 1000, 1500, 1700, 1900, 2000, 2025)
XML_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
GENERAL = "original/general_files.zip"
TABLE = "original/gbc2025_7apr_{scenario}/txt/cropland_c.txt"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


_REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PACKAGE_REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_WORKSHEET_TYPE = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
)
_SHARED_STRINGS_TYPE = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings"
)
_CELL_REFERENCE = re.compile(r"([A-Z]+)([1-9][0-9]*)\Z")


def _read_unique_member(archive: ZipFile, name: str) -> bytes:
    """Read one named source member only when its occurrence is unambiguous."""
    members = [entry for entry in archive.infolist() if entry.filename == name]
    if len(members) != 1:
        raise ValueError(f"HYDE workbook member occurrence is ambiguous: {name}")
    return archive.read(members[0])


def _relationship_target(link: ElementTree.Element, expected_type: str) -> str:
    target = link.attrib.get("Target", "")
    path = PurePosixPath(target)
    if (
        link.attrib.get("Type") != expected_type
        or link.attrib.get("TargetMode", "Internal") != "Internal"
        or not target
        or path.is_absolute()
        or ".." in path.parts
        or path.as_posix() != target
        or "\\" in target
        or ":" in target
        or "%" in target
        or path.suffix != ".xml"
    ):
        raise ValueError("HYDE workbook relationship target is unsafe")
    return (PurePosixPath("xl") / path).as_posix()


def _country_workbook_parts(workbook: ZipFile) -> tuple[str, str]:
    """Resolve the named country worksheet and source-owned string table."""
    document = ElementTree.fromstring(_read_unique_member(workbook, "xl/workbook.xml"))
    relationships = ElementTree.fromstring(
        _read_unique_member(workbook, "xl/_rels/workbook.xml.rels")
    )
    if (
        document.tag != f"{XML_NS}workbook"
        or relationships.tag != f"{_PACKAGE_REL_NS}Relationships"
    ):
        raise ValueError("HYDE workbook metadata roots are invalid")
    containers = document.findall(f"{XML_NS}sheets")
    if len(containers) != 1:
        raise ValueError("HYDE workbook sheet inventory is ambiguous")
    sheets = containers[0].findall(f"{XML_NS}sheet")
    names = [sheet.attrib.get("name", "").casefold() for sheet in sheets]
    if not names or any(not name for name in names) or len(names) != len(set(names)):
        raise ValueError("HYDE workbook worksheet names are ambiguous")
    candidates = [
        sheet
        for sheet in sheets
        if sheet.attrib.get("name", "").casefold() == "country"
    ]
    if len(candidates) != 1:
        raise ValueError("HYDE workbook country worksheet is missing or ambiguous")
    sheet_ids = [sheet.attrib.get("sheetId", "") for sheet in sheets]
    if any(re.fullmatch(r"[1-9][0-9]*", value) is None for value in sheet_ids) or len(
        sheet_ids
    ) != len(set(sheet_ids)):
        raise ValueError("HYDE workbook sheet identities are ambiguous")
    relationship_id = candidates[0].attrib.get(f"{_REL_NS}id")
    links = relationships.findall(f"{_PACKAGE_REL_NS}Relationship")
    ids = [link.attrib.get("Id", "") for link in links]
    if (
        not relationship_id
        or any(not value for value in ids)
        or len(ids) != len(set(ids))
    ):
        raise ValueError("HYDE workbook relationships are ambiguous")
    matches = [link for link in links if link.attrib.get("Id") == relationship_id]
    if len(matches) != 1:
        raise ValueError("HYDE workbook country worksheet relationship is missing")
    worksheet = _relationship_target(matches[0], _WORKSHEET_TYPE)
    if not worksheet.startswith("xl/worksheets/"):
        raise ValueError("HYDE workbook country worksheet relationship is unsafe")
    sheet_relationship_ids = [sheet.attrib.get(f"{_REL_NS}id", "") for sheet in sheets]
    if any(not value for value in sheet_relationship_ids) or len(
        sheet_relationship_ids
    ) != len(set(sheet_relationship_ids)):
        raise ValueError("HYDE workbook sheet relationships are ambiguous")
    by_id = {link.attrib["Id"]: link for link in links}
    for sheet in sheets:
        other_id = sheet.attrib[f"{_REL_NS}id"]
        if other_id == relationship_id:
            continue
        other = by_id.get(other_id)
        if other is None:
            raise ValueError("HYDE workbook sheet relationship is missing")
        relationship_type = other.attrib.get("Type", "")
        if not relationship_type:
            raise ValueError("HYDE workbook sheet relationship type is missing")
        if _relationship_target(other, relationship_type) == worksheet:
            raise ValueError(
                "HYDE workbook country worksheet has multiple sheet owners"
            )
    string_links = [
        link for link in links if link.attrib.get("Type") == _SHARED_STRINGS_TYPE
    ]
    if len(string_links) != 1:
        raise ValueError(
            "HYDE workbook shared-string relationship is missing or ambiguous"
        )
    return worksheet, _relationship_target(string_links[0], _SHARED_STRINGS_TYPE)


def _country_codes(archive: bytes) -> dict[str, str]:
    with ZipFile(BytesIO(archive)) as outer:
        workbook = _read_unique_member(outer, "HYDE_country_codes.xlsx")
    with ZipFile(BytesIO(workbook)) as inner:
        worksheet_path, strings_path = _country_workbook_parts(inner)
        strings_root = ElementTree.fromstring(_read_unique_member(inner, strings_path))
        if strings_root.tag != f"{XML_NS}sst":
            raise ValueError("HYDE workbook shared-string root is invalid")
        strings = [
            "".join(node.itertext()) for node in strings_root.findall(f"{XML_NS}si")
        ]
        sheet = ElementTree.fromstring(_read_unique_member(inner, worksheet_path))
    if sheet.tag != f"{XML_NS}worksheet":
        raise ValueError("HYDE workbook worksheet root is invalid")
    data_containers = sheet.findall(f"{XML_NS}sheetData")
    if len(data_containers) != 1:
        raise ValueError("HYDE workbook worksheet data is ambiguous")
    found: dict[str, str] = {}
    seen_rows: set[str] = set()
    seen_cells: set[str] = set()
    for row in data_containers[0].findall(f"{XML_NS}row"):
        row_id = row.attrib.get("r", "")
        if not re.fullmatch(r"[1-9][0-9]*", row_id) or row_id in seen_rows:
            raise ValueError("HYDE workbook row ownership is ambiguous")
        seen_rows.add(row_id)
        cells: dict[str, str] = {}
        for cell in row.findall(f"{XML_NS}c"):
            reference = cell.attrib.get("r", "")
            match = _CELL_REFERENCE.fullmatch(reference)
            if match is None or match.group(2) != row_id or reference in seen_cells:
                raise ValueError("HYDE workbook cell ownership is ambiguous")
            seen_cells.add(reference)
            column = match.group(1)
            if column in cells:
                raise ValueError("HYDE workbook cell column is duplicated")
            values = cell.findall(f"{XML_NS}v")
            if len(values) > 1:
                raise ValueError("HYDE workbook cell values are ambiguous")
            if not values:
                continue
            value = values[0].text
            if value is None or not value.strip():
                raise ValueError("HYDE workbook cell value is empty")
            cell_type = cell.attrib.get("t", "n")
            if cell_type == "s":
                if re.fullmatch(r"0|[1-9][0-9]*", value) is None:
                    raise ValueError("HYDE workbook shared-string index is invalid")
                index = int(value)
                if index >= len(strings):
                    raise ValueError("HYDE workbook shared-string index is invalid")
                cells[column] = strings[index]
            elif cell_type == "n":
                try:
                    numeric = Decimal(value)
                except InvalidOperation as error:
                    raise ValueError("HYDE workbook numeric cell is invalid") from error
                if not numeric.is_finite():
                    raise ValueError("HYDE workbook numeric cell is invalid")
                cells[column] = value
            elif cell_type == "str":
                cells[column] = value
            else:
                raise ValueError("HYDE workbook cell type is unsupported")
        name = cells.get("B", "").strip()
        for country, (expected_name, _) in COUNTRIES.items():
            if name == expected_name:
                if country in found:
                    raise ValueError(f"Duplicate country mapping: {country}")
                found[country] = cells["A"]
    expected = {country: iso for country, (_, iso) in COUNTRIES.items()}
    if found != expected:
        raise ValueError(f"HYDE country code mapping changed: {found}")
    return found


def _table(data: bytes, codes: dict[str, str]) -> dict[tuple[str, int], Decimal]:
    lines = data.decode("utf-8-sig").splitlines()
    header = lines[0].split()
    if (
        header[0] != "region"
        or len(header) != len(set(header))
        or not set(map(str, YEARS)) <= set(header)
    ):
        raise ValueError("HYDE country table year columns changed")
    year_columns = {year: header.index(str(year)) for year in YEARS}
    by_iso = {iso: country for country, iso in codes.items()}
    found: dict[tuple[str, int], Decimal] = {}
    all_codes: set[str] = set()
    for line in lines[1:]:
        cells = line.split()
        if len(cells) != len(header) or cells[0] in all_codes:
            raise ValueError("HYDE country table shape or code changed")
        all_codes.add(cells[0])
        country = by_iso.get(cells[0])
        if country is None:
            continue
        for year, column in year_columns.items():
            try:
                area = Decimal(cells[column])
            except InvalidOperation as exc:
                raise ValueError("Non-numeric HYDE cropland total") from exc
            if not area.is_finite() or area < 0:
                raise ValueError("Invalid HYDE cropland total")
            found[(country, year)] = area
    if len(found) != len(COUNTRIES) * len(YEARS):
        raise ValueError("Missing HYDE Nordic country/year total")
    return found


def publish(
    source_root: Path,
    output: Path,
    *,
    scenario_support: tuple[Path, Path, Path] | None = None,
) -> dict[str, object]:
    """Extract country totals and optionally check their native scenario support.

    The optional paths are the retained grid report, its CSV and a trusted
    compiled checker. Historical outputs keep their original schema and bytes.
    """
    root = source_root.resolve()
    inputs: list[dict[str, str]] = []
    general = (root / GENERAL).read_bytes()
    inputs.append({"path": GENERAL, "sha256": _sha(general)})
    codes = _country_codes(general)
    scenarios: dict[str, dict[tuple[str, int], Decimal]] = {}
    for scenario in SCENARIOS:
        relative = TABLE.format(scenario=scenario)
        data = (root / relative).read_bytes()
        inputs.append({"path": relative, "sha256": _sha(data)})
        scenarios[scenario] = _table(data, codes)

    rows: list[dict[str, str | int]] = []
    for country in COUNTRIES:
        for year in YEARS:
            base = scenarios["base"][(country, year)]
            for scenario in SCENARIOS:
                value = scenarios[scenario][(country, year)]
                rows.append(
                    {
                        "country": country,
                        "hyde_iso_code": codes[country],
                        "source_year_ce_label": year,
                        "scenario": scenario,
                        "cropland_km2": str(value),
                        "difference_from_base_km2": "0"
                        if scenario == "base"
                        else str(value - base),
                    }
                )
    support_report: dict[str, object] | None = None
    if scenario_support is not None:
        from .hyde_scenario_support import analyze

        grid_report, grid_csv, checker = scenario_support
        support_report = analyze(root, grid_report, grid_csv, checker)
        seen: set[tuple[str, int, str]] = set()
        for support_row in cast(list[dict[str, Any]], support_report["rows"]):
            country = support_row["country"]
            year = support_row["year_ce_label"]
            for scenario, total in support_row["source_country_totals_km2"].items():
                key = (country, year, scenario)
                if key in seen or scenario not in scenarios:
                    raise ValueError("Duplicate or unknown scenario-support row")
                seen.add(key)
                if (country, year) not in scenarios[scenario] or Decimal(
                    total
                ) != scenarios[scenario][country, year]:
                    raise ValueError("Scenario-support country totals differ")
        if len(seen) != len(COUNTRIES) * len(YEARS) * len(SCENARIOS):
            raise ValueError("Scenario-support country roster differs")

    report: dict[str, object] = {
        "schema_version": "hyde-source-reported-nordic-cropland.v1",
        "measure": "HYDE source-reported country cropland area in km2; modeled land use",
        "source_family": "HYDE 3.5 local gbc2025_7apr release",
        "country_codes": codes,
        "source_year_ce_labels": list(YEARS),
        "scenarios": list(SCENARIOS),
        "rows": len(rows),
        "country_years": len(COUNTRIES) * len(YEARS),
        "inputs": inputs,
        "rights": "Local Yoda metadata and License.txt say CC BY-NC 4.0; README and NetCDF declarations say CC BY 3.0. Derived summary retained under restrictive interpretation; redistribution review pending.",
        "interpretation": "These are native source country totals, not a new grid-country overlay, independent observed vegetation, uncertainty intervals, or pollen covariates. CE labels are retained without BP/NetCDF calendar conversion. The 2025 column exists in these tables while release coverage prose conflicts.",
        "remaining": [
            "unreviewed_grid_variables_and_years",
            "release_rights_reconciliation",
            "time_mapping_for_pollen_study",
            "paired_no_hyde_hyde_ablation",
        ],
    }
    output.mkdir(parents=True, exist_ok=False)
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    (output / "country-years.csv").write_text(buffer.getvalue(), encoding="utf-8")
    (output / "report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    if support_report is not None:
        support_report["country_csv_sha256"] = _sha(
            (output / "country-years.csv").read_bytes()
        )
        support_report["country_report_sha256"] = _sha(
            (output / "report.json").read_bytes()
        )
        (output / "scenario-support.json").write_text(
            json.dumps(support_report, indent=2) + "\n", encoding="utf-8"
        )
    return report


def main() -> None:
    """Run the CLI to extract source-reported HYDE cropland totals for four Nordic countries."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--grid-report", type=Path)
    parser.add_argument("--grid-csv", type=Path)
    parser.add_argument("--scenario-checker", type=Path)
    args = parser.parse_args()
    support_paths = (args.grid_report, args.grid_csv, args.scenario_checker)
    if any(path is not None for path in support_paths) and not all(
        path is not None for path in support_paths
    ):
        parser.error(
            "--grid-report, --grid-csv and --scenario-checker are required together"
        )
    support = (
        (args.grid_report, args.grid_csv, args.scenario_checker)
        if args.grid_report is not None
        and args.grid_csv is not None
        and args.scenario_checker is not None
        else None
    )
    print(
        json.dumps(
            publish(args.source_root, args.output, scenario_support=support), indent=2
        )
    )


if __name__ == "__main__":
    main()
