"""Render a source-register coverage flow from an identified Parquet artifact."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from typing import Any, cast
from xml.etree import ElementTree as ET

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from .artifacts import new_artifact
from .model import OWNER_DISPOSITIONS, current_admission
from .parquet import LEGACY_SCHEMA, SCHEMA

ENTITY_KEY = {
    "site": "site_id",
    "collection_unit": "collection_unit_id",
    "dataset": "dataset_id",
    "sample": "sample_id",
}
SVG = "http://www.w3.org/2000/svg"


def coverage(table: pa.Table) -> dict[str, Any]:
    """Validate entity keys and summarize their recorded country support."""
    schema = table.schema.remove_metadata()
    if schema != SCHEMA and schema != LEGACY_SCHEMA:
        raise ValueError("Register schema differs")
    metadata = table.schema.metadata or {}
    provenance = json.loads(metadata[b"bijux.source_register"])
    expected_version = (
        "swedish-source-register.v2"
        if schema == SCHEMA
        else "swedish-source-register.v1"
    )
    if provenance.get("schema_version") != expected_version:
        raise ValueError("Register provenance schema differs")
    rows = table.to_pylist()
    if provenance.get("source_partition") != "neotoma" or any(
        row["source_partition"] != "neotoma" for row in rows
    ):
        raise ValueError("Coverage requires the Neotoma source partition")
    index: dict[str, dict[str, dict[str, Any]]] = {key: {} for key in ENTITY_KEY}
    for row in rows:
        kind = row["entity_kind"]
        if kind not in ENTITY_KEY:
            raise ValueError("Unknown register entity kind")
        required = {
            "site": (),
            "collection_unit": ("collection_unit_id",),
            "dataset": ("collection_unit_id", "dataset_id"),
            "sample": ("collection_unit_id", "dataset_id", "sample_id"),
        }[kind]
        for child in ("collection_unit_id", "dataset_id", "sample_id"):
            if (child in required) != (row[child] is not None):
                raise ValueError("Register entity carries inconsistent child keys")
        if kind == "sample" and (
            not isinstance(row["screen_status"], str)
            or not isinstance(row["lra_admission_status"], str)
            or not isinstance(row["reason_codes"], list)
            or not isinstance(row["owned_comparable_age_claim_ids"], list)
        ):
            raise ValueError("Sample screen outcome is missing")
        if kind != "sample" and any(
            row[key] is not None
            for key in (
                "screen_status",
                "lra_admission_status",
                "reason_codes",
                "owned_comparable_age_claim_ids",
            )
        ):
            raise ValueError("Only samples carry screen outcomes")
        if schema == SCHEMA:
            if (
                row["physical_group_id"] is not None
                or row["physical_group_status"] != "unresolved"
            ):
                raise ValueError("Physical grouping is not established")
            disposition = row["source_owner_disposition"]
            if kind in {"dataset", "sample"} and disposition not in OWNER_DISPOSITIONS:
                raise ValueError("Source owner disposition is invalid")
            if kind in {"site", "collection_unit"} and disposition is not None:
                raise ValueError("Source owner disposition is not dataset-scoped")
            expected_admission = (
                current_admission(disposition) if kind == "sample" else None
            )
            if row["current_lra_admission_status"] != expected_admission:
                raise ValueError("Current admission is inconsistent with source owner")
        key = row[ENTITY_KEY[kind]]
        if not isinstance(key, str) or not key or key in index[kind]:
            raise ValueError("Missing or duplicate register entity")
        index[kind][key] = row
    sites = index["site"]
    native_ids = [row["source_site_id"] for row in sites.values()]
    if any(type(value) is not int or value <= 0 for value in native_ids) or len(
        native_ids
    ) != len(set(native_ids)):
        raise ValueError("Missing or duplicate native site identity")
    if schema == SCHEMA and any(
        type(row["source_label_sweden"]) is not bool
        or not (
            row["source_label_sweden"]
            or row["country_code"] == "SE"
            or row["query_member"]
        )
        for row in sites.values()
    ):
        raise ValueError("Site is outside the declared source union")
    for kind, entities in index.items():
        for row in entities.values():
            site = sites.get(row["site_id"])
            if site is None or any(
                row[key] != site[key]
                for key in (
                    "country_code",
                    "query_member",
                    "source_partition",
                    "source_site_id",
                    "source_name",
                    "source_geopolitical",
                    "country_decision_method",
                    "country_decision_status",
                    "country_ambiguity_reason",
                    "boundary_version",
                )
            ):
                raise ValueError("Entity differs from its site membership")
            if (
                schema == SCHEMA
                and row["source_label_sweden"] != site["source_label_sweden"]
            ):
                raise ValueError("Entity differs from its source-country label")
            if kind in {"dataset", "sample"}:
                unit = index["collection_unit"].get(row["collection_unit_id"])
                if unit is None or unit["site_id"] != row["site_id"]:
                    raise ValueError("Entity differs from its collection-unit owner")
            if kind == "sample":
                dataset = index["dataset"].get(row["dataset_id"])
                if (
                    dataset is None
                    or any(
                        dataset[k] != row[k] for k in ("site_id", "collection_unit_id")
                    )
                    or (
                        schema == SCHEMA
                        and dataset["source_owner_disposition"]
                        != row["source_owner_disposition"]
                    )
                ):
                    raise ValueError("Sample differs from its dataset owner")
    countries = sorted({row["country_code"] for row in sites.values()})
    return {
        "provenance": provenance,
        "query_sites": sum(bool(row["query_member"]) for row in sites.values()),
        "source_label_sweden_sites": sum(
            row["source_label_sweden"] for row in sites.values()
        )
        if schema == SCHEMA
        else None,
        "assigned_sweden_sites": sum(
            row["country_code"] == "SE" for row in sites.values()
        ),
        "totals": {kind: len(entities) for kind, entities in index.items()},
        "countries": {
            country: {
                kind: sum(row["country_code"] == country for row in entities.values())
                for kind, entities in index.items()
            }
            for country in countries
        },
        "sample_screen": dict(
            sorted(
                Counter(
                    row["screen_status"] for row in index["sample"].values()
                ).items()
            )
        ),
    }


def render_flow(summary: dict[str, Any], register_sha256: str) -> bytes:
    """Render counts as a bounded source-coverage diagram, not LRA results."""
    ET.register_namespace("", SVG)
    countries = summary["countries"]
    height = 405 + 28 * len(countries)
    svg = ET.Element(
        f"{{{SVG}}}svg",
        {
            "viewBox": f"0 0 1000 {height}",
            "role": "img",
            "aria-labelledby": "title description",
        },
    )
    ET.SubElement(
        svg, f"{{{SVG}}}title", {"id": "title"}
    ).text = "Swedish Neotoma source register coverage"
    ET.SubElement(
        svg, f"{{{SVG}}}desc", {"id": "description"}
    ).text = "Recorded source coverage, with unresolved country assignments retained. This is not reconstruction readiness or a national census."
    ET.SubElement(svg, f"{{{SVG}}}metadata").text = json.dumps(
        {"register_sha256": register_sha256, "source": summary["provenance"]},
        sort_keys=True,
    )
    style = ET.SubElement(svg, f"{{{SVG}}}style")
    style.text = "text{font:16px sans-serif;fill:#17243b}.heading{font-weight:700;font-size:20px}.box{fill:#eef3f7;stroke:#52677e;stroke-width:1.5}.arrow{stroke:#52677e;stroke-width:2}"

    def text(x: int, y: int, value: str, cls: str = "") -> None:
        attrs = {"x": str(x), "y": str(y)}
        if cls:
            attrs["class"] = cls
        ET.SubElement(svg, f"{{{SVG}}}text", attrs).text = value

    text(20, 30, "Swedish Neotoma source register coverage", "heading")
    text(
        20,
        56,
        "Source membership and retained screen; not LRA readiness or a national census.",
    )
    totals = summary["totals"]
    labels = [
        f"Query: {summary['query_sites']} sites",
        f"Assigned Sweden: {summary['assigned_sweden_sites']} sites",
        f"Source-labelled: {summary['source_label_sweden_sites']} sites"
        if summary["source_label_sweden_sites"] is not None
        else "Source label: unavailable (v1)",
        f"Union: {totals['site']} sites",
        f"{totals['collection_unit']} units → {totals['dataset']} datasets → {totals['sample']} samples",
    ]
    boxes = [
        (20, 80, 240),
        (20, 148, 240),
        (20, 216, 240),
        (310, 148, 190),
        (550, 148, 430),
    ]
    for (x, y, width), label in zip(boxes, labels, strict=True):
        ET.SubElement(
            svg,
            f"{{{SVG}}}rect",
            {
                "x": str(x),
                "y": str(y),
                "width": str(width),
                "height": "56",
                "rx": "6",
                "class": "box",
            },
        )
        text(x + 10, y + 33, label)
    ET.SubElement(
        svg,
        f"{{{SVG}}}path",
        {
            "d": "M 260 108 H 285 V 176 H 310 M 260 176 H 310 M 260 244 H 285 V 176 M 500 176 H 550",
            "class": "arrow",
            "fill": "none",
        },
    )
    text(
        20, 312, "Country assignment  ·  sites / units / datasets / samples", "heading"
    )
    for index, (country, counts) in enumerate(sorted(countries.items())):
        text(
            20,
            343 + index * 28,
            f"{country}: {counts['site']} / {counts['collection_unit']} / {counts['dataset']} / {counts['sample']}",
        )
    text(
        20,
        height - 20,
        "Unassigned records remain unresolved; source labels do not establish geography.",
    )
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def write_flow(
    repository: Path, source: Path, source_sha256: str, output: Path
) -> None:
    """Read identified bytes and create a new artifact without overwriting."""
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != source_sha256:
        raise ValueError("Register bytes differ from their expected identity")
    image = render_flow(coverage(pq.read_table(pa.BufferReader(raw))), source_sha256)
    with new_artifact(repository, output, ".svg") as handle:
        handle.write(image)


def main() -> None:
    """Render coverage for a source-bound register."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write_flow(args.repository, args.input, args.input_sha256, args.output)


if __name__ == "__main__":
    main()
