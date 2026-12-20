"""Construct exact multiplier-bracket requests for the owned Lean checker."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess

MAX_ROWS = 128
MAX_BITS = 512


@dataclass(frozen=True)
class Comparison:
    """One named represented binary-panel and archive ratio."""

    identity: str
    cover: Fraction
    archive: Fraction


@dataclass(frozen=True)
class Bracket:
    """A strict infeasible lower tolerance and a witnessed feasible upper."""

    identities: tuple[str, ...]
    lower: Fraction
    upper: Fraction
    multiplier: Fraction
    lower_witnesses: tuple[str, ...]
    checker_sha256: str


def _row(row: Comparison) -> dict[str, int]:
    if (
        not isinstance(row, Comparison)
        or type(row.identity) is not str
        or not row.identity.strip()
        or type(row.cover) is not Fraction
        or type(row.archive) is not Fraction
        or not 0 <= row.cover <= 1
        or not 0 <= row.archive <= 1
    ):
        raise ValueError("Invalid comparison identity or represented ratio")
    values = (
        row.cover.numerator,
        row.cover.denominator,
        row.archive.numerator,
        row.archive.denominator,
    )
    if any(value.bit_length() > MAX_BITS for value in values):
        raise ValueError("Represented ratio exceeds the checker domain")
    return {
        "q": row.cover.numerator,
        "r": row.cover.denominator - row.cover.numerator,
        "y": row.archive.numerator,
        "d": row.archive.denominator,
    }


def _status(
    rows: tuple[Comparison, ...], epsilon: Fraction
) -> tuple[int, Comparison, Comparison, Fraction | None]:
    """Return an obstruction, or a positive multiplier meeting all rows."""
    left_bound = Fraction(0)
    lower_row: Comparison | None = None
    upper_bound: Fraction | None = None
    upper_row: Comparison | None = None
    for row in rows:
        q, y = row.cover, row.archive
        if q == 0 or q == 1:
            if abs(q - y) > epsilon:
                return (1 if q == 0 else 2), row, row, None
            continue
        high = y + epsilon
        low = y - epsilon
        if high <= 0:
            return 3, row, row, None
        if low >= 1:
            return 4, row, row, None
        if high < 1:
            candidate = q * (1 - high) / ((1 - q) * high)
            if candidate > left_bound:
                left_bound, lower_row = candidate, row
        if low > 0:
            candidate = q * (1 - low) / ((1 - q) * low)
            if upper_bound is None or candidate < upper_bound:
                upper_bound, upper_row = candidate, row
    if upper_bound is not None and left_bound > upper_bound:
        assert lower_row is not None and upper_row is not None
        return 0, lower_row, upper_row, None
    if left_bound > 0:
        multiplier = left_bound
    elif upper_bound is None:
        multiplier = Fraction(1)
    else:
        multiplier = upper_bound / 2
    if multiplier <= 0:
        raise ValueError("No strictly positive multiplier is witnessed")
    return 0, rows[0], rows[0], multiplier


def certify(
    rows: tuple[Comparison, ...], checker: Path, *, iterations: int = 55
) -> Bracket:
    """Check a finite represented bracket with the specified compiled checker.

    Source identity and independence are caller-owned. A zero lower tolerance
    that is already feasible is not an infeasible lower certificate.
    """
    if (
        type(rows) is not tuple
        or not 1 <= len(rows) <= MAX_ROWS
        or type(iterations) is not int
        or not 1 <= iterations <= 64
    ):
        raise ValueError("Comparison or bisection limit differs")
    encoded = tuple(_row(row) for row in rows)
    if len({row.identity for row in rows}) != len(rows):
        raise ValueError("Comparison identities must be unique")
    low, high = Fraction(0), Fraction(1)
    if _status(rows, low)[3] is not None:
        raise ValueError("Zero tolerance is already feasible")
    if _status(rows, high)[3] is None:
        raise ValueError("Unit tolerance was not feasible")
    for _ in range(iterations):
        middle = (low + high) / 2
        if _status(rows, middle)[3] is None:
            low = middle
        else:
            high = middle
    mode, left, right, impossible = _status(rows, low)
    assert impossible is None
    multiplier = _status(rows, high)[3]
    assert multiplier is not None
    ratios = (low, high, multiplier)
    if any(
        max(x.numerator.bit_length(), x.denominator.bit_length()) > MAX_BITS
        for x in ratios
    ):
        raise ValueError("Multiplier bracket exceeds the checker domain")

    def ratio(value: Fraction) -> dict[str, int]:
        return {"n": value.numerator, "d": value.denominator}

    payload = {
        "rows": list(encoded),
        "mode": mode,
        "left": _row(left),
        "right": _row(right),
        "low": ratio(low),
        "high": ratio(high),
        "witness": ratio(multiplier),
    }
    executable = checker.resolve(strict=True)
    before = hashlib.sha256(executable.read_bytes()).hexdigest()
    completed = subprocess.run(
        [str(executable)],
        input=json.dumps(payload).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if completed.returncode != 0 or completed.stdout != b"accepted\n":
        raise ValueError("Compiled multiplier checker refused the certificate")
    if hashlib.sha256(executable.read_bytes()).hexdigest() != before:
        raise ValueError("Multiplier checker changed during evaluation")
    return Bracket(
        tuple(row.identity for row in rows),
        low,
        high,
        multiplier,
        (left.identity,) if mode else (left.identity, right.identity),
        before,
    )
