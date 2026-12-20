"""Compare retained site-coordinate claims without identifying physical cores."""

from __future__ import annotations

import argparse
from decimal import Decimal
import hashlib
from io import BytesIO
import json
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from bijux_pollenomics_dev.source_completion.swedish_site_identity import sheet_rows

SOURCES = {
    "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-001.json": "dbaa23a3d1db9a3cdeda52c68573fd90e5f7054996fb732e6b3b21975a4564eb",
    "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json": "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134",
    "data/landclim/raw/landclim_ii_site_metadata.xlsx": "2d4a0cf1401e36c2606f7761cecc85c4bbc15272460c2a4926cb1702d4565ebb",
}


def inspect(repository: Path) -> dict[str, Any]:
    """Read exact retained input bytes and return their two site claims."""
    inputs = {}
    for name, expected in SOURCES.items():
        data = (repository / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Source identity differs: {name}")
        inputs[name] = data
    sites = {}
    for part, dataset, expected_site, sequence in (
        ("001", 4011, 3077, "DAG"),
        ("008", 53991, 28866, "GIL"),
    ):
        path = f"data/neotoma/raw/neotoma_pollen_dataset_downloads/part-{part}.json"
        source = json.loads(inputs[path])
        if (
            source.get("source") != "Neotoma"
            or source.get("generated_on") != "2026-04-01"
        ):
            raise ValueError("Neotoma source generation differs")
        matches = [
            row["site"]
            for row in source["rows"]
            if row["site"]["dataset"]["datasetid"] == dataset
        ]
        if len(matches) != 1 or matches[0]["siteid"] != expected_site:
            raise ValueError("Neotoma site/dataset identity differs")
        site = matches[0]
        geometry = json.loads(site["geography"], parse_float=Decimal, parse_int=Decimal)
        if (
            geometry.get("type") != "Point"
            or geometry.get("crs", {}).get("properties", {}).get("name") != "EPSG:4326"
        ):
            raise ValueError("Neotoma geographic representation differs")
        lon, lat = geometry["coordinates"]
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("Neotoma coordinate is out of bounds")
        unit = site["collectionunit"]
        sites[sequence] = {
            "dataset_id": dataset,
            "site_id": expected_site,
            "name": site["sitename"],
            "point_lon_lat": [str(lon), str(lat)],
            "point_crs": "EPSG:4326",
            "collection_unit_id": unit["collectionunitid"],
            "handle": unit["handle"],
            "collection_date": unit["colldate"],
            "collection_location": unit["location"],
            "collection_gps": unit["gpslocation"],
        }
    with ZipFile(
        BytesIO(inputs["data/landclim/raw/landclim_ii_site_metadata.xlsx"])
    ) as archive:
        definitions = {
            row.get("A"): row.get("B")
            for _, row in sheet_rows(archive, "xl/worksheets/sheet1.xml")
        }
        if (
            definitions.get("londd")
            != "decimal degrees longitute (WGS84)"  # codespell:ignore longitute
            or definitions.get("latdd") != "decimal degrees latitude (WGS84)"
        ):
            raise ValueError("LandClim coordinate convention differs")
        if definitions.get("siteradius") != "radius of the site in meters":
            raise ValueError("LandClim radius convention differs")
        rows = sheet_rows(archive, "xl/worksheets/sheet2.xml")
    if [rows[0][1].get(c) for c in "ABCDEF"] != [
        "SiteName",
        "csvfilename",
        "siteType",
        "siteradius",
        "londd",
        "latdd",
    ]:
        raise ValueError("LandClim coordinate axes differ")
    if rows[0][1].get("K") != "DataRestricted/NotRestriced":
        raise ValueError("LandClim restriction axis differs")
    for sequence, expected_row in (("DAG", 979), ("GIL", 994)):
        matches = [
            (number, row) for number, row in rows[1:] if row.get("B") == sequence
        ]
        if len(matches) != 1 or matches[0][0] != expected_row:
            raise ValueError("LandClim sequence identity differs")
        number, row = matches[0]
        lon, lat = Decimal(row["E"]), Decimal(row["F"])
        if (
            not lon.is_finite()
            or not lat.is_finite()
            or not (-180 <= lon <= 180 and -90 <= lat <= 90)
        ):
            raise ValueError("LandClim coordinate is out of bounds")
        sites[sequence]["landclim"] = {
            "row": number,
            "name": row["A"],
            "point_lon_lat": [str(lon), str(lat)],
            "datum": "WGS84",
            "radius_m": row["D"],
            "restriction_label": row["K"],
        }
    return {
        "sources_sha256": SOURCES,
        "sites": sites,
        "physical_core_crosswalk": "not_established",
    }


def main() -> None:
    """Write the retained source claims as JSON on standard output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inspect(args.repository), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
