"""Exact synthetic two-compartment, paired-tracer transport controls.

These calculations do not establish that observed radionuclides share a
sediment transport mechanism or that the two-compartment model is adequate.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Transport:
    """Accumulation turnover and symmetric exchange between two compartments."""

    accumulation: Fraction
    mixing_exchange: Fraction

    def __post_init__(self) -> None:
        if (
            type(self.accumulation) is not Fraction
            or type(self.mixing_exchange) is not Fraction
            or self.accumulation <= 0
            or self.mixing_exchange < 0
        ):
            raise ValueError(
                "accumulation must be positive and mixing exchange nonnegative"
            )

    def inverse_response(self, decay: Fraction) -> Fraction:
        """Return source flux divided by steady deep activity for one tracer."""
        if type(decay) is not Fraction or decay <= 0:
            raise ValueError("decay must be a positive exact fraction")
        return (
            self.accumulation
            + 2 * decay
            + decay**2 / (self.accumulation + self.mixing_exchange)
        )


def sensitivity_determinant(
    transport: Transport, decays: tuple[Fraction, Fraction]
) -> Fraction:
    """Return the rate/exchange Jacobian determinant of two inverse responses.

    Source fluxes are known and positive, both tracers share transport, and one
    positive steady deep activity per tracer is observed.
    """
    if type(transport) is not Transport or len(decays) != 2:
        raise ValueError("two decay constants and a transport are required")
    for decay in decays:
        transport.inverse_response(decay)
    return (decays[0] ** 2 - decays[1] ** 2) / (
        transport.accumulation + transport.mixing_exchange
    ) ** 2
