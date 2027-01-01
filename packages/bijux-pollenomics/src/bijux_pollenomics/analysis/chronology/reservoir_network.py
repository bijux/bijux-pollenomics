"""Exact additive offset contrasts for qualified contemporaneous pairs.

Offsets are relative to one arbitrary gauge per connected component.  These
calculations do not qualify the dating, contemporaneity, or covariance inputs.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Pair:
    """The observed offset difference ``right - left`` in common age units."""

    left: str
    right: str
    difference: Fraction
    contemporaneous: bool


def contrast(
    materials: tuple[str, ...],
    pairs: tuple[Pair, ...],
    left: str,
    right: str,
    covariance: tuple[tuple[Fraction, ...], ...],
) -> tuple[Fraction, Fraction]:
    """Return a path contrast and its variance under supplied edge covariance.

    Cycles must agree exactly. The covariance is a qualified covariance of the
    same edge measurements; correlated errors are retained. An offset between
    disconnected components cannot be inferred from these differences alone.
    """
    if (
        not materials
        or len(set(materials)) != len(materials)
        or any(not x for x in materials)
    ):
        raise ValueError("material identities must be nonempty and unique")
    if left not in materials or right not in materials:
        raise ValueError("unknown material")
    n = len(pairs)
    if len(covariance) != n or any(len(row) != n for row in covariance):
        raise ValueError("covariance dimensions must match paired differences")
    if any(
        not isinstance(covariance[i][j], Fraction)
        or covariance[i][j] != covariance[j][i]
        for i in range(n)
        for j in range(n)
    ):
        raise ValueError("covariance must be a symmetric rational matrix")
    # Exact Schur complements validate positive semidefiniteness, including
    # singular covariance matrices. A zero diagonal must have a zero row.
    matrix = [list(row) for row in covariance]
    for k in range(n):
        pivot = matrix[k][k]
        if pivot < 0 or (
            pivot == 0 and any(matrix[k][j] != 0 for j in range(k + 1, n))
        ):
            raise ValueError("covariance must be positive semidefinite")
        if pivot:
            for i in range(k + 1, n):
                for j in range(k + 1, n):
                    matrix[i][j] -= matrix[i][k] * matrix[k][j] / pivot
    adjacency: dict[str, list[tuple[str, int, int]]] = {name: [] for name in materials}
    for i, pair in enumerate(pairs):
        if pair.contemporaneous is not True:
            raise ValueError("contemporaneity is not established")
        if (
            pair.left not in adjacency
            or pair.right not in adjacency
            or pair.left == pair.right
            or not isinstance(pair.difference, Fraction)
        ):
            raise ValueError("invalid material comparison")
        adjacency[pair.left].append((pair.right, i, 1))
        adjacency[pair.right].append((pair.left, i, -1))
    potentials: dict[str, Fraction] = {}
    paths: dict[str, tuple[int, ...]] = {}
    components: dict[str, str] = {}
    for root in materials:
        if root in potentials:
            continue
        potentials[root] = Fraction(0)
        paths[root] = (0,) * n
        components[root] = root
        queue = deque([root])
        while queue:
            source = queue.popleft()
            for target, index, direction in adjacency[source]:
                proposed = potentials[source] + direction * pairs[index].difference
                if target in potentials:
                    if proposed != potentials[target]:
                        raise ValueError(
                            "paired differences contain an inconsistent cycle"
                        )
                    continue
                potentials[target] = proposed
                components[target] = root
                weights = list(paths[source])
                weights[index] += direction
                paths[target] = tuple(weights)
                queue.append(target)
    if components[left] != components[right]:
        raise ValueError("contrast crosses disconnected components without an anchor")
    weights = [b - a for a, b in zip(paths[left], paths[right], strict=True)]
    variance = sum(
        (
            weights[i] * covariance[i][j] * weights[j]
            for i in range(n)
            for j in range(n)
        ),
        Fraction(0),
    )
    if variance < 0:
        raise ValueError("invalid covariance for the requested contrast")
    return potentials[right] - potentials[left], variance
