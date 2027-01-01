"""Exact joint feasibility of finite synthetic age-control models.

The two observations are derived calendar-BP age estimates, not raw activity
or uncalibrated radiocarbon measurements. The supplied finite hypothesis and
error rosters are assumptions, not qualified Swedish chronology evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from itertools import product


class Source(StrEnum):
    """Two conditional age-estimate models on the same calendar-BP scale."""

    LEAD_210 = "lead_210_derived_age"
    RADIOCARBON = "calibrated_radiocarbon_age"


@dataclass(frozen=True, slots=True)
class Observation:
    """One synthetic age estimate at a depth in centimetres."""

    control_id: str
    source: Source
    depth_cm: Fraction
    age_bp: Fraction

    def __post_init__(self) -> None:
        if (
            type(self.control_id) is not str
            or not self.control_id.strip()
            or not isinstance(self.source, Source)
            or type(self.depth_cm) is not Fraction
            or self.depth_cm < 0
            or type(self.age_bp) is not Fraction
        ):
            raise ValueError(
                "Control requires source, identifier and exact depth and age"
            )


@dataclass(frozen=True, slots=True)
class History:
    """A positive age-per-depth line with an optional older-side hiatus jump."""

    top_age_bp: Fraction
    years_per_cm: Fraction
    hiatus_depth_cm: Fraction | None
    hiatus_years: Fraction
    radiocarbon_offset_years: Fraction

    def __post_init__(self) -> None:
        if (
            type(self.top_age_bp) is not Fraction
            or self.top_age_bp < 0
            or type(self.years_per_cm) is not Fraction
            or self.years_per_cm <= 0
            or type(self.hiatus_years) is not Fraction
            or self.hiatus_years < 0
            or type(self.radiocarbon_offset_years) is not Fraction
            or (
                self.hiatus_depth_cm is not None
                and (
                    type(self.hiatus_depth_cm) is not Fraction
                    or self.hiatus_depth_cm <= 0
                )
            )
            or (self.hiatus_depth_cm is None and self.hiatus_years != 0)
        ):
            raise ValueError("History requires positive slope and a coherent hiatus")

    def expected(self, control: Observation) -> Fraction:
        age = self.top_age_bp + self.years_per_cm * control.depth_cm
        if (
            self.hiatus_depth_cm is not None
            and control.depth_cm >= self.hiatus_depth_cm
        ):
            age += self.hiatus_years
        if control.source is Source.RADIOCARBON:
            age += self.radiocarbon_offset_years
        return age


@dataclass(frozen=True, slots=True)
class JointDesign:
    """Finite hypotheses and joint additive-error scenarios for ordered controls."""

    observations: tuple[Observation, ...]
    histories: tuple[History, ...]
    error_scenarios: tuple[tuple[Fraction, ...], ...]
    uncertainty_description: str

    def __post_init__(self) -> None:
        if (
            type(self.observations) is not tuple
            or type(self.histories) is not tuple
            or type(self.error_scenarios) is not tuple
            or type(self.uncertainty_description) is not str
            or not self.uncertainty_description.strip()
            or any(type(row) is not Observation for row in self.observations)
            or any(type(row) is not History for row in self.histories)
        ):
            raise ValueError(
                "Design requires immutable controls and assumption rosters"
            )
        ids = tuple(row.control_id for row in self.observations)
        if len(set(ids)) != len(ids):
            raise ValueError("Control identifiers must be distinct")
        if len(set(self.histories)) != len(self.histories):
            raise ValueError("Chronology hypotheses must be distinct")
        for scenario in self.error_scenarios:
            if (
                type(scenario) is not tuple
                or len(scenario) != len(self.observations)
                or any(type(error) is not Fraction for error in scenario)
            ):
                raise ValueError(
                    "A joint error scenario must cover every control exactly"
                )
        if len(set(self.error_scenarios)) != len(self.error_scenarios):
            raise ValueError("Joint error scenarios must be distinct")
        if (
            len(self.histories)
            * len(self.error_scenarios)
            * max(1, len(self.observations))
            > 1_000_000
        ):
            raise ValueError("Finite joint comparison exceeds the enumeration limit")


@dataclass(frozen=True, slots=True)
class JointResult:
    """A complete finite comparison and its retained assumption ledger."""

    design: JointDesign
    status: str
    pairs_checked: int
    lead210_feasible: bool | None
    radiocarbon_feasible: bool | None
    compatible_pairs: int
    witness_history: History | None
    witness_errors: tuple[Fraction, ...] | None


def compare_controls(design: JointDesign) -> JointResult:
    """Enumerate every declared history/error pair without decoupling errors.

    ``no_common_scenario`` is exact only for this finite hypothesis family and
    finite uncertainty roster. Missing sources, histories or uncertainty are
    unavailable, never an incompatibility certificate.
    """
    sources = {control.source for control in design.observations}
    if sources != {Source.LEAD_210, Source.RADIOCARBON}:
        return JointResult(design, "source_unavailable", 0, None, None, 0, None, None)
    if not design.histories:
        return JointResult(
            design, "chronology_family_unavailable", 0, None, None, 0, None, None
        )
    if not design.error_scenarios:
        return JointResult(
            design, "joint_uncertainty_unavailable", 0, None, None, 0, None, None
        )

    lead_ok = False
    carbon_ok = False
    compatible = 0
    witness_history = None
    witness_errors = None
    pairs_checked = 0
    for history, errors in product(design.histories, design.error_scenarios):
        matched = tuple(
            control.age_bp == history.expected(control) + error
            for control, error in zip(design.observations, errors, strict=True)
        )
        lead = all(
            value
            for value, control in zip(matched, design.observations, strict=True)
            if control.source is Source.LEAD_210
        )
        carbon = all(
            value
            for value, control in zip(matched, design.observations, strict=True)
            if control.source is Source.RADIOCARBON
        )
        lead_ok |= lead
        carbon_ok |= carbon
        pairs_checked += 1
        if lead and carbon:
            compatible += 1
            if witness_history is None:
                witness_history, witness_errors = history, errors
    return JointResult(
        design,
        "common_scenario" if compatible else "no_common_scenario",
        pairs_checked,
        lead_ok,
        carbon_ok,
        compatible,
        witness_history,
        witness_errors,
    )
