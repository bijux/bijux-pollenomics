"""Separate recorded cells from conditional source reporting conventions."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

STATUSES = frozenset(
    {
        "recorded_positive",
        "recorded_zero",
        "implicit_zero",
        "unreported",
        "below_limit",
        "not_measured",
        "ambiguous",
        "unavailable",
    }
)


@dataclass(frozen=True)
class ReportingConvention:
    """Declared conditional evidence, not an authenticated laboratory decision."""

    reference: str
    group: str
    measured: bool = True
    complete_target_list: bool = False
    implicit_zeros: bool = False
    independent_trials: int | None = None
    reported_limit: str | None = None

    def __post_init__(self) -> None:
        """Validate the evidence and effort required by a declared convention."""
        if any(
            not isinstance(v, str) or not v.strip()
            for v in (self.reference, self.group)
        ):
            raise ValueError(
                "A source convention requires its reference and shared group"
            )
        if any(
            type(v) is not bool
            for v in (self.measured, self.complete_target_list, self.implicit_zeros)
        ):
            raise ValueError("Reporting convention flags must be Boolean")
        if self.independent_trials is not None and (
            type(self.independent_trials) is not int or self.independent_trials <= 0
        ):
            raise ValueError("Independent counting effort must be a positive integer")
        if self.implicit_zeros and not self.complete_target_list:
            raise ValueError(
                "Implicit zeros require an explicitly complete target list"
            )
        if self.reported_limit is not None:
            limit = _number(self.reported_limit)
            if limit is None or limit <= 0:
                raise ValueError(
                    "A reported detection limit must be finite and positive"
                )


def _number(value: object) -> Decimal | None:
    if isinstance(value, bool) or type(value) not in (int, float, str, Decimal):
        return None
    text = str(value)
    if len(text) > 256:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    exponent = number.as_tuple().exponent
    return (
        number
        if number.is_finite() and isinstance(exponent, int) and abs(exponent) <= 1024
        else None
    )


def reporting_state(
    *,
    present: bool,
    value: object,
    source_permitted: bool = True,
    panel_present: bool = True,
    convention: ReportingConvention | None = None,
    reported_below_limit: bool = False,
) -> dict[str, Any]:
    """Classify a literal source report; identify no cereal or ecological absence.

    A caller-supplied convention is a conditional model input. Actual producers
    must independently qualify source-specific evidence before supplying one.
    Explicit source zero and inferred implicit zero remain different states.
    """
    if any(
        type(v) is not bool
        for v in (present, source_permitted, panel_present, reported_below_limit)
    ):
        raise ValueError("Source reporting flags must be Boolean")

    def result(
        state: str, reason: str, number: Decimal | None = None
    ) -> dict[str, Any]:
        return {
            "status": state,
            "reason": reason,
            "reported_value": str(number) if number is not None else None,
            "protocol_reference": convention.reference if convention else None,
        }

    if not source_permitted:
        return result("unavailable", "source_count_use_refused")
    if not present and value is not None:
        return result("ambiguous", "value_conflicts_with_absent_cell", _number(value))
    if not panel_present:
        return (
            result(
                "ambiguous",
                "reported_cell_conflicts_with_missing_panel",
                _number(value),
            )
            if present
            else result("unavailable", "observation_panel_not_reported")
        )
    if convention is not None and not convention.measured:
        number = _number(value) if present else None
        return (
            result(
                "ambiguous",
                "reported_cell_conflicts_with_unmeasured_convention",
                number,
            )
            if number is not None
            else result("not_measured", "source_convention_excludes_this_channel")
        )
    if reported_below_limit:
        number = None
        if convention is None or convention.reported_limit is None:
            return result("unavailable", "source_limit_not_qualified")
        # The qualified limit belongs to this exact channel and source unit.
        # A categorical below-limit report may omit a numeric value, but it
        # cannot override a contradictory or malformed explicitly supplied cell.
        if present and value is not None:
            number = _number(value)
            if number is None or number < 0:
                return result("unavailable", "reported_value_invalid_or_negative")
            limit = _number(convention.reported_limit)
            if limit is None or number >= limit:
                return result(
                    "ambiguous", "reported_cell_conflicts_with_source_limit", number
                )
        return result("below_limit", "explicit_source_reporting_limit", number)
    if not present:
        if (
            convention is not None
            and convention.complete_target_list
            and convention.implicit_zeros
            and convention.independent_trials is not None
        ):
            return result(
                "implicit_zero",
                "complete_list_and_eligible_independent_effort",
                Decimal(0),
            )
        return result(
            "unreported", "sparse_cell_absent_reporting_completeness_unverified"
        )
    number = _number(value)
    if number is None or number < 0:
        return result("unavailable", "reported_value_invalid_or_null")
    return result(
        "recorded_zero" if number == 0 else "recorded_positive",
        "explicit_numeric_source_cell",
        number,
    )


def endpoint_state(states: Iterable[str]) -> str:
    """Describe the recorded literal channel; a nondetection is not absence."""
    states = tuple(states)
    if any(state not in STATUSES for state in states):
        raise ValueError("Unknown source reporting state")
    if not states:
        return "unavailable_no_dated_samples"
    if "recorded_positive" in states:
        return "reported_detection"
    if all(state in {"recorded_zero", "implicit_zero"} for state in states):
        return "recorded_nondetection_panel"
    return "unresolved_reporting"
