"""Exact envelopes for one-dimensional affine ecological boundaries."""

from dataclasses import dataclass
from fractions import Fraction

from bijux_pollenomics.analysis.chronology.mixture_moments import Interval


@dataclass(frozen=True, slots=True)
class AffineBoundary:
    """Zeros of g(x,theta)=slope*x-theta over a declared rectangle."""

    domain: Interval
    parameter: Interval
    slope: Fraction

    def __post_init__(self) -> None:
        if type(self.slope) is not Fraction or self.slope <= 0:
            raise ValueError("a positive rational spatial slope is required")
        if (
            self.parameter.lower < self.slope * self.domain.lower
            or self.parameter.upper > self.slope * self.domain.upper
        ):
            raise ValueError("every parameter must have a boundary in the domain")

    @property
    def envelope(self) -> Interval:
        """Return the exact union of the singleton zero sets."""
        return Interval(
            self.parameter.lower / self.slope, self.parameter.upper / self.slope
        )

    def displacement(self, first: Fraction, second: Fraction) -> Fraction:
        """Return exact Hausdorff distance between the complete zero sets."""
        if any(
            type(value) is not Fraction
            or not self.parameter.lower <= value <= self.parameter.upper
            for value in (first, second)
        ):
            raise ValueError("parameters must be within the admitted family")
        return abs(first - second) / self.slope


def synthetic_boundary_svg() -> str:
    """Render the exact affine root and envelope as a reproducible SVG."""
    return """<svg xmlns="http://www.w3.org/2000/svg" width="480" height="300" viewBox="0 0 480 300" role="img" aria-label="Synthetic affine boundary envelope">
<rect width="480" height="300" fill="white"/>
<rect x="80" y="70" width="320" height="160" fill="#e0f1e4"/>
<path d="M80 30 V230 H400" fill="none" stroke="black"/>
<path d="M80 230 L400 70" fill="none" stroke="#174a8b" stroke-width="3"/>
<text x="125" y="265" font-size="14">parameter θ: −1/2 to 1/2</text>
<text x="85" y="22" font-size="14">boundary x: −1/2 to 1/2</text>
</svg>
"""


if __name__ == "__main__":
    print(synthetic_boundary_svg(), end="")
