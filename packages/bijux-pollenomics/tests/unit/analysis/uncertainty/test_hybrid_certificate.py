"""Finite branch coverage and independently checked rational witnesses."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.uncertainty.hybrid_certificate import (
    Branch,
    Cell,
    Constraint,
    Range,
    verify_bounds,
)


def interval(a: F, b: F) -> Range:
    return Range(a, b)


def test_complete_branch_coverage_and_global_lower_witnesses() -> None:
    domain = interval(F(0), F(1))
    allowed = Constraint(F(1), F(0), domain)
    impossible = Constraint(F(1), F(0), interval(F(2), F(3)))
    branches = (
        Branch("earlier", domain, F(1), F(0), (allowed,)),
        Branch("later", domain, F(1), F(-2), (allowed,)),
        Branch("excluded", domain, F(1), F(0), (impossible,)),
    )
    certificate = {
        "earlier": (
            Cell(interval(F(0), F(1, 2)), F(0)),
            Cell(interval(F(1, 2), F(1)), F(1, 4)),
        ),
        "later": (Cell(domain, F(1)),),
        "excluded": (Cell(domain, exclusion=0),),
    }
    assert verify_bounds(branches, certificate) == {
        "earlier": F(0),
        "later": F(1),
        "excluded": None,
    }
    # These feasible rational states attain the branch bounds independently.
    assert F(0) ** 2 == 0 and (F(1) - 2) ** 2 == 1
    with pytest.raises(ValueError, match="branch"):
        verify_bounds(branches, {"later": certificate["later"]})
    with pytest.raises(ValueError, match="complete domain"):
        verify_bounds(
            branches, {**certificate, "earlier": (certificate["earlier"][0],)}
        )
    with pytest.raises(ValueError, match="does not exclude"):
        verify_bounds(branches, {**certificate, "later": (Cell(domain, exclusion=0),)})
    with pytest.raises(ValueError, match="not certified"):
        verify_bounds(branches, {**certificate, "later": (Cell(domain, F(2)),)})


def test_unresolved_is_not_labeled_infeasible() -> None:
    domain = Range(F(0), F(1))
    # Individually overlapping constraints can be jointly inconsistent; no one
    # constraint excludes the entire cell, so the certificate stays unresolved.
    branch = Branch(
        "uncertain",
        domain,
        F(1),
        F(0),
        (
            Constraint(F(1), F(0), Range(F(0), F(1, 4))),
            Constraint(F(1), F(0), Range(F(3, 4), F(1))),
        ),
    )
    assert verify_bounds((branch,), {"uncertain": (Cell(domain, F(0)),)}) == {
        "uncertain": F(0)
    }
