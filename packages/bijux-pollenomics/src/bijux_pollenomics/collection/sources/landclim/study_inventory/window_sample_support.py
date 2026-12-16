"""Conditional sample-count bounds for marked LandClim windows."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
import subprocess

from .contracts import LandClimStudyInventoryRefusal
from .window_evidence import _WINDOWS, SequenceWindowEvidence


@dataclass(frozen=True)
class WindowSampleSupport:
    """Conditional count screen; a sufficient recorded count is inconclusive."""

    record_id: str
    source_locator: str
    marked_windows: tuple[str, ...]
    reported_sample_count: str | None
    convention: str
    ticks_per_year: int
    disposition: str


def checked_marked_window_sample_support(
    row: SequenceWindowEvidence,
    checker: str,
    *,
    convention: str,
    ticks_per_year: int,
) -> WindowSampleSupport:
    """Check a necessary count under declared window and sample assumptions.

    Each roster sample is assumed to have one selected point age on the caller's
    lattice, and each marked window to contain such a sample. The reported
    sample count is assumed to bound the roster. The synthetic checker ticks
    prove separation, not observed sample ages.
    """
    if convention != "hypothetical-half-open":
        raise LandClimStudyInventoryRefusal("explicit window convention required")
    if type(ticks_per_year) is not int or ticks_per_year <= 0:
        raise LandClimStudyInventoryRefusal("positive integer lattice required")
    flags = row.window_flags
    windows = [window for window, _ in flags]
    if (
        len(set(windows)) != len(windows)
        or any(window not in _WINDOWS for window in windows)
        or any(flag not in {"L", "B", "-", None} for _, flag in flags)
    ):
        raise LandClimStudyInventoryRefusal("invalid or duplicate source windows")
    marked = tuple(window for window, flag in flags if flag in {"L", "B"})
    marked = tuple(sorted(marked, key=lambda window: int(window.split("-")[0])))
    bands = []
    for window in marked:
        low, high = (int(value) for value in window.split("-"))
        bands.append(
            {"lower": low * ticks_per_year, "upper": high * ticks_per_year - 1}
        )
    request = {
        "bands": bands,
        "indices": list(range(len(bands))),
        "ticks": [band["lower"] for band in bands],
    }
    process = subprocess.run(
        [checker],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise LandClimStudyInventoryRefusal("formal window chain checker refused")
    count = row.reported_sample_count
    if not isinstance(count, str) or re.fullmatch(r"[0-9]+", count) is None:
        disposition = "count-unavailable"
    else:
        try:
            reported = int(count)
        except ValueError:
            disposition = "count-unavailable"
        else:
            disposition = (
                "assumptions-inconsistent" if reported < len(marked) else "inconclusive"
            )
    return WindowSampleSupport(
        row.record_id,
        row.source_locator,
        marked,
        count,
        convention,
        ticks_per_year,
        disposition,
    )
