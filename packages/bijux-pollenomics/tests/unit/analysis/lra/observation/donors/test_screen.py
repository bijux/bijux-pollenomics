from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.donors.screen import Candidate, screen


def test_square_circle_and_unresolved_support() -> None:
    rows = (
        Candidate("both", Q(40), Q(40), True),
        Candidate("circle", Q(75), Q(0), True),
        Candidate("unknown", Q(0), Q(0), None),
    )
    assert screen(rows, "square") == (("both",), ("unknown",))
    assert screen(rows, "circle") == (("both", "circle"), ("unknown",))
    assert screen((Candidate("out", Q(200), Q(0), True),), "circle") == ((), ())


def test_boundaries_duplicate_ids_and_refusal() -> None:
    assert screen((Candidate("boundary", Q(50), Q(50), True),), "square") == (
        ("boundary",),
        (),
    )
    a = Candidate("a", Q(0), Q(0), True)
    with pytest.raises(ValueError):
        screen((a, a), "square")
    with pytest.raises(ValueError, match="retained"):
        screen(iter((a,)), "square")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        screen((a,), "other")  # type: ignore[arg-type]
