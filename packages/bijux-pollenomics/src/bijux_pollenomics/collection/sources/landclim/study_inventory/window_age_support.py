"""Conditional window screens against reported sample-age extrema."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import json
from math import lcm
import subprocess

from .contracts import LandClimStudyInventoryRefusal
from .window_evidence import SequenceWindowEvidence, _WINDOWS


@dataclass(frozen=True)
class WindowAgeSupport:
    """Overlap results under an explicitly chosen half-open window convention.

    None means the source extrema are missing or malformed. Overlap is only a
    necessary condition for a marked window under the stated assumptions; it
    does not establish that a sample exists in that window.
    """

    record_id: str
    source_locator: str
    marked_windows: tuple[tuple[str, bool | None], ...]
    convention: str = "hypothetical-half-open"


def checked_marked_window_age_support(
    row: SequenceWindowEvidence, checker: str, *, convention: str
) -> WindowAgeSupport:
    """Screen explicit marks assuming reported extrema bound all sample ages.

    The half-open window convention is a caller hypothesis, not a source fact.
    No membership, chronology quality, corrected flag or nTWs meaning follows
    from overlap. Missing, nonnumeric or reversed extrema stay inconclusive.
    """
    if convention != "hypothetical-half-open":
        raise LandClimStudyInventoryRefusal("explicit window convention required")
    windows = [window for window, _ in row.window_flags]
    if (
        len(set(windows)) != len(windows)
        or any(w not in _WINDOWS for w in windows)
        or any(flag not in {"L", "B", "-", None} for _, flag in row.window_flags)
    ):
        raise LandClimStudyInventoryRefusal("invalid or duplicate source windows")
    marked = [window for window, flag in row.window_flags if flag in {"L", "B"}]
    try:
        if row.reported_youngest_bp is None or row.reported_oldest_bp is None:
            raise ValueError("missing extrema")
        young = Fraction(row.reported_youngest_bp)
        old = Fraction(row.reported_oldest_bp)
        if young > old:
            raise ValueError("reversed extrema")
    except (ValueError, ZeroDivisionError):
        return WindowAgeSupport(
            row.record_id, row.source_locator, tuple((w, None) for w in marked)
        )
    denominator = lcm(young.denominator, old.denominator)
    young_scaled = young.numerator * (denominator // young.denominator)
    old_scaled = old.numerator * (denominator // old.denominator)
    results = []
    for window in marked:
        lower, upper = (int(value) for value in window.split("-"))
        overlap = (
            young_scaled < upper * denominator and lower * denominator <= old_scaled
        )
        request = {
            "young": young_scaled,
            "old": old_scaled,
            "denominator": denominator,
            "lower": lower,
            "upper": upper,
            "overlap": overlap,
        }
        process = subprocess.run(
            [checker],
            input=json.dumps(request).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        if (process.returncode, process.stdout) != (0, b"accepted\n"):
            raise LandClimStudyInventoryRefusal("formal window overlap checker refused")
        results.append((window, overlap))
    return WindowAgeSupport(row.record_id, row.source_locator, tuple(results))
