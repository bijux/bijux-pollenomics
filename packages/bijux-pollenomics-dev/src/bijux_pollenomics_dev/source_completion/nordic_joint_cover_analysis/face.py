"""Characterize common-weight minimax faces with exact primal and dual bounds."""

from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import combinations

from bijux_pollenomics_dev.source_completion.nordic_joint_cover import (
    Cell,
    Certificate,
    certify,
    solve,
)

Weights = tuple[tuple[str, Fraction], ...]


@dataclass(frozen=True)
class OptimalFace:
    """An exact source-indexed vertex description of the optimum face."""

    cells: tuple[Cell, ...]
    certificate: Certificate
    tight_cells: tuple[str, ...]
    vertices: tuple[Weights, ...]
    unique_weights: bool
    unique_support: bool
    required_cells: tuple[str, ...]
    possible_cells: tuple[str, ...]


def _weights(ids: tuple[str, ...], values: tuple[Fraction, ...]) -> Weights:
    return tuple(
        sorted(
            (name, weight) for name, weight in zip(ids, values, strict=True) if weight
        )
    )


def optimal_face(
    cells: tuple[Cell, ...], *, certificate: Certificate | None = None
) -> OptimalFace:
    """Enumerate the exact optimum-face vertices for up to 32 identified cells.

    The existing certificate gives the dual lower bound. All positive-weight
    cells of an optimum must be dual-tight, but dual tightness alone is not
    sufficient when a dual multiplier vanishes; both primal bounds are checked.
    """
    if type(cells) is not tuple or not 1 <= len(cells) <= 32:
        raise ValueError("Require one to 32 represented source cells")
    certificate = solve(cells) if certificate is None else certificate
    certify(cells, certificate)
    dual, t = certificate.dual, certificate.shortfall
    deficits = {
        cell.identity: (
            certificate.maximum_ol - cell.open_land,
            certificate.maximum_al - cell.agriculture,
        )
        for cell in cells
    }
    tight = tuple(
        sorted(
            name for name, (a, b) in deficits.items() if dual * a + (1 - dual) * b == t
        )
    )
    vertices: set[Weights] = set()

    def add(ids: tuple[str, ...], values: tuple[Fraction, ...]) -> None:
        if any(w < 0 for w in values) or sum(values, Fraction()) != 1:
            return
        weights = _weights(ids, values)
        first = sum((w * deficits[name][0] for name, w in weights), Fraction())
        second = sum((w * deficits[name][1] for name, w in weights), Fraction())
        if first > t or second > t:
            return
        candidate = replace(certificate, weights=weights)
        certify(cells, candidate)
        vertices.add(weights)

    for name in tight:
        add((name,), (Fraction(1),))
    for a, b in combinations(tight, 2):
        for axis in (0, 1):
            first, second = deficits[a][axis], deficits[b][axis]
            if first != second:
                w = (t - second) / (first - second)
                add((a, b), (w, 1 - w))
    for a, b, c in combinations(tight, 3):
        x1, y1 = deficits[a]
        x2, y2 = deficits[b]
        x3, y3 = deficits[c]
        aa, ab, ba, bb = x1 - x3, x2 - x3, y1 - y3, y2 - y3
        det = aa * bb - ab * ba
        if det:
            ra, rb = t - x3, t - y3
            w1, w2 = (ra * bb - ab * rb) / det, (aa * rb - ra * ba) / det
            add((a, b, c), (w1, w2, 1 - w1 - w2))
    if not vertices:
        raise ValueError("Certified optimum face produced no vertices")
    ordered_vertices = tuple(sorted(vertices))
    supports = tuple({name for name, _ in vertex} for vertex in ordered_vertices)
    possible = set.union(*supports)
    required = set.intersection(*supports)
    return OptimalFace(
        tuple(sorted(cells, key=lambda cell: cell.identity)),
        certificate,
        tight,
        ordered_vertices,
        len(ordered_vertices) == 1,
        required == possible,
        tuple(sorted(required)),
        tuple(sorted(possible)),
    )


def admits(face: OptimalFace, cells: tuple[Cell, ...], weights: Weights) -> bool:
    """Check a supplied full-face mixture against the actual certificate."""
    if tuple(sorted(cells, key=lambda cell: cell.identity)) != face.cells:
        return False
    try:
        certify(cells, replace(face.certificate, weights=weights))
    except (ValueError, TypeError):
        return False
    return True
