from __future__ import annotations

from collections.abc import Mapping
import csv
import math
from pathlib import Path
from typing import Any, cast

from .vegetation import BROADLEAVED_TREE_TAXA, CONIFER_TAXA


def _markdown_number(value: object) -> str:
    if value is None:
        return "N/A"
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise TypeError(f"Modeled value must be numeric or None: {value!r}")
    return f"{value:.3f}"


def _value_posture(row: Mapping[str, object]) -> str:
    if "landclim_value_posture" not in row:
        return "not recorded"
    value = row["landclim_value_posture"]
    labels = {
        "available": "available",
        "unavailable_source_placeholders_replaced_with_null": "no pollen data",
        "invalid_zero_mass_replaced_with_null": "zero taxon mass",
    }
    if not isinstance(value, str):
        raise ValueError(f"Unknown LandClim value posture: {value!r}")
    if value not in labels:
        raise ValueError(f"Unknown LandClim value posture: {value!r}")
    return labels[value]


def write_json(path: Path, payload: dict[str, object], *, json_module: Any) -> None:
    path.write_text(json_module.dumps(payload, indent=2), encoding="utf-8")


def write_csv(path: Path, payload: dict[str, object]) -> None:
    rows = cast(list[dict[str, Any]], payload["rows"])
    fieldnames = tuple(rows[0]) if rows else ()
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def render_markdown(payload: dict[str, object]) -> str:
    decisions = cast(list[dict[str, Any]], payload["target_decisions"])
    target_rows = "\n".join(
        f"| {row['requested_name']} | {row['target_class']} | {row['lake_decision']} | "
        f"{row['registry_id'] or 'not_applicable'} | {row['lake_area_km2'] if row['lake_area_km2'] is not None else 'not_applicable'} | "
        f"{row['landclim_coverage_posture']} | {row['landclim_window_count']} | "
        f"{row['decision_reason']} |"
        for row in decisions
    )
    most_recent_rows: dict[tuple[str, str], dict[str, Any]] = {}
    rows = cast(list[dict[str, Any]], payload["rows"])
    has_registry_ids = any("registry_id" in row for row in rows)
    for row in rows:
        identity = (str(row["target_name"]), str(row.get("registry_id", "")))
        if identity not in most_recent_rows or int(row["time_start_bp"]) < int(
            most_recent_rows[identity]["time_start_bp"]
        ):
            most_recent_rows[identity] = row
    recent_rows = sorted(
        most_recent_rows.values(),
        key=lambda row: (row["target_name"], row.get("registry_id", "")),
    )
    synthesis_rows = "\n".join(
        f"| {row['target_name']} | "
        f"{str(row.get('registry_id') or ('unresolved' if row.get('target_class') == 'registered_lake' else 'not_applicable')) + ' | ' if has_registry_ids else ''}"
        f"{row['time_label']} | {row['quality_class']} | "
        f"{_value_posture(row)} | "
        f"{_markdown_number(row['forest_cover'])} | "
        f"{_markdown_number(row.get('tree_assigned_cover'))} | "
        f"{_markdown_number(row['open_land_cover'])} | "
        f"{_markdown_number(row['agricultural_land_cover'])} | "
        f"{_markdown_number(row['cereal_type_pollen_cover'])} | "
        f"{_markdown_number(row['rye_pollen_cover'])} | "
        f"{row['sead_site_count_20km']} | {row['human_adna_locality_count_20km']} | "
        f"{row['animal_adna_locality_count_20km']} | {row['cross_proxy_posture']} |"
        for row in recent_rows
    )
    methodology = cast(Mapping[str, object], payload["methodology"])
    identity_header = "SVAR ID | " if has_registry_ids else ""
    identity_separator = "--- | " if has_registry_ids else ""
    return f"""# Southern Sweden temporal land-use synthesis

This surface joins published LandClim time windows to temporally compatible
archaeology and ancient-DNA context around governed named lakes, any additional
ranked Swedish lakes, and named wetland contexts. It makes both modeled-grid
coverage and lake inclusion explicit instead of silently dropping targets.

The governed LandClim grid covers **{payload["landclim_covered_target_count"]} of {payload["target_count"]} targets**. The remaining
**{payload["landclim_uncovered_target_count"]} targets** stay visible below with
no modeled windows rather than receiving inferred values.

## Governed Target Decisions

| Requested target | Class | Decision | SVAR ID | Area km² | LandClim coverage | Windows | Reason |
| --- | --- | --- | --- | ---: | --- | ---: | --- |
{target_rows}

Gullåkra and Vesums mossar remain in this synthesis because the Höje å
archaeological report documents them as wetland project areas with archaeological
context. They are excluded only from the lake-sampling ranking.

## Reading The Joined Evidence

- {methodology["land_cover_rule"]}
- {methodology["cereal_rule"]}
- {methodology["temporal_join_rule"]}
- {methodology["target_coverage_rule"]}
- {methodology["interpretation_rule"]}

The source ET + ST tree-and-tall-shrub proxy and the operational tree-assigned
sum are distinct definitions; neither is a direct local forest measurement.
Tree-assigned conifers: {", ".join(CONIFER_TAXA)}. Broadleaved trees:
{", ".join(BROADLEAVED_TREE_TAXA)}. The assignment is an analytical convention,
not an authenticated source botanical classification.

## Most Recent LandClim Time Slot

| Target | {identity_header}Window | Quality | Availability | Source ET + ST (%) | Tree-assigned (%) | Open land | Agricultural land | Cerealia-type vegetation cover (%) | Rye vegetation cover (%) | SEAD sites | Human aDNA localities | Animal aDNA localities | Posture |
| --- | {identity_separator}--- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
{synthesis_rows}

This table shows the latest source time slot per covered target, even when its
modeled values are unavailable. It does not substitute an older available estimate.
For historical payloads without an availability posture, the table says "not recorded".
The machine-readable JSON and CSV retain all **{payload["time_row_count"]}** published
target-window rows for time navigation and analysis.
"""
