"""Project bounded archive metadata without inventing counts or chronologies."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any, cast
from xml.etree import ElementTree as ET

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id

from .artifacts import new_artifact
from .coverage import coverage

FIELDS = (
    "core_handle",
    "pollen_doi",
    "retained_site_id",
    "retained_unit_id",
    "identity_disposition",
    "access_declaration",
    "license_declaration",
    "fresh_cores_admitted_by_checked_metadata",
    "potential_new_sites_lower",
    "potential_new_sites_upper",
    "potential_new_cores_lower",
    "potential_new_cores_upper",
    "additional_counts_lower",
    "additional_counts_upper",
    "additional_usable_ages_lower",
    "additional_usable_ages_upper",
    "additional_cereal_panels_lower",
    "additional_cereal_panels_upper",
    "source_capture_utc",
    "archive_report_sha256",
    "register_sha256",
    "scope",
)

UNADMITTED = {
    "metadata_lead_only_core_alias_and_selected_age_model_unresolved",
    "refused_as_fresh_cohort_core_handle_collides_with_retained_core",
    "refused_as_fresh_cohort_core_handle_collides_with_scored_retained_core",
    "refused_as_fresh_retained_core_country_unassigned",
    "refused_as_untouched_prior_numeric_source_processing",
}


def overlap(
    table: pa.Table, report: dict[str, Any], report_sha256: str, register_sha256: str
) -> list[dict[str, Any]]:
    """List checked leads; unknown upper bounds remain explicitly unknown."""
    coverage(table)
    provenance = json.loads(table.schema.metadata[b"bijux.source_register"])
    if (
        report["relational_manifest_sha256"] != provenance["relational_manifest_sha256"]
        or report["neotoma_inventory"]["source_sha256"] != provenance["query_sha256"]
        or report_sha256 != provenance.get("availability_sha256")
    ):
        raise ValueError("Archive report and source register use different inputs")
    rows = table.to_pylist()
    sites = {
        row["source_site_id"]: row["site_id"]
        for row in rows
        if row["entity_kind"] == "site"
    }
    units = {
        row["collection_unit_id"]: row["site_id"]
        for row in rows
        if row["entity_kind"] == "collection_unit"
    }
    leads = report["cross_archive_leads"] + report["epd_metadata_screen"]["named_leads"]
    seen: set[str] = set()
    result = []
    for lead in leads:
        handle = lead["core_handle"]
        if not isinstance(handle, str) or not handle or handle in seen:
            raise ValueError("Archive lead identity is missing or duplicated")
        if lead.get("decision") not in UNADMITTED:
            raise ValueError("Archive lead disposition requires independent review")
        seen.add(handle)
        identity = lead.get("retained_neotoma_identity") or lead
        site_id = identity.get("neotoma_site_id")
        unit_id = identity.get("neotoma_core_id")
        if site_id is not None:
            site_id = positive_native_id(site_id)
        if unit_id is not None:
            unit_id = positive_native_id(unit_id)
        if (site_id is None) != (unit_id is None):
            raise ValueError(
                "Retained archive site and unit IDs must be supplied together"
            )
        if site_id is not None:
            if site_id not in sites:
                raise ValueError(
                    "Claimed retained archive owner is absent from the register"
                )
            if units.get(f"neotoma:collection-unit:{unit_id}") != sites[site_id]:
                raise ValueError("Claimed retained archive unit differs from its site")
        result.append(
            {
                "core_handle": handle,
                "pollen_doi": lead["pangaea_pollen_doi"],
                "retained_site_id": site_id,
                "retained_unit_id": unit_id,
                "identity_disposition": lead["decision"],
                "access_declaration": lead.get(
                    "profile_conditions_of_access",
                    "not assessed in retained comparison",
                ),
                "license_declaration": lead.get("profile_license") or "not established",
                "fresh_cores_admitted_by_checked_metadata": 0,
                "potential_new_sites_lower": 0,
                "potential_new_sites_upper": "unknown",
                "potential_new_cores_lower": 0,
                "potential_new_cores_upper": "unknown",
                "additional_counts_lower": 0,
                "additional_counts_upper": "unknown",
                "additional_usable_ages_lower": 0,
                "additional_usable_ages_upper": "unknown",
                "additional_cereal_panels_lower": 0,
                "additional_cereal_panels_upper": "unknown",
                "source_capture_utc": report["source_capture_utc"],
                "archive_report_sha256": report_sha256,
                "register_sha256": register_sha256,
                "scope": "Metadata-only leads; zero admitted is not evidence of zero additional observations.",
            }
        )
    return sorted(result, key=lambda row: row["core_handle"])


def write_overlap(
    repository: Path,
    register: Path,
    register_sha256: str,
    report: Path,
    report_sha256: str,
    output: Path,
    output_format: str = "csv",
) -> int:
    """Write a non-overwriting artifact after verifying the two input identities."""
    register_raw = register.read_bytes()
    report_raw = report.read_bytes()
    if (
        hashlib.sha256(register_raw).hexdigest() != register_sha256
        or hashlib.sha256(report_raw).hexdigest() != report_sha256
    ):
        raise ValueError("Archive comparison input differs from its expected identity")
    document = json.loads(report_raw)
    records = overlap(
        pq.read_table(pa.BufferReader(register_raw)),
        document,
        report_sha256,
        register_sha256,
    )
    if any(
        isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@"))
        for row in records
        for value in row.values()
    ):
        raise ValueError("Archive value is unsafe for a spreadsheet CSV")
    if output_format == "csv":
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
        content = stream.getvalue().encode("utf-8")
    elif output_format == "svg":
        content = render_overlap(records, register_sha256, report_sha256)
    else:
        raise ValueError("Archive output format must be csv or svg")
    with new_artifact(repository, output, f".{output_format}") as handle:
        handle.write(content)
    return len(records)


def render_overlap(
    records: list[dict[str, Any]], register_sha256: str, report_sha256: str
) -> bytes:
    """Draw checked metadata leads without treating unknown gains as zero."""
    namespace = "http://www.w3.org/2000/svg"
    ET.register_namespace("", namespace)
    svg = ET.Element(
        f"{{{namespace}}}svg",
        {
            "viewBox": "0 0 900 235",
            "role": "img",
            "aria-labelledby": "title description",
        },
    )
    ET.SubElement(
        svg, f"{{{namespace}}}title", {"id": "title"}
    ).text = "Bounded Swedish archive metadata overlap"
    ET.SubElement(
        svg, f"{{{namespace}}}desc", {"id": "description"}
    ).text = "Metadata leads compared to retained site and unit identities; unknown count and chronology gains are not zero."
    ET.SubElement(svg, f"{{{namespace}}}metadata").text = json.dumps(
        {"register_sha256": register_sha256, "archive_report_sha256": report_sha256},
        sort_keys=True,
    )
    ET.SubElement(
        svg, f"{{{namespace}}}style"
    ).text = "text{font:16px sans-serif;fill:#17243b}.heading{font-weight:700;font-size:20px}.box{fill:#eef3f7;stroke:#52677e;stroke-width:1.5}"
    matched = sum(row["retained_site_id"] is not None for row in records)
    lines = [
        (20, 30, "Bounded Swedish archive metadata overlap", "heading"),
        (
            20,
            58,
            "Checked metadata leads; this is not an independent archive census.",
            "",
        ),
        (35, 110, f"{len(records)} checked leads", ""),
        (315, 110, f"{matched} retained site/unit matches", ""),
        (625, 110, f"{len(records) - matched} unresolved identities", ""),
        (
            20,
            175,
            "No checked lead is admitted as a fresh core by these metadata alone.",
            "",
        ),
        (
            20,
            205,
            "Additional counts, usable ages and cereal-panel gains: unknown.",
            "",
        ),
    ]
    for x, width in ((20, 255), (300, 300), (610, 270)):
        ET.SubElement(
            svg,
            f"{{{namespace}}}rect",
            {
                "x": str(x),
                "y": "78",
                "width": str(width),
                "height": "54",
                "rx": "6",
                "class": "box",
            },
        )
    for x, y, label, style in lines:
        attrs = {"x": str(x), "y": str(y)}
        if style:
            attrs["class"] = style
        ET.SubElement(svg, f"{{{namespace}}}text", attrs).text = label
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def main() -> None:
    """Write the bounded archive overlap account."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--format", choices=("csv", "svg"), default="csv")
    args = parser.parse_args()
    print(
        write_overlap(
            args.repository,
            args.register,
            args.register_sha256,
            args.report,
            args.report_sha256,
            args.output,
            args.format,
        )
    )


if __name__ == "__main__":
    main()
