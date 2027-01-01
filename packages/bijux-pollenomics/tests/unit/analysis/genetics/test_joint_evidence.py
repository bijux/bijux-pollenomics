"""Check shared-latent dependence and positive-evidence conditioning."""

from fractions import Fraction as F
from typing import cast

import pytest

from bijux_pollenomics.analysis.genetics.joint_evidence import Atom, joint_posterior


def test_shared_indicator_is_not_conditionally_independent() -> None:
    atoms = tuple(Atom(h, x, x, F(1, 4)) for h in ("a", "b") for x in (False, True))
    assert sum(a.mass for a in atoms if a.genetic and a.pollen) == F(1, 2)
    assert joint_posterior(atoms, True, True) == {"a": F(1, 2), "b": F(1, 2)}
    with pytest.raises(ValueError, match="independence"):
        joint_posterior(atoms, True, True, require_conditional_independence=True)
    with pytest.raises(ValueError, match="zero evidence"):
        joint_posterior(atoms, True, False)


def test_known_independent_conditional_law_has_exact_posterior() -> None:
    atoms = tuple(
        Atom(h, x, y, F(1, 2) * px * py)
        for h, pxs, pys in (
            ("a", (F(1, 4), F(3, 4)), (F(1, 2), F(1, 2))),
            ("b", (F(3, 4), F(1, 4)), (F(1, 2), F(1, 2))),
        )
        for x, px in zip((False, True), pxs, strict=True)
        for y, py in zip((False, True), pys, strict=True)
    )
    assert joint_posterior(
        atoms, True, True, require_conditional_independence=True
    ) == {"a": F(3, 4), "b": F(1, 4)}


def test_invalid_history_identifiers_are_refused_before_sorting() -> None:
    with pytest.raises(ValueError, match="normalized"):
        joint_posterior(
            (Atom("a", True, True, F(1, 2)), Atom(cast(str, 5), True, True, F(1, 2))),
            True,
            True,
        )
    with pytest.raises(ValueError, match="normalized"):
        joint_posterior((Atom(" a ", True, True, F(1)),), True, True)
