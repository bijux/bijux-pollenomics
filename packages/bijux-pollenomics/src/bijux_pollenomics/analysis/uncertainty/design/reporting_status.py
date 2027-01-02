"""Keep unmeasured and unavailable records distinct from observed zeros."""

from fractions import Fraction
from typing import Literal

Status = Literal["measured_positive", "measured_zero", "not_measured", "unavailable"]


def reporting_masses(
    rows: tuple[tuple[bool, Status, Fraction], ...],
) -> tuple[dict[str, Fraction], Fraction | None]:
    """Summarize a declared joint law and presence among unavailable records.

    Presence is latent in this synthetic model. A measured zero may still
    have true presence under imperfect detection, but an unavailable record
    cannot be assigned a measured outcome.
    """
    if (
        not isinstance(rows, tuple)
        or not rows
        or any(
            not isinstance(row, tuple)
            or len(row) != 3
            or type(row[0]) is not bool
            or not isinstance(row[1], str)
            or row[1]
            not in {"measured_positive", "measured_zero", "not_measured", "unavailable"}
            or type(row[2]) is not Fraction
            or row[2] < 0
            for row in rows
        )
        or sum((row[2] for row in rows), Fraction()) != 1
    ):
        raise ValueError("a normalized exact reporting law is required")
    totals = {
        name: Fraction()
        for name in (
            "measured_positive",
            "measured_zero",
            "not_measured",
            "unavailable",
        )
    }
    unavailable_present = Fraction()
    for present, status, mass in rows:
        totals[status] += mass
        if present and status == "unavailable":
            unavailable_present += mass
    unavailable = totals["unavailable"]
    return totals, unavailable_present / unavailable if unavailable else None
