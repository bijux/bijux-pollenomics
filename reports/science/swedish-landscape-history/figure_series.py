"""Keep original window means, spatial extrema and missingness in figure data."""

from __future__ import annotations

from collections.abc import Sequence
from math import ceil, isfinite
from typing import Any


def _grid_count(row: dict[str, Any]) -> int:
    count = row["count"]
    if type(count) is not int or count < 0:
        raise ValueError("Invalid grid support count")
    return count


def preflight_plot_rows(rows: Sequence[dict[str, Any]], metrics: Sequence[str]) -> None:
    """Validate support and plotted ranges per saved cohort before export."""
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    fixed_sets: dict[tuple[Any, Any], set[frozenset[str]]] = {}
    for row in rows:
        count = _grid_count(row)
        ids = row.get("grid_ids")
        if (
            not isinstance(ids, list)
            or any(not isinstance(value, str) or not value.strip() for value in ids)
            or len(ids) != count
            or len(set(ids)) != count
        ):
            raise ValueError("Invalid grid IDs or support count")
        key = tuple(
            row[name] for name in ("band_count", "band_index", "policy", "weighting")
        )
        groups.setdefault(key, []).append(row)
    for group in groups.values():
        windows = [(row["younger_bp"], row["older_bp"]) for row in group]
        if len(set(windows)) != len(windows):
            raise ValueError("Duplicate source window in plotted cohort")
        if group[0]["policy"] == "fixed_recent":
            cohort_key = (group[0]["band_count"], group[0]["band_index"])
            recent_sets = fixed_sets.setdefault(cohort_key, set())
            for row in group:
                ids = frozenset(row["grid_ids"])
                if row["older_bp"] <= 3200:
                    recent_sets.add(ids)
                elif ids:
                    raise ValueError("Fixed recent grids outside recent windows")
            if len(recent_sets) > 1:
                raise ValueError(
                    "Fixed recent grid cohorts differ between windows or weights"
                )
        for metric in metrics:
            envelope(group, metric)


def envelope(
    rows: Sequence[dict[str, Any]], metric: str
) -> tuple[list[float], list[float], list[float], list[float]]:
    """Return midpoint guides and grid ranges without bridging missing intervals."""
    x: list[float] = []
    means: list[float] = []
    lower: list[float] = []
    upper: list[float] = []
    previous: float | None = None
    for row in sorted(rows, key=lambda r: r["younger_bp"]):
        count = _grid_count(row)
        younger, older = row["younger_bp"], row["older_bp"]
        if not isfinite(younger) or not isfinite(older) or older <= younger:
            raise ValueError("Invalid source-window bounds")
        if previous is not None:
            if younger < previous:
                raise ValueError("Overlapping source windows")
            if younger > previous:
                for values in (x, means, lower, upper):
                    values.append(float("nan"))
        previous = older
        x.append((younger + older) / 2)
        values = row["metrics"][metric]
        mean, low, high = (values[k] for k in ("mean", "minimum", "maximum"))
        if count == 0:
            if any(v is not None for v in (mean, low, high)):
                raise ValueError("Empty support has plotted numerical values")
            for target in (means, lower, upper):
                target.append(float("nan"))
            continue
        if any(v is None or not isfinite(v) for v in (mean, low, high)):
            raise ValueError("Incomplete source mean or range")
        if low < 0 or high > 100 + 1e-8 or low > mean + 1e-8 or mean > high + 1e-8:
            raise ValueError("Mean is outside its grid range")
        if count == 1 and max(mean, low, high) - min(mean, low, high) > 1e-8:
            raise ValueError("A single grid cannot have a spatial range")
        means.append(mean)
        lower.append(low)
        upper.append(high)
    return x, means, lower, upper


def range_ceiling(rows: Sequence[dict[str, Any]], metric: str) -> float:
    """Include every displayed upper bound, including a degenerate all-zero range."""
    maxima = [r["metrics"][metric]["maximum"] for r in rows]
    finite = [v for v in maxima if v is not None]
    if any(not isfinite(v) or v < 0 or v > 100 + 1e-8 for v in finite):
        raise ValueError("Invalid cover maximum")
    return max(5.0, float(5 * ceil(max(finite, default=0) / 5)))
