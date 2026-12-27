"""Reconcile request populations against an independently supplied reference."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, TypedDict

from .requests import RunKey

Eligibility = Literal["ineligible", "rights_withheld", "eligible"]
Execution = Literal[
    "not_attempted", "pending", "valid", "diagnosed_infeasible", "technical_failure"
]
Publication = Literal["private", "public", "withheld", "unassessed"]


class PopulationDifferencePayload(TypedDict):
    missing: tuple[str, ...]
    extra: tuple[str, ...]
    duplicates: tuple[str, ...]


class StageAudit(TypedDict):
    requested: int
    ineligible: int
    rights_withheld: int
    eligible: int
    attempted: int
    pending: int
    valid: int
    diagnosed_infeasible: int
    technical_failure: int
    primary_reasons: dict[str, int]
    publication: dict[str, int]
    population_balance: bool


class RequestAudit(TypedDict):
    schema_version: str
    operationally_complete: bool
    scientific_admission: str
    expected_requests: int
    differences: dict[str, PopulationDifferencePayload]
    stages: dict[str, StageAudit]


@dataclass(frozen=True, slots=True)
class RunOutcome:
    """One primary outcome and separate publication posture, never a permission grant."""

    key: RunKey
    eligibility: Eligibility
    execution: Execution
    primary_reason: str
    secondary_reasons: tuple[str, ...] = ()
    publication: Publication = "unassessed"

    def __post_init__(self) -> None:
        if (
            not isinstance(self.key, RunKey)
            or type(self.secondary_reasons) is not tuple
        ):
            raise ValueError("Outcomes require an immutable key and reason tuple")
        if self.eligibility not in {"ineligible", "rights_withheld", "eligible"}:
            raise ValueError("Unknown request eligibility")
        if self.execution not in {
            "not_attempted",
            "pending",
            "valid",
            "diagnosed_infeasible",
            "technical_failure",
        }:
            raise ValueError("Unknown execution outcome")
        if (self.eligibility == "eligible") == (self.execution == "not_attempted"):
            raise ValueError("Eligibility and execution populations disagree")
        if self.publication not in {"private", "public", "withheld", "unassessed"}:
            raise ValueError("Unknown publication posture")
        if self.eligibility == "rights_withheld" and self.publication not in {
            "withheld",
            "unassessed",
        }:
            raise ValueError("Rights-withheld data cannot carry a release posture")
        reasons = (self.primary_reason, *self.secondary_reasons)
        if any(
            not isinstance(reason, str) or not reason or reason != reason.strip()
            for reason in reasons
        ):
            raise ValueError("Outcome reasons require canonical nonempty text")
        if len(set(reasons)) != len(reasons):
            raise ValueError("Outcome reasons must be distinct")


@dataclass(frozen=True, slots=True)
class PopulationDifference:
    """Exact identity differences, preserving duplicates even at equal totals."""

    missing: tuple[str, ...]
    extra: tuple[str, ...]
    duplicates: tuple[str, ...]

    def payload(self) -> PopulationDifferencePayload:
        return {
            "missing": self.missing,
            "extra": self.extra,
            "duplicates": self.duplicates,
        }

    @property
    def equal(self) -> bool:
        return not (self.missing or self.extra or self.duplicates)


def _difference(
    reference: set[RunKey], actual: Sequence[RunKey]
) -> PopulationDifference:
    counts = Counter(actual)
    return PopulationDifference(
        missing=tuple(sorted(key.identity for key in reference - counts.keys())),
        extra=tuple(sorted(key.identity for key in counts.keys() - reference)),
        duplicates=tuple(
            sorted(key.identity for key, count in counts.items() if count != 1)
        ),
    )


def reconcile_requests(
    reference: Sequence[RunKey],
    planned: Sequence[RunKey],
    outcomes: Sequence[RunOutcome],
    rendered: Sequence[RunKey],
) -> RequestAudit:
    """Audit distinct stages against native-reference keys, not planner totals.

    The caller must derive reference keys independently of the planner. This
    function validates their conservation; it cannot authenticate that boundary
    or infer scientific admission from a successful operational audit.
    """
    if not reference:
        raise ValueError("An independent nonempty request reference is required")
    if len(set(reference)) != len(reference):
        raise ValueError("Independent reference contains repeated keys")
    expected = set(reference)
    differences = {
        "planned": _difference(expected, planned),
        "returned": _difference(expected, [row.key for row in outcomes]),
        "rendered": _difference(expected, rendered),
    }
    by_method: dict[str, list[RunOutcome]] = defaultdict(list)
    for row in outcomes:
        by_method[row.key.method].append(row)
    stages: dict[str, StageAudit] = {}
    for method in sorted({key.method for key in reference} | by_method.keys()):
        rows = by_method[method]
        counts = Counter(row.execution for row in rows)
        eligibility = Counter(row.eligibility for row in rows)
        requested = sum(key.method == method for key in reference)
        attempted = (
            counts["valid"]
            + counts["diagnosed_infeasible"]
            + counts["technical_failure"]
        )
        stages[method] = {
            "requested": requested,
            "ineligible": eligibility["ineligible"],
            "rights_withheld": eligibility["rights_withheld"],
            "eligible": eligibility["eligible"],
            "attempted": attempted,
            "pending": counts["pending"],
            "valid": counts["valid"],
            "diagnosed_infeasible": counts["diagnosed_infeasible"],
            "technical_failure": counts["technical_failure"],
            "primary_reasons": dict(
                sorted(Counter(row.primary_reason for row in rows).items())
            ),
            "publication": dict(
                sorted(Counter(row.publication for row in rows).items())
            ),
            "population_balance": (
                requested == sum(eligibility.values())
                and eligibility["eligible"] == attempted + counts["pending"]
            ),
        }
    complete = all(value.equal for value in differences.values()) and all(
        stage["population_balance"]
        and not stage["pending"]
        and not stage["technical_failure"]
        for stage in stages.values()
    )
    return {
        "schema_version": "request-completeness.v1",
        "operationally_complete": complete,
        "scientific_admission": "not_established_by_request_conservation",
        "expected_requests": len(reference),
        "differences": {name: value.payload() for name, value in differences.items()},
        "stages": stages,
    }
