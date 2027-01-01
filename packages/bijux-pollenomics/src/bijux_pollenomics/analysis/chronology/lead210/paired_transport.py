"""Synthetic paired-tracer advection and shared removal controls.

These exact log-activity calculations do not qualify the common-transport
assumption for any observed sediment core.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Transport:
    """Constant mass accumulation and shared one-way mixing loss per mass."""

    accumulation: Fraction
    mixing_loss: Fraction

    def __post_init__(self) -> None:
        if (
            type(self.accumulation) is not Fraction
            or type(self.mixing_loss) is not Fraction
            or self.accumulation <= 0
            or self.mixing_loss < 0
        ):
            raise ValueError(
                "accumulation must be positive and mixing loss nonnegative"
            )

    def log_ratio(self, mass: Fraction, decay: Fraction) -> Fraction:
        """Return log(activity / boundary activity) at a positive mass depth."""
        if type(mass) is not Fraction or type(decay) is not Fraction:
            raise ValueError("mass and decay must be exact fractions")
        if mass <= 0 or decay <= 0:
            raise ValueError("mass and decay must be positive")
        return -mass * (self.mixing_loss + decay / self.accumulation)


def sensitivity_determinant(
    transport: Transport, mass: Fraction, decays: tuple[Fraction, Fraction]
) -> Fraction:
    """Return determinant of derivatives with respect to rate and loss.

    Boundary activities are known, both tracers share the same transport,
    and there is one observation at the stated mass for each tracer.
    """
    if type(transport) is not Transport or len(decays) != 2:
        raise ValueError("two decay constants and a transport are required")
    for decay in decays:
        transport.log_ratio(mass, decay)
    return mass * mass * (decays[1] - decays[0]) / transport.accumulation**2
