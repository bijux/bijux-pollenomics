"""Bind exact optimizer scenarios to a retained Nordic source panel."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from bijux_pollenomics_dev.source_completion.nordic_joint_cover import (
    SOURCE_SHA256,
    retained_panels,
)

from .face import OptimalFace, optimal_face
from .scenarios import (
    BoundedOptimum,
    WeightBound,
    bounded_optimum,
    envelope_shortfall_bounds,
)


@dataclass(frozen=True)
class SourceAnalysis:
    """Captured source identity, face and separately declared scenarios."""

    source_sha256: str
    panel: tuple[str, int, int]
    face: OptimalFace
    constrained: BoundedOptimum
    epsilon: Fraction
    unconstrained_envelope: tuple[Fraction, Fraction]
    constrained_envelope: tuple[Fraction, Fraction]


def analyze_source(
    path: Path,
    *,
    panel: tuple[str, int, int],
    bounds: tuple[WeightBound, ...],
    epsilon: Fraction,
) -> SourceAnalysis:
    """Read the hash-pinned source and bind all witnesses to its named cells."""
    if (
        type(panel) is not tuple
        or len(panel) != 3
        or type(panel[0]) is not str
        or type(panel[1]) is not int
        or type(panel[2]) is not int
    ):
        raise ValueError("Require an exact country and temporal panel identity")
    panels = retained_panels(path)
    if panel not in panels:
        raise ValueError("Requested panel is not represented in the source")
    cells = panels[panel]
    face = optimal_face(cells)
    constrained = bounded_optimum(cells, bounds)
    return SourceAnalysis(
        SOURCE_SHA256,
        panel,
        face,
        constrained,
        epsilon,
        envelope_shortfall_bounds(face.certificate.shortfall, epsilon),
        envelope_shortfall_bounds(constrained.shortfall, epsilon),
    )
