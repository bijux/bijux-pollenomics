from dataclasses import replace
from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.vegetation.pooling_time import Window, compare


def test_constant_and_changing_windows():
    a = Window("synthetic-A", ("forest", "other"), "regional-A", 0, 1, 1, 2, True)
    b = replace(a, start=1, end=2)
    assert compare(a, b, Q(2)) == (Q(1, 5), Q(1, 5))
    assert compare(a, replace(b, forest_count=2, other_count=1), Q(2)) == (
        Q(1, 3),
        Q(7, 20),
    )


def test_invalid_support_is_refused():
    a = Window("synthetic-A", ("forest", "other"), "regional-A", 0, 1, 1, 2, True)
    b = replace(a, start=1, end=2)
    for invalid in (
        replace(b, chronology_supported=False),
        replace(b, site="other"),
        replace(b, start=0),
        replace(b, forest_count=0, other_count=0),
    ):
        with pytest.raises(ValueError):
            compare(a, invalid, Q(2))
