from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.topology.lower_star import (
    components_at,
    lower_star,
)


def test_exact_filtration_and_perturbed_matching() -> None:
    edges = ((0, 1), (1, 2), (2, 3), (3, 4))
    original = (F(0), F(3), F(7, 4), F(2), F(0))
    perturbed = (F(0), F(13, 4), F(2), F(2), F(0))
    assert max(abs(a - b) for a, b in zip(original, perturbed, strict=True)) == F(1, 4)
    base, candidate = lower_star(original, edges), lower_star(perturbed, edges)
    assert base.finite == ((F(0), F(3)), (F(7, 4), F(2)))
    assert candidate.finite == ((F(0), F(13, 4)),)
    assert base.essential == candidate.essential == (F(0),)
    # Long feature moves by 1/4; the short feature matches the diagonal at 1/8.
    assert max(F(1, 4), (F(2) - F(7, 4)) / 2) == F(1, 4)


def test_threshold_changes_and_equality_at_twice_error() -> None:
    edges = ((0, 1), (1, 2), (2, 3), (3, 4))
    base = (F(0), F(3), F(7, 4), F(2), F(0))
    alternate = (F(0), F(3), F(3, 2), F(2), F(0))
    assert components_at(base, edges, F(3, 2)) == 2
    assert components_at(alternate, edges, F(3, 2)) == 3
    assert lower_star((F(0), F(1, 2), F(0)), ((0, 1), (1, 2))).finite == (
        (F(0), F(1, 2)),
    )
    assert lower_star((F(0), F(1, 4), F(1, 4)), ((0, 1), (1, 2))).finite == ()


def test_invalid_graph_and_disconnected_essentials() -> None:
    assert lower_star((F(0), F(1)), ()).essential == (F(0), F(1))
    assert components_at((F(1),), (), F(0)) == 0
    for edges in (((0, 0),), ((1, 0),), ((0, 2),), ((0, 1), (0, 1))):
        with pytest.raises(ValueError):
            lower_star((F(0), F(1)), edges)
    with pytest.raises(ValueError):
        lower_star((0.0,), ())  # type: ignore[arg-type]
