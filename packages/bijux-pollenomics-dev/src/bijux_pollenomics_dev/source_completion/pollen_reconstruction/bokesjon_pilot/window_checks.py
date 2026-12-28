"""Connect exact represented ages to the existing Lean window predicates."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
import json
from math import lcm
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.core.calendar_support import SIGNED_CALENDAR_PROFILE
from bijux_pollenomics.reporting.modeled_context.contracts import (
    PANGAEA_WINDOWS_PRESENT_TO_OLDEST,
)

WINDOWS = PANGAEA_WINDOWS_PRESENT_TO_OLDEST
CHECKER_BATCH_LIMIT = 256


def represented_age(value: object) -> Fraction | None:
    """Retain the source integer or finite decimal without binary64 coercion."""
    if type(value) is int or (type(value) is Decimal and value.is_finite()):
        return Fraction(value)
    return None


def signed_calendar_point(
    value: object, *, convention: str, epoch_ce: object
) -> Fraction | None:
    """Normalize explicitly declared years on a compatible signed BP1950 axis."""
    age = represented_age(value)
    if type(epoch_ce) is not int or epoch_ce != 1950 or age is None:
        return None
    if convention == SIGNED_CALENDAR_PROFILE:
        return age
    if convention == "calendar_year_ce" and age.denominator == 1 and age >= 1:
        return epoch_ce - age
    return None


def point_ownership(point: Fraction | None) -> tuple[str, str | None]:
    """Partition a represented point under the published half-open boundaries."""
    if point is None:
        return "refused", None
    if point < WINDOWS[0][1]:
        return "younger_than_grid", None
    if point >= WINDOWS[-1][2]:
        return "older_than_grid", None
    (owner,) = [name for name, lower, upper in WINDOWS if lower <= point < upper]
    return "assigned", owner


def _check(executable: Path, requests: list[dict[str, Any]]) -> bytes:
    try:
        result = subprocess.run(
            [str(executable)],
            input=json.dumps(requests, allow_nan=False).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(
            f"{executable.name} could not check the window evidence"
        ) from error
    if result.returncode or result.stderr:
        raise ValueError(f"{executable.name} refused the window evidence")
    return result.stdout


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate marginal verdict field")
        result[key] = value
    return result


def marginal_request(
    younger: Fraction, older: Fraction, window: tuple[int, int], overlap: bool
) -> dict[str, Any]:
    """Encode exact interval bounds and the claimed overlap for the checker."""
    denominator = lcm(younger.denominator, older.denominator)
    lower, upper = window
    return {
        "young": int(younger * denominator),
        "old": int(older * denominator),
        "denominator": denominator,
        "lower": lower,
        "upper": upper,
        "overlap": overlap,
    }


def check_marginal_windows(
    executable: Path, requests: list[dict[str, Any]]
) -> tuple[bool, ...]:
    """Read exactly one boolean verdict for each presented interval decision."""
    if not 0 < len(requests) <= CHECKER_BATCH_LIMIT:
        raise ValueError("Marginal batch is empty or too large")
    try:
        receipt = json.loads(
            _check(executable, requests), object_pairs_hook=_unique_fields
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid marginal verdict receipt") from error
    if (
        type(receipt) is not dict
        or set(receipt) != {"kind", "verdicts"}
        or receipt["kind"] != "marginal-window-verdicts"
        or type(receipt["verdicts"]) is not list
        or len(receipt["verdicts"]) != len(requests)
        or any(type(verdict) is not bool for verdict in receipt["verdicts"])
    ):
        raise ValueError("Marginal verdict receipt differs")
    return tuple(receipt["verdicts"])


def check_point_windows(
    executable: Path, decisions: list[tuple[Fraction, str | None]]
) -> int:
    """Check every owner's asserted or excluded membership on all 25 windows."""
    requests = [
        {
            "numerator": point.numerator,
            "denominator": point.denominator,
            "lower": lower,
            "upper": upper,
            "selected": name == owner,
        }
        for point, owner in decisions
        for name, lower, upper in WINDOWS
    ]
    for start in range(0, len(requests), CHECKER_BATCH_LIMIT):
        if (
            _check(executable, requests[start : start + CHECKER_BATCH_LIMIT])
            != b"point-window-batch-accepted\n"
        ):
            raise ValueError("Point window receipt differs")
    return len(requests)
