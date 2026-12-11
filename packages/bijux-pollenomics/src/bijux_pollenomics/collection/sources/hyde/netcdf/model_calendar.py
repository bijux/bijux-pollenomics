"""Interpret the retained HYDE model time axis without historical admission."""

from __future__ import annotations

from dataclasses import dataclass
import math

from ...quarantine import IntakeRefusal
from .contracts import HydeNetcdfDeclarationInventory

_CALENDAR = "365_day"
_UNITS = "days since 1-5-1 00:00:00"
_MONTH_LENGTHS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_EPOCH_DAY_OF_YEAR = 120


@dataclass(frozen=True, slots=True)
class HydeModelDate:
    """A source offset and its midnight in an astronomical-year model calendar."""

    source_days: float
    year: int
    month: int
    day: int


@dataclass(frozen=True, slots=True)
class HydeModelTimeAxis:
    """Model dates retaining their source declaration and interpretation scope."""

    units: str
    calendar: str
    year_numbering: str
    header_inventory_sha256: str
    dates: tuple[HydeModelDate, ...]


def decode_hyde_model_time(
    inventory: HydeNetcdfDeclarationInventory,
) -> HydeModelTimeAxis:
    """Decode the authenticated whole-day axis; do not infer historical dates.

    Year zero is used only for this idealized calendar's arithmetic. Fractional
    offsets and other declarations require a separately qualified decoder.
    """
    if not isinstance(inventory, HydeNetcdfDeclarationInventory):
        raise IntakeRefusal(
            "hyde_model_time_inventory_required", "declaration inventory"
        )
    axes = tuple(axis for axis in inventory.axes if axis.name == "time")
    if len(axes) != 1:
        raise IntakeRefusal(
            "hyde_model_time_axis_invalid", "exactly one time axis required"
        )
    axis = axes[0]
    if axis.calendar != _CALENDAR or axis.units != _UNITS:
        raise IntakeRefusal(
            "hyde_model_time_declaration_unsupported", "calendar or epoch"
        )
    dates = []
    for value in axis.coordinate_values:
        if (
            type(value) is not float
            or not math.isfinite(value)
            or not value.is_integer()
            or abs(value) >= 2**53
        ):
            raise IntakeRefusal(
                "hyde_model_time_offset_unsupported", "exact whole days required"
            )
        year_offset, day_of_year = divmod(_EPOCH_DAY_OF_YEAR + int(value), 365)
        month = 1
        for length in _MONTH_LENGTHS:
            if day_of_year < length:
                break
            day_of_year -= length
            month += 1
        dates.append(HydeModelDate(value, 1 + year_offset, month, day_of_year + 1))
    return HydeModelTimeAxis(
        _UNITS,
        _CALENDAR,
        "astronomical_model_year_zero",
        dict(inventory.input_sha256)["header_inventory"],
        tuple(dates),
    )
