"""Bind publication sequence flags to the published grid-window roster."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from io import StringIO
import math
from typing import Any

from bijux_pollenomics.collection.sources.landclim.publication_rows import (
    native_sheet as native_sheet,
)
from bijux_pollenomics.reporting.modeled_context.contracts import (
    PANGAEA_WINDOWS_PRESENT_TO_OLDEST,
)


@dataclass(frozen=True)
class Sequence:
    """A native workbook row, not an authenticated historical contributor."""

    source_id: str
    sequence: str
    country: str
    grid: str
    total: str
    flags: dict[str, str]


@dataclass(frozen=True)
class Membership:
    """Separately supported member identities and their asserted completeness."""

    members: frozenset[str]
    exhaustive: bool


def workbook_sequences(payload: bytes) -> tuple[Sequence, ...]:
    """Read source row identities and the native 25-window flag columns."""
    sheet = native_sheet(payload, "LANDCLIMII metadata file")
    header = sheet[0][1]
    if (
        header.get("A") != "SiteName"
        or header.get("B") != "csvfilename"
        or header.get("H") != "LCGRID_ID"
        or header.get("I") != "Country"
        or header.get("M") != "nTWs"
    ):
        raise ValueError("Unexpected workbook identity columns")
    columns = {
        col: name
        for col, name in header.items()
        if name and name[0].isdigit() and "-" in name
    }
    if tuple(columns.values()) != tuple(
        f"{younger}-{older}" for _, younger, older in PANGAEA_WINDOWS_PRESENT_TO_OLDEST
    ):
        raise ValueError("The source window roster is incomplete or duplicated")
    rows = []
    for number, cells, _ in sheet[1:]:
        if not any(value.strip() for value in cells.values()):
            continue
        flags = {window: cells.get(col, "") for col, window in columns.items()}
        rows.append(
            Sequence(
                f"937075:landclim_ii_site_metadata.xlsx#LANDCLIMII metadata file!{number}",
                cells.get("B", ""),
                cells.get("I", ""),
                cells.get("H", ""),
                cells.get("M", ""),
                flags,
            )
        )
    return tuple(rows)


def build_rows(
    dispositions: bytes,
    sequences: tuple[Sequence, ...],
    known: dict[tuple[str, str], Membership] | None = None,
) -> list[dict[str, Any]]:
    """Create source-qualified memberships; known memberships require separate evidence.

    The optional membership map distinguishes partial attestations from exhaustive
    membership. Production supplies none: flags alone never establish fit input.
    """
    data = list(csv.DictReader(StringIO(dispositions.decode("utf-8"))))
    known = known or {}
    if len({s.source_id for s in sequences}) != len(sequences):
        raise ValueError("Duplicate workbook row identity")
    pairs = {
        "0-100": "100-350",
        "100-350": "0-100",
        "350-700": "700-1200",
        "700-1200": "350-700",
    }
    seen: set[tuple[str, str]] = set()
    output = []
    for cell in data:
        grid = cell["grid_id"]
        window = f"{cell['younger_bp']}-{cell['older_bp']}"
        key = (grid, window)
        status = cell["status"]
        if status not in {"eligible", "no_data", "invalid"}:
            raise ValueError("Unsupported grid disposition")
        values: list[float | None] = []
        for field in ("source_OL", "source_AL"):
            raw = cell[field]
            if status != "eligible":
                if raw:
                    raise ValueError("Unavailable grid value must remain blank")
                values.append(None)
            else:
                try:
                    value = float(raw)
                except ValueError:
                    raise ValueError("Eligible grid value must be finite") from None
                if not math.isfinite(value) or not 0 <= value <= 100:
                    raise ValueError(
                        "Eligible grid value must be finite and in percent range"
                    )
                values.append(value)
        if key in seen:
            raise ValueError("Duplicate published grid window")
        seen.add(key)
        roster = [s for s in sequences if s.grid == grid]
        if any(window not in s.flags for s in roster):
            raise ValueError("Grid window absent from workbook header")
        record = known.get(key, Membership(frozenset(), False))
        if type(record.exhaustive) is not bool:
            raise ValueError("Membership completeness must be boolean")
        membership = record.members
        identities = {s.source_id for s in roster}
        if not membership <= identities:
            raise ValueError("Confirmed contributor is outside the grid roster")
        candidates = [
            s.source_id
            for s in roster
            if s.flags[window] in {"L", "B"} and s.source_id not in membership
        ]
        unknown = [
            s.source_id
            for s in roster
            if s.flags[window] not in {"L", "B"} and s.source_id not in membership
        ]
        other = pairs.get(window)
        flag_changes = [
            s.source_id
            for s in roster
            if other is not None and s.flags[window] != s.flags[other]
        ]
        marking_changes = [
            s.source_id
            for s in roster
            if other is not None
            and ((s.flags[window] in {"L", "B"}) != (s.flags[other] in {"L", "B"}))
        ]
        label_conflicts = [
            s.source_id
            for s in roster
            if other is not None
            and s.flags[window] in {"L", "B"}
            and s.flags[other] in {"L", "B"}
            and s.flags[window] != s.flags[other]
        ]
        changed = None
        if (
            other is not None
            and key in known
            and (grid, other) in known
            and record.exhaustive
            and known[(grid, other)].exhaustive
        ):
            changed = membership != known[(grid, other)].members
        output.append(
            {
                "grid_id": grid,
                "younger_bp": int(cell["younger_bp"]),
                "older_bp": int(cell["older_bp"]),
                "quality": cell["quality"],
                "grid_status": cell["status"],
                "source_OL_percent": values[0],
                "source_AL_percent": values[1],
                "workbook_roster": [
                    {
                        "source_id": s.source_id,
                        "sequence": s.sequence,
                        "country": s.country,
                        "flag": s.flags[window],
                        "reported_window_total": s.total,
                        "reported_window_total_conflict": int(s.total)
                        != sum(v in {"L", "B"} for v in s.flags.values())
                        if s.total.isascii() and s.total.isdigit()
                        else None,
                        "marked_windows": sum(
                            v in {"L", "B"} for v in s.flags.values()
                        ),
                    }
                    for s in roster
                ],
                "confirmed": sorted(membership),
                "candidate": candidates,
                "unknown": unknown,
                "conditional_minimum": len(membership),
                "conditional_maximum": len(membership)
                if record.exhaustive
                else len(roster),
                "membership_exhaustive": record.exhaustive,
                "outside_roster": "unknown",
                "comparison_window": other,
                "source_flag_changes": flag_changes,
                "source_flag_marking_changes": marking_changes,
                "source_label_conflicts": label_conflicts,
                "confirmed_membership_changed": changed,
                "warning": "source_flags_differ_historical_participation_unknown"
                if flag_changes and changed is None
                else "confirmed_membership_changed"
                if changed
                else "historical_participation_unknown"
                if changed is None
                else "no_confirmed_membership_change",
            }
        )
    for (grid, window), entry in known.items():
        if (grid, window) not in seen or not entry.members <= {
            s.source_id for s in sequences if s.grid == grid
        }:
            raise ValueError("Foreign or unrepresented membership")
    return output
