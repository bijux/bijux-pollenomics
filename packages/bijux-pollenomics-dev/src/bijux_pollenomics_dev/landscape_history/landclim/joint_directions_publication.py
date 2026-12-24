"""Publish paired modeled-cell directions on the retained LandClim support."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

from . import joint_directions
from .inputs import SOURCE, load_cells
from .joint_directions import sign, summarize
from .represented_comparison import represented_comparison


def _difference(younger: float, older: float) -> float:
    return float(Fraction.from_float(younger) - Fraction.from_float(older))


def calculate(repository: Path) -> dict[str, Any]:
    """Bind paired rows to the represented-cell producer and source identities."""
    source = represented_comparison(repository)
    windows = {
        (cell.grid_id, cell.younger_bp, cell.older_bp): cell
        for cell in load_cells(repository)
    }
    grids = sorted({key[0] for key in windows})
    result: dict[str, Any] = {
        "source_identity": source["source_identity"],
        "published_source_sha256": source["published_source_sha256"],
        "represented_owner_sha256": source["direct_owner_sha256"],
        "comparison": "0–100 BP minus 100–350 BP",
        "area_scope": "whole one-degree Swedish-centred cells, not Swedish land area",
        "sign_scope": "exact signs of supplied binary64 modeled means; not joint uncertainty",
        "sensitivity_threshold_pp": 0.001,
        "joint_uncertainty": "unavailable; statistical direction not established",
        "rows": [],
        "cohorts": {},
    }
    for cohort, group in source["cohorts"].items():
        by_id = {row["grid_id"]: row for row in group["members"]}
        cohort_rows = []
        for grid_id in grids:
            young = windows[(grid_id, 0, 100)]
            old = windows[(grid_id, 100, 350)]
            member = by_id.get(grid_id)
            row: dict[str, Any] = {
                "cohort": cohort,
                "grid_id": grid_id,
                "longitude": young.longitude,
                "latitude": young.latitude,
                "younger_quality": young.quality,
                "older_quality": old.quality,
                "younger_status": young.status,
                "older_status": old.status,
                "status": "paired" if member is not None else "not_in_cohort",
                "ol_older": None,
                "ol_younger": None,
                "al_older": None,
                "al_younger": None,
                "weight_km2": None,
                "ol_change": None,
                "al_change": None,
                "remainder_change": None,
                "ol_sign": None,
                "al_sign": None,
                "ol_sensitivity": None,
                "al_sensitivity": None,
                "joint_uncertainty": "unavailable" if member is not None else None,
                "ol_uncertainty_sign": "unresolved" if member is not None else None,
                "al_uncertainty_sign": "unresolved" if member is not None else None,
            }
            if member is not None:
                if any(
                    member["source_AL"][period] > member["source_OL"][period]
                    for period in ("younger", "older")
                ):
                    raise ValueError("published cereals exceed open land")
                ol = _difference(
                    member["source_OL"]["younger"], member["source_OL"]["older"]
                )
                al = _difference(
                    member["source_AL"]["younger"], member["source_AL"]["older"]
                )
                remaining = float(
                    Fraction.from_float(member["source_OL"]["younger"])
                    - Fraction.from_float(member["source_AL"]["younger"])
                    - Fraction.from_float(member["source_OL"]["older"])
                    + Fraction.from_float(member["source_AL"]["older"])
                )
                row.update(
                    ol_older=member["source_OL"]["older"],
                    ol_younger=member["source_OL"]["younger"],
                    al_older=member["source_AL"]["older"],
                    al_younger=member["source_AL"]["younger"],
                    weight_km2=member["weight_km2"],
                    ol_change=ol,
                    al_change=al,
                    remainder_change=remaining,
                    ol_sign=sign(ol),
                    al_sign=sign(al),
                    ol_sensitivity=sign(ol, tolerance=0.001),
                    al_sensitivity=sign(al, tolerance=0.001),
                )
                cohort_rows.append(row)
            result["rows"].append(row)
        result["cohorts"][cohort] = summarize(cohort_rows)
    owner = Path(__file__).resolve()
    expected = (
        repository.resolve()
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim"
    )
    if (
        owner.parent != expected
        or Path(__file__).is_symlink()
        or Path(str(joint_directions.__file__)).resolve()
        != expected / "joint_directions.py"
    ):
        raise ValueError("publication owner outside requested checkout")
    if (
        hashlib.sha256((repository / SOURCE).read_bytes()).hexdigest()
        != source["source_identity"][SOURCE]
    ):
        raise ValueError("source changed while constructing paired directions")
    result["direction_owner_sha256"] = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (owner, owner.with_name("joint_directions.py"))
    }
    return result


def publish(repository: Path, destination: Path) -> None:
    """Write a new source-linked diagnostic without replacing an existing owner."""
    repository = repository.resolve()
    destination = destination.resolve()
    if not destination.is_relative_to(repository):
        raise ValueError("destination must be within the repository")
    result = calculate(repository)
    destination.mkdir(parents=True, exist_ok=False)
    try:
        (destination / "receipt.json").write_text(
            json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        fields = list(result["rows"][0])
        with (destination / "joint-directions.csv").open(
            "w", newline="", encoding="utf-8"
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(result["rows"])
        _map(destination / "quadrant-map.svg", result["rows"])
    except BaseException:
        for name in ("receipt.json", "joint-directions.csv", "quadrant-map.svg"):
            (destination / name).unlink(missing_ok=True)
        destination.rmdir()
        raise


def verify_publication(repository: Path, generated: Path) -> None:
    """Compare each published member with a fresh generated copy."""
    retained = repository / "reports/science/swedish-landscape-history/joint-directions"
    for name in ("receipt.json", "joint-directions.csv", "quadrant-map.svg"):
        if (retained / name).read_bytes() != (generated / name).read_bytes():
            raise ValueError(f"Published output differs from generated output: {name}")


def _map(path: Path, rows: list[dict[str, Any]]) -> None:
    colors = {
        "decrease/decrease": "#346a8a",
        "increase/increase": "#b65638",
        "decrease/increase": "#7a4d9a",
        "increase/decrease": "#bd8d28",
    }
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": "0 0 700 500",
            "role": "img",
            "aria-label": "Fixed-cohort modeled cell direction pairs",
        },
    )
    ET.SubElement(
        svg, "title"
    ).text = "Paired OL and cereal directions: fixed eight-window cohort"
    ET.SubElement(
        svg, "text", {"x": "15", "y": "25"}
    ).text = "Swedish-centred full cells; cell symbols show OL then cereal direction"
    for row in rows:
        if row["cohort"] != "fixed_recent":
            continue
        key = f"{row['ol_sign']}/{row['al_sign']}"
        x = 20 + (row["longitude"] - 10) * 25
        y = 455 - (row["latitude"] - 55) * 27
        cell = ET.SubElement(
            svg,
            "rect",
            {
                "x": str(x),
                "y": str(y),
                "width": "24",
                "height": "26",
                "fill": colors.get(key, "#e4d4ae")
                if row["status"] == "paired"
                else "#bcbcbc",
                "stroke": "white",
            },
        )
        ET.SubElement(
            cell, "title"
        ).text = (
            f"{row['grid_id']}: {key if row['status'] == 'paired' else 'not in cohort'}"
        )
        ET.SubElement(
            svg, "text", {"x": str(x + 1), "y": str(y + 10), "font-size": "7"}
        ).text = row["grid_id"]
        symbols = {"increase": "+", "decrease": "-", "tie": "0"}
        symbol = (
            symbols[row["ol_sign"]] + symbols[row["al_sign"]]
            if row["status"] == "paired"
            else "NA"
        )
        ET.SubElement(
            svg, "text", {"x": str(x + 2), "y": str(y + 21), "font-size": "9"}
        ).text = symbol
    for i, (label, color) in enumerate(colors.items()):
        ET.SubElement(
            svg, "text", {"x": "390", "y": str(75 + i * 24), "fill": color}
        ).text = label
    ET.SubElement(
        svg, "text", {"x": "390", "y": "180", "font-size": "12"}
    ).text = "+ increase, - decrease, 0 tie; NA unavailable"
    ET.ElementTree(svg).write(path, encoding="unicode", xml_declaration=True)


def main() -> None:
    """Publish the source-bound comparison to a new output directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    publish(args.repository, args.output)


if __name__ == "__main__":
    main()
