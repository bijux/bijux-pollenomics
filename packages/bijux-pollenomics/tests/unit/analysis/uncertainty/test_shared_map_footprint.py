"""Overlap bounds use areas, not inferred vegetation composition."""

from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.uncertainty.shared_map_footprint import shared_footprint

ROOT = Path(__file__).resolve().parents[6]


def test_all_small_discrete_footprint_extrema_match_enumerated_sets() -> None:
    subsets = tuple(
        frozenset(i for i in range(3) if mask & (1 << i)) for mask in range(8)
    )
    groups: dict[tuple[int, int, int, bool], list[tuple[int, int]]] = {}
    for a, b, c in product(subsets, repeat=3):
        union = b | c
        for disjoint in (False, True):
            if disjoint and b & c:
                continue
            groups.setdefault((len(a), len(b), len(c), disjoint), []).append(
                (len(union), len(a & union))
            )
    for (a, b, c, disjoint), observations in groups.items():
        result = shared_footprint(
            F(3), F(a), F(b), F(c), second_third_disjoint=disjoint
        )
        assert (result.union_min, result.union_max) == (
            min(u for u, _ in observations),
            max(u for u, _ in observations),
        )
        assert (result.common_min, result.common_max) == (
            min(x for _, x in observations),
            max(x for _, x in observations),
        )


def test_retained_map_coverages_bound_footprints_without_admitting_vegetation() -> None:
    path = (
        ROOT
        / "reports/science/vegetation-reference/smaland-historical-maps/coverage.json"
    )
    raw = path.read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "f13f1e5ece6e4060b98036d7bdca42b4ff2c47ca8dc118931d2b43c074519012"
    )
    receipt = json.loads(raw)
    assert receipt["admission"] == "source_support_only_no_numeric_vegetation_benchmark"
    rows = {row["site"]: row for row in receipt["coverage"]}
    expected = {"STAVÅKRA": (0, 34), "NOTTERYD": (0, 12), "STORASJÖ": (36, 59)}
    for name, (lower, upper) in expected.items():
        row = rows[name]
        result = shared_footprint(
            F(100),
            F(row["reform_tw3_percent"]),
            F(row["tw4_storskifte_percent"]),
            F(row["tw4_older_percent"]),
        )
        assert (result.common_min, result.common_max) == (lower, upper)
        assert (
            row["measured_vegetation_pair_admission"]
            == "refused_numeric_reference_unavailable"
        )
    stav = rows["STAVÅKRA"]
    disjoint = shared_footprint(
        F(100),
        F(stav["reform_tw3_percent"]),
        F(stav["tw4_storskifte_percent"]),
        F(stav["tw4_older_percent"]),
        second_third_disjoint=True,
    )
    assert (disjoint.common_min, disjoint.common_max) == (9, 34)
    # Explicit equal-area cell arrangements witness zero, the upper extent,
    # and the additional disjoint-map lower bound for the printed percentages.
    a = set(range(75))
    zero_b, zero_c = set(range(75, 99)), set(range(75, 85))
    high_b, high_c = set(range(24)), set(range(24, 34))
    disjoint_b, disjoint_c = set(range(66, 90)), set(range(90, 100))
    assert len(a & (zero_b | zero_c)) == 0
    assert len(a & (high_b | high_c)) == 34
    assert not disjoint_b & disjoint_c
    assert len(a & (disjoint_b | disjoint_c)) == 9
    stor_a, stor_b = set(range(77)), set(range(41, 100))
    assert len(stor_a & stor_b) == 36
    assert shared_footprint(F(100), F(100), F(100), F(0)).common_min == 100


def test_invalid_or_incompatible_assumptions_are_refused() -> None:
    with pytest.raises(ValueError):
        shared_footprint(F(100), F(20), F(80), F(30), second_third_disjoint=True)
    for values in (
        (F(0), F(0), F(0), F(0)),
        (F(100), F(-1), F(0), F(0)),
        (F(100), F(0), F(101), F(0)),
        (F(100), F(0), F(0), True),
    ):
        with pytest.raises(ValueError):
            shared_footprint(*values)  # type: ignore[arg-type]
