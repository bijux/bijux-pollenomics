"""Map exact source rows to bounded, independently checkable drawing positions."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from typing import Any

from ...swedish_source_use.neotoma_json import native_json_text
from ..observed_profiles.render import depth_axis
from .records import PlateRecords

DRAW_FIELDS = ("panel_id", "page", "table", "marker", "plot_x", "plot_y")


@dataclass(frozen=True)
class Panel:
    """One scale/unit group; a source-age table never becomes an approved age axis."""

    panel_id: str
    role: str
    title: str
    unit: str
    depth_unit: str
    rows: tuple[dict[str, Any], ...]
    depth_min: str | None = None
    depth_max: str | None = None
    value_max: str | None = None


def label(value: Any) -> str:
    """Do not turn an unavailable source label into the text 'None'."""
    if value is None:
        return "unreported"
    if not isinstance(value, str):
        raise ValueError("A source figure label must be text or unavailable")
    return value


def panels(records: PlateRecords) -> tuple[Panel, ...]:
    """Keep dataset, native unit and chronology groups separate, with no lines."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    bounds: dict[tuple[Any, ...], list[Decimal]] = defaultdict(list)
    for row in records.rows:
        role = row["role"]
        key = {"role": role}
        if role == "observed":
            key.update(
                {
                    k: row[k]
                    for k in (
                        "dataset_id",
                        "collection_unit_id",
                        "variable_id",
                        "source_unit",
                        "depth_unit",
                    )
                }
            )
            if row["depth"] is not None:
                bounds[
                    (row["dataset_id"], row["collection_unit_id"], row["depth_unit"])
                ].append(Decimal(row["depth"]))
        elif role == "source_age_support":
            key.update(
                {
                    k: row[k]
                    for k in (
                        "dataset_id",
                        "collection_unit_id",
                        "chronology_id",
                        "source_unit",
                    )
                }
            )
        grouped[native_json_text(key)].append(dict(row))
    result: list[Panel] = []
    for panel_key, original in grouped.items():
        role = original[0]["role"]
        chunks = (
            [original[i : i + 3] for i in range(0, len(original), 3)]
            if role == "source_age_support"
            else [original]
        )
        for chunk_index, rows in enumerate(chunks):
            panel_id = (
                "panel-"
                + sha256(f"{panel_key}:{chunk_index}".encode()).hexdigest()[:24]
            )
            page = len(result) // 6 + 1
            for row in rows:
                row.update(
                    panel_id=panel_id,
                    page=page,
                    table=f"plate-tables/{panel_id}.html",
                    marker="text",
                    plot_x=None,
                    plot_y=None,
                )
            first = rows[0]
            low = high = upper = None
            if role == "observed":
                title = label(first["source_reported_name"] or first["variable_id"])
                depths = bounds[
                    (
                        first["dataset_id"],
                        first["collection_unit_id"],
                        first["depth_unit"],
                    )
                ]
                if depths:
                    lo, hi = min(depths), max(depths)
                    low, high = str(lo), str(hi)
                    eligible = [row for row in rows if row["depth"] is not None]
                    x = depth_axis([lo, hi, *(Decimal(r["depth"]) for r in eligible)])[
                        2
                    ][2:]
                    numeric_rows = [r for r in eligible if r["value"] is not None]
                    values = [Decimal(r["value"]) for r in numeric_rows]
                    maximum = max(values, default=Decimal(0)) or Decimal(1)
                    upper = str(maximum)
                    y = depth_axis([Decimal(0), maximum, *values])[2][2:]
                    numeric = {
                        r["figure_row_id"]: position
                        for r, position in zip(numeric_rows, y, strict=True)
                    }
                    for row, position in zip(eligible, x, strict=True):
                        if row["status"] in {"reported_positive", "reported_zero"}:
                            row.update(
                                marker="zero"
                                if row["status"] == "reported_zero"
                                else "positive",
                                plot_x=0.5 if lo == hi else position,
                                plot_y=numeric[row["figure_row_id"]],
                            )
                        elif row["status"] in {
                            "unreported_not_measured_zero",
                            "unreported_no_observation_rows",
                            "source_value_unavailable",
                        }:
                            row.update(
                                marker="unknown",
                                plot_x=0.5 if lo == hi else position,
                                plot_y=-0.06,
                            )
            elif role == "source_age_support":
                title = "Source age support — not selected or approved"
            else:
                title = {
                    "approved_age": "Approved chronology",
                    "regional": "Regional REVEALS",
                    "local": "Local LOVE",
                    "recent_change": "Recent paired contrast",
                }[role]
            result.append(
                Panel(
                    panel_id,
                    role,
                    title,
                    label(first["source_unit"]),
                    label(first["depth_unit"]),
                    tuple(rows),
                    low,
                    high,
                    upper,
                )
            )
    return tuple(result)
