from __future__ import annotations

from datetime import date
import json
import math
from pathlib import Path

from ....core.files import write_json, write_text
from ....core.filesystem import OwnedTreeWriter
from ...contracts.models import ContextPointRecord
from .chronology import neotoma_age_range_units_supported
from .site_inventory.summaries import validate_neotoma_count_availability

__all__ = [
    "build_neotoma_temporal_review",
    "render_neotoma_temporal_review_markdown",
    "write_neotoma_review_outputs",
]


def build_neotoma_temporal_review(
    rows: list[dict[str, object]],
    records: list[ContextPointRecord],
) -> dict[str, object]:
    """Build one governed Neotoma review of chronology comparability and coverage."""
    source_ids = [_review_site_id(row.get("siteid")) for row in rows]
    if len(set(source_ids)) != len(source_ids):
        raise ValueError("Neotoma review source site IDs must be unique")
    record_ids = [_review_site_id(record.record_id) for record in records]
    if len(set(record_ids)) != len(record_ids):
        raise ValueError("Neotoma review projected site IDs must be unique")
    if not set(record_ids).issubset(source_ids):
        raise ValueError("Neotoma review projected sites must belong to the source")
    record_lookup = dict(zip(record_ids, records, strict=True))
    projected_site_ids = set(record_lookup)
    review_rows: list[dict[str, object]] = []
    posture_counts: dict[str, int] = {}
    for row in rows:
        validate_neotoma_count_availability(row)
        site_id = _review_site_id(row.get("siteid"))
        for field in (
            "dataset_count",
            "sample_count",
            "chronology_count",
            "taxon_count",
            "analysis_unit_count",
        ):
            _review_count(row.get(field), field=field)
        record = record_lookup.get(site_id)
        semantics: dict[str, object] = {}
        if record is not None and isinstance(record.temporal_semantics, dict):
            semantics = record.temporal_semantics
        projected = record is not None
        posture = _review_text(semantics.get("comparability_posture"))
        if projected:
            posture = posture or "unresolved"
            posture_counts[posture] = posture_counts.get(posture, 0) + 1
        else:
            posture = "unresolved"
        age_ranges = _age_ranges(row)
        source_bp_ranges = _source_bp_labelled_age_ranges(row)
        calendar_comparable_ranges = _calendar_comparable_bp_system_age_ranges(row)
        bp_context_posture = _bp_context_posture(row)
        collection_units = row.get("collectionunits")
        review_rows.append(
            {
                "site_id": site_id,
                "site_name": _review_text(row.get("sitename")),
                "country": str(
                    record.country if record is not None else "UNASSIGNED"
                ).strip(),
                "projection_status": (
                    "governed_country_projection"
                    if projected
                    else "excluded_from_governed_country_projection"
                ),
                "projection_exclusion_reason": (
                    "" if projected else "country_assignment_not_accepted"
                ),
                "comparability_posture": posture,
                "temporal_window_label": _review_text(
                    semantics.get("temporal_window_label")
                ),
                "summary_label": _review_text(semantics.get("summary_label")),
                "dataset_count": _review_count(
                    row.get("dataset_count"), field="dataset_count"
                ),
                "collection_unit_count": len(collection_units)
                if isinstance(collection_units, list)
                else 0,
                "sample_count": _review_count(
                    row.get("sample_count"), field="sample_count"
                ),
                "compact_chronology_row_count": _review_count(
                    row.get("chronology_count"), field="chronology_count"
                ),
                "bp_context_posture": bp_context_posture,
                "source_bp_labelled_age_range_count": len(source_bp_ranges),
                "calendar_comparable_bp_system_age_range_count": len(
                    calendar_comparable_ranges
                ),
                "all_age_range_count": len(age_ranges),
                "source_bp_labelled_age_range_units": [
                    _review_text(age_range.get("units"))
                    for age_range in source_bp_ranges
                    if _review_text(age_range.get("units"))
                ],
                "calendar_comparable_bp_system_age_range_units": [
                    _review_text(age_range.get("units"))
                    for age_range in calendar_comparable_ranges
                    if _review_text(age_range.get("units"))
                ],
                "all_age_range_units": [
                    _review_text(age_range.get("units"))
                    for age_range in age_ranges
                    if _review_text(age_range.get("units"))
                ],
                "comparison_note": _review_text(semantics.get("comparison_note")),
            }
        )
    review_rows.sort(
        key=lambda row: (
            str(row["comparability_posture"]),
            str(row["site_name"]).casefold(),
            str(row["site_id"]),
        )
    )
    projected_rows = [
        row for row in rows if _review_site_id(row.get("siteid")) in projected_site_ids
    ]
    coverage_summary = _coverage_summary(projected_rows)
    excluded_site_ids = sorted(
        {
            _review_site_id(row.get("siteid"))
            for row in rows
            if _review_site_id(row.get("siteid")) not in projected_site_ids
        }
    )
    return {
        "schema_version": (
            "neotoma-temporal-review.v6"
            if any(
                row[field] is None
                for row in review_rows
                for field in ("dataset_count", "compact_chronology_row_count")
            )
            else "neotoma-temporal-review.v5"
            if any(row["sample_count"] is None for row in review_rows)
            else "neotoma-temporal-review.v4"
        ),
        "generated_on": str(date.today()),
        "row_count": len(review_rows),
        "source_site_denominator": len(rows),
        "governed_country_projected_site_count": len(projected_site_ids),
        "excluded_site_count": len(excluded_site_ids),
        "excluded_site_ids": excluded_site_ids,
        "comparability_posture_counts": posture_counts,
        "coverage_summary": coverage_summary,
        "rows": review_rows,
    }


def write_neotoma_review_outputs(
    output_root: Path,
    *,
    rows: list[dict[str, object]],
    records: list[ContextPointRecord],
    writer: OwnedTreeWriter | None = None,
) -> None:
    """Write checked-in Neotoma review packets beside normalized outputs."""
    review_root = Path(output_root) / "review"
    if writer is None:
        review_root.mkdir(parents=True, exist_ok=True)
    temporal_review = build_neotoma_temporal_review(rows, records)
    write_json(review_root / "temporal_review.json", temporal_review, writer=writer)
    write_text(
        review_root / "temporal_review.md",
        render_neotoma_temporal_review_markdown(temporal_review),
        writer=writer,
    )
    write_text(
        review_root / "temporal_review.csv",
        _render_review_csv(temporal_review["rows"]),
        writer=writer,
    )


def render_neotoma_temporal_review_markdown(payload: dict[str, object]) -> str:
    """Render the Neotoma temporal review in plain repository markdown."""
    schema = payload.get("schema_version")
    if schema is not None and schema not in {
        "neotoma-temporal-review.v4",
        "neotoma-temporal-review.v5",
        "neotoma-temporal-review.v6",
    }:
        raise ValueError("Unsupported Neotoma temporal review schema")
    rows = payload.get("rows", [])
    if not isinstance(rows, list):
        rows = []
    if schema == "neotoma-temporal-review.v4" and any(
        isinstance(row, dict) and "sample_count" in row and row["sample_count"] is None
        for row in rows
    ):
        raise ValueError(
            "Neotoma temporal review v4 cannot contain an unavailable sample count"
        )
    if schema in {"neotoma-temporal-review.v4", "neotoma-temporal-review.v5"} and any(
        isinstance(row, dict)
        and any(
            field in row and row[field] is None
            for field in ("dataset_count", "compact_chronology_row_count")
        )
        for row in rows
    ):
        raise ValueError(
            "Neotoma temporal review requires v6 for unavailable dataset or chronology counts"
        )
    counts = payload.get("comparability_posture_counts", {})
    if not isinstance(counts, dict):
        counts = {}
    coverage_summary = payload.get("coverage_summary", {})
    if not isinstance(coverage_summary, dict):
        coverage_summary = {}
    summary = (
        "\n".join(f"- {key}: `{value}`" for key, value in sorted(counts.items()))
        or "- unresolved: `0`"
    )
    coverage_lines = ""
    if coverage_summary:
        coverage_lines = "\n".join(
            [
                f"- Sites with age ranges: `{coverage_summary.get('site_count_with_age_ranges', 0)}`",
                f"- Sites with source BP-labelled context: `{coverage_summary.get('site_count_with_source_bp_labelled_context', 0)}`",
                f"- Sites with calendar-comparable BP-system context: `{coverage_summary.get('site_count_with_calendar_comparable_bp_system_context', 0)}`",
                f"- Sites with non-comparable BP-system context only: `{coverage_summary.get('site_count_with_noncomparable_bp_system_context_only', 0)}`",
                f"- Sites with compact chronology rows: `{coverage_summary.get('site_count_with_compact_chronology_rows', 0)}`",
                f"- Sites with non-BP age-range context only: `{coverage_summary.get('site_count_with_non_bp_age_range_context_only', 0)}`",
                f"- Sites without age-range context: `{coverage_summary.get('site_count_without_age_range_context', 0)}`",
                f"- Sites without source BP-labelled context: `{coverage_summary.get('site_count_without_source_bp_labelled_context', 0)}`",
                f"- Compact numeric site intervals: `{coverage_summary.get('compact_numeric_site_interval_count', 0)}`",
                f"- Sites without compact numeric intervals: `{coverage_summary.get('site_count_without_compact_numeric_interval', 0)}`",
                f"- Sites with non-continuous age-range context: `{coverage_summary.get('site_count_with_non_continuous_age_range_context', 0)}`",
                f"- Capture posture: `{coverage_summary.get('chronology_capture_posture', 'unknown')}`",
            ]
        )
    table_rows = "\n".join(
        (
            f"| {row.get('site_name', 'Unknown')} (`{row.get('site_id', '')}`) | "
            f"{row.get('country', '') or 'Unknown'} | "
            f"{row.get('projection_status', '') or 'unknown'} | "
            f"{row.get('comparability_posture', '') or 'unresolved'} | "
            f"{row.get('summary_label', '') or 'Unresolved time semantics'} | "
            f"{row.get('bp_context_posture', '') or 'unknown'} | "
            f"{row.get('source_bp_labelled_age_range_count', 0)} | "
            f"{row.get('calendar_comparable_bp_system_age_range_count', 0)} | "
            f"{row.get('compact_chronology_row_count') if row.get('compact_chronology_row_count') is not None else 'unavailable'} |"
        )
        for row in rows
    )
    if not table_rows:
        table_rows = (
            "| No reviewed sites | Unknown | unknown | unresolved | "
            "Unresolved time semantics | unknown | 0 | 0 | 0 |"
        )
    return f"""# Neotoma temporal review

This review keeps Neotoma pollen sites honest about chronology comparability. A source label containing BP is context, not proof of calendar comparability: uncalibrated radiocarbon and varve systems remain explicitly non-comparable. Even calendar-comparable systems are not emitted as one compact site interval because extrema across datasets and samples do not prove continuous evidence between their endpoints. Numeric map chronology comes from admitted sample-owned relational claims.

- Reviewed source sites: `{payload.get("source_site_denominator", payload.get("row_count", 0))}`
- Governed-country projected sites: `{payload.get("governed_country_projected_site_count", 0)}`
- Excluded unassigned sites: `{payload.get("excluded_site_count", 0)}`
{summary}
{coverage_lines}

| Site | Country | Projection status | Comparability posture | Time summary | BP context posture | Source BP-labelled ranges | Calendar-comparable BP-system ranges | Compact chronology rows |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: |
{table_rows}
"""


def _render_review_csv(rows: object) -> str:
    if not isinstance(rows, list) or not rows:
        return ""
    fieldnames = list(rows[0].keys())
    rendered_rows = [",".join(fieldnames)]
    for row in rows:
        if not isinstance(row, dict):
            continue
        rendered_rows.append(
            ",".join(
                "unavailable"
                if fieldname
                in {"sample_count", "dataset_count", "compact_chronology_row_count"}
                and row.get(fieldname) is None
                else _csv_cell(row.get(fieldname, ""))
                for fieldname in fieldnames
            )
        )
    return "\n".join(rendered_rows) + "\n"


def _csv_cell(value: object) -> str:
    text = (
        json.dumps(value, ensure_ascii=False) if isinstance(value, list) else str(value)
    )
    escaped = text.replace('"', '""')
    if any(token in escaped for token in (",", '"', "\n")):
        return f'"{escaped}"'
    return escaped


def _review_site_id(value: object) -> str:
    """Bind source and projected identities to a positive native integer."""
    if isinstance(value, bool):
        raise ValueError("Neotoma review site ID must be a positive integer")
    if type(value) is int:
        number = value
    elif isinstance(value, str) and value.isascii() and value.isdecimal():
        number = int(value)
    else:
        raise ValueError("Neotoma review site ID must be a positive integer")
    if number <= 0:
        raise ValueError("Neotoma review site ID must be a positive integer")
    return str(number)


def _review_count(value: object, *, field: str) -> int | None:
    """Preserve unavailable counts and refuse malformed or negative totals."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"Neotoma {field} must be a nonnegative integer count")
    if isinstance(value, int):
        result = value
    elif (
        isinstance(value, float)
        and math.isfinite(value)
        and value.is_integer()
        or isinstance(value, str)
        and value.isascii()
        and value.isdecimal()
    ):
        result = int(value)
    else:
        raise ValueError(f"Neotoma {field} must be a nonnegative integer count")
    if result < 0:
        raise ValueError(f"Neotoma {field} must be a nonnegative integer count")
    return result


def _coverage_summary(rows: list[dict[str, object]]) -> dict[str, int | str]:
    site_count_with_age_ranges = sum(1 for row in rows if _age_ranges(row))
    site_count_with_source_bp_labelled_context = sum(
        1 for row in rows if _source_bp_labelled_age_ranges(row)
    )
    site_count_with_calendar_comparable_bp_system_context = sum(
        1 for row in rows if _calendar_comparable_bp_system_age_ranges(row)
    )
    site_count_with_noncomparable_bp_system_context_only = sum(
        1
        for row in rows
        if _source_bp_labelled_age_ranges(row)
        and not _calendar_comparable_bp_system_age_ranges(row)
    )
    site_count_with_compact_chronology_rows = sum(
        1
        for row in rows
        if (_review_count(row.get("chronology_count"), field="chronology_count") or 0)
        > 0
    )
    site_count_with_source_bp_labelled_context_but_no_compact_chronology_rows = sum(
        1
        for row in rows
        if _source_bp_labelled_age_ranges(row)
        and _review_count(row.get("chronology_count"), field="chronology_count") == 0
    )
    site_count_with_source_bp_labelled_context_and_compact_chronology_rows = sum(
        1
        for row in rows
        if _source_bp_labelled_age_ranges(row)
        and (_review_count(row.get("chronology_count"), field="chronology_count") or 0)
        > 0
    )
    site_count_with_non_bp_age_range_context_only = sum(
        1 for row in rows if _bp_context_posture(row) == "non_bp_context_only"
    )
    site_count_without_age_range_context = sum(
        1 for row in rows if _bp_context_posture(row) == "no_age_range_context"
    )
    unavailable_chronology = sum(row.get("chronology_count") is None for row in rows)
    chronology_capture_posture = _chronology_capture_posture(
        site_count_with_source_bp_labelled_context=(
            site_count_with_source_bp_labelled_context
        ),
        site_count_with_calendar_comparable_bp_system_context=(
            site_count_with_calendar_comparable_bp_system_context
        ),
        site_count_with_compact_chronology_rows=(
            site_count_with_compact_chronology_rows
        ),
    )
    return {
        "site_count_with_age_ranges": site_count_with_age_ranges,
        "site_count_with_source_bp_labelled_context": site_count_with_source_bp_labelled_context,
        "site_count_with_calendar_comparable_bp_system_context": site_count_with_calendar_comparable_bp_system_context,
        "site_count_with_noncomparable_bp_system_context_only": site_count_with_noncomparable_bp_system_context_only,
        "site_count_with_compact_chronology_rows": site_count_with_compact_chronology_rows,
        "site_count_with_source_bp_labelled_context_but_no_compact_chronology_rows": site_count_with_source_bp_labelled_context_but_no_compact_chronology_rows,
        "site_count_with_source_bp_labelled_context_and_compact_chronology_rows": site_count_with_source_bp_labelled_context_and_compact_chronology_rows,
        "site_count_with_non_bp_age_range_context_only": site_count_with_non_bp_age_range_context_only,
        "site_count_without_age_range_context": site_count_without_age_range_context,
        "site_count_without_source_bp_labelled_context": len(rows)
        - site_count_with_source_bp_labelled_context,
        "compact_numeric_site_interval_count": 0,
        "site_count_without_compact_numeric_interval": len(rows),
        "site_count_with_non_continuous_age_range_context": site_count_with_age_ranges,
        **(
            {
                "site_count_with_unavailable_compact_chronology_count": unavailable_chronology
            }
            if unavailable_chronology
            else {}
        ),
        "chronology_capture_posture": (
            "compact_chronology_availability_incomplete"
            if unavailable_chronology
            else chronology_capture_posture
        ),
    }


def _review_text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _age_ranges(row: dict[str, object]) -> list[dict[str, object]]:
    age_ranges = row.get("age_ranges")
    if not isinstance(age_ranges, list):
        return []
    return [age_range for age_range in age_ranges if isinstance(age_range, dict)]


def _source_bp_labelled_age_ranges(
    row: dict[str, object],
) -> list[dict[str, object]]:
    return [
        age_range
        for age_range in _age_ranges(row)
        if "bp" in _review_text(age_range.get("units")).casefold()
    ]


def _calendar_comparable_bp_system_age_ranges(
    row: dict[str, object],
) -> list[dict[str, object]]:
    return [
        age_range
        for age_range in _age_ranges(row)
        if neotoma_age_range_units_supported(_review_text(age_range.get("units")))
    ]


def _bp_context_posture(row: dict[str, object]) -> str:
    if _calendar_comparable_bp_system_age_ranges(row):
        count = _review_count(row.get("chronology_count"), field="chronology_count")
        if count is None:
            return "calendar_comparable_system_chronology_count_unavailable"
        if count > 0:
            return "calendar_comparable_system_with_compact_chronology_rows"
        return "calendar_comparable_system_context_only"
    if _source_bp_labelled_age_ranges(row):
        return "noncomparable_bp_system_context_only"
    if _age_ranges(row):
        return "non_bp_context_only"
    return "no_age_range_context"


def _chronology_capture_posture(
    *,
    site_count_with_source_bp_labelled_context: int,
    site_count_with_calendar_comparable_bp_system_context: int,
    site_count_with_compact_chronology_rows: int,
) -> str:
    if site_count_with_compact_chronology_rows > 0:
        return "compact_context_with_separate_sample_chronology"
    if site_count_with_calendar_comparable_bp_system_context > 0:
        return "calendar_comparable_system_context_without_compact_chronology"
    if site_count_with_source_bp_labelled_context > 0:
        return "noncomparable_bp_system_context_only"
    return "no_source_bp_labelled_context"
