"""Opposite directions on complete shared regional and local scenarios."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal


@dataclass(frozen=True, slots=True)
class JointTrend:
    """One joint scenario; None denotes unavailable support."""

    identity: str
    regional: Fraction | None
    local: Fraction | None


@dataclass(frozen=True, slots=True)
class OppositeDirection:
    """A finite-set classification and attaining or missing-support witnesses."""

    status: Literal["required", "possible", "impossible", "unresolved"]
    opposite_witness: str | None
    nonopposite_witness: str | None
    missing: tuple[str, ...]


def opposite_direction(rows: tuple[JointTrend, ...]) -> OppositeDirection:
    """Classify strict opposite signs, retaining zeros and missing scenarios.

    The finite scenarios are joint, not independently sampled marginal bounds.
    This is feasibility, not a probability or confidence statement.
    """
    if not rows or any(
        not isinstance(row, JointTrend)
        or not isinstance(row.identity, str)
        or not row.identity
        or row.identity != row.identity.strip()
        or any(
            value is not None and type(value) is not Fraction
            for value in (row.regional, row.local)
        )
        for row in rows
    ):
        raise ValueError(
            "named joint scenarios with exact or missing trends are required"
        )
    if len({row.identity for row in rows}) != len(rows):
        raise ValueError("scenario identities must be unique")
    missing = tuple(
        sorted(
            row.identity for row in rows if row.regional is None or row.local is None
        )
    )
    opposite: list[str] = []
    nonopposite: list[str] = []
    for row in rows:
        if row.regional is None or row.local is None:
            continue
        (opposite if row.regional * row.local < 0 else nonopposite).append(row.identity)
    opposite.sort()
    nonopposite.sort()
    status: Literal["required", "possible", "impossible", "unresolved"]
    if opposite and nonopposite:
        status = "possible"
    elif missing:
        status = "unresolved"
    elif opposite:
        status = "required"
    else:
        status = "impossible"
    return OppositeDirection(
        status,
        opposite[0] if opposite else None,
        nonopposite[0] if nonopposite else None,
        missing,
    )
