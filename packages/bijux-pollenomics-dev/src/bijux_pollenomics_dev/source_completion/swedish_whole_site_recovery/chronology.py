"""Conditional chronology controls; source claims are not selected models."""

from __future__ import annotations

from collections.abc import Sequence


def varve_anchor_scenario(
    anchor_bp: int,
    observed_steps: Sequence[int],
    cumulative_missing_years: Sequence[int | None],
) -> tuple[int, ...]:
    """Apply a caller-supplied anchor and corrections to relative older steps.

    This is an explicit sensitivity scenario, not evidence for an anchor or a
    selected chronology. Unknown missing-year corrections refuse the scenario.
    Both the anchor and resulting values use the caller's BP reference.
    """
    if type(anchor_bp) is not int:
        raise ValueError("A scenario anchor must be an integer BP year")
    if not observed_steps or len(observed_steps) != len(cumulative_missing_years):
        raise ValueError("Varve steps and corrections must have matching support")
    previous_step = -1
    previous_missing = 0
    result = []
    for step, missing in zip(observed_steps, cumulative_missing_years, strict=True):
        if type(step) is not int or step < 0 or step <= previous_step:
            raise ValueError("Varve steps must be distinct increasing integers")
        if type(missing) is not int or missing < previous_missing:
            raise ValueError("Missing-year corrections must be known and cumulative")
        result.append(anchor_bp + step + missing)
        previous_step, previous_missing = step, missing
    return tuple(result)


def require_independent_radiocarbon_control(
    *, source_kind: str, native_lab_number: str | None, material: str | None
) -> None:
    """Refuse treating an interpolated sample age as a laboratory determination.

    A passing source record is only a candidate control: owner, depth, error,
    calibration, permissions and scientific model review remain separate.
    """
    if source_kind != "laboratory_determination":
        raise ValueError("An interpolated sample age is not a laboratory determination")
    if not isinstance(native_lab_number, str) or not native_lab_number.strip():
        raise ValueError("A source laboratory identity is required")
    if not isinstance(material, str) or not material.strip():
        raise ValueError("The dated material is required")
