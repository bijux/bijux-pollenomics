"""Represented-input conditioning and a separate additive forward witness."""

from collections import defaultdict
import csv
from fractions import Fraction as F
import hashlib
from io import StringIO
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.love.conditioning_distortion import (
    additive_forward_l1,
    conditioning,
)
from bijux_pollenomics_lra.reconstruction.composition import (
    LoveCoverDrawError,
    condition_love_cover,
)

ROOT = Path(__file__).resolve().parents[5]
CSV = ROOT / "reports/science/analytical-love-ring-sensitivity/ring-cover.csv"
SHA = "714fdd94f40ca8c4b90f23b290190754bc5f2d82ede22395b871f2384910442e"


def test_exact_unit_nonunit_ratio_and_refusals() -> None:
    raw = (F(-1, 4), F(1, 2), F(3, 4))
    result = conditioning(raw)
    assert result["signed_sum"] == 1
    assert result["negative_mass"] == F(1, 4)
    assert result["positive_mass"] == F(5, 4)
    assert result["conditioned"] == (F(0), F(2, 5), F(3, 5))
    closed, status = condition_love_cover(
        np.array([[[-0.25, 0.5, 0.75]]]), np.array([True])
    )
    assert status.tolist() == [["valid"]]
    np.testing.assert_allclose(closed[0, 0], [0.0, 0.4, 0.6], rtol=0, atol=1e-15)
    assert result["l1_distance"] == 2 * result["negative_mass"]
    assert result["conditioned"][1] / result["conditioned"][2] == raw[1] / raw[2]
    nonunit = conditioning((F(-1, 4), F(1, 2), F(1)))
    assert nonunit["signed_sum"] == F(5, 4)
    assert nonunit["l1_distance"] == F(3, 4)
    assert nonunit["l1_distance"] != 2 * nonunit["negative_mass"]
    low_positive = conditioning((F(-1, 4), F(1, 4), F(1, 4)))
    assert low_positive["positive_mass"] == F(1, 2)
    assert low_positive["l1_distance"] == F(3, 4)
    for invalid in ((), (F(0), F(-1)), (F(0), F(0))):
        with pytest.raises(ValueError):
            conditioning(invalid)
    with pytest.raises(LoveCoverDrawError):
        condition_love_cover(np.array([[[-1.0, 0.0]]]), np.array([True]))


def test_retained_ring_values_reach_actual_conditioning_consumer() -> None:
    raw_bytes = CSV.read_bytes()
    assert hashlib.sha256(raw_bytes).hexdigest() == SHA
    groups: dict[str, list[tuple[str, F]]] = defaultdict(list)
    for row in csv.DictReader(StringIO(raw_bytes.decode())):
        if row["cover_fraction"]:
            assert row["valid"] == "true"
            groups[row["ring"]].append(
                (row["taxon"], F.from_float(float(row["cover_fraction"])))
            )
    assert set(groups) == {"8", "9", "10"}
    expected_axis = [
        "Alnus",
        "Betula",
        "Corylus",
        "Fagus",
        "Fraxinus",
        "Pinus",
        "Tilia",
        "Ulmus",
        "Gras",
        "Secale",
    ]
    assert all(
        [name for name, _ in entries] == expected_axis for entries in groups.values()
    )
    displayed = {
        "8": ("11.251591", "22.503181"),
        "9": ("4.747925", "9.495851"),
        "10": ("2.277636", "4.555272"),
    }
    for ring, entries in groups.items():
        assert len(entries) == 10 and len({name for name, _ in entries}) == 10
        raw = tuple(value for _, value in entries)
        result = conditioning(raw)
        assert (
            result["signed_sum"] != 1
        )  # The represented binary64 row is not exactly closed.
        assert (
            f"{float(result['negative_mass']):.6f}",
            f"{float(result['l1_distance']):.6f}",
        ) == displayed[ring]
        assert (
            f"| {ring} | {displayed[ring][0]} | {displayed[ring][1]} |"
            in (CSV.parent / "README.md").read_text()
        )
        expected = result["conditioned"]
        assert isinstance(expected, tuple)
        actual, status = condition_love_cover(
            np.array([[[float(value) for value in raw]]]), np.array([True])
        )
        assert status.tolist() == [["valid"]]
        for value, exact in zip(actual[0, 0], expected, strict=True):
            assert abs(F.from_float(float(value)) - exact) <= F(1, 10**15), ring
        observed_l1 = sum(
            (
                abs(a - F.from_float(float(b)))
                for a, b in zip(raw, actual[0, 0], strict=True)
            ),
            F(),
        )
        assert abs(observed_l1 - result["l1_distance"]) <= F(1, 10**14)


def test_simplified_forward_minimum_and_nonunique_minimizers() -> None:
    feasible = (F(0), F(1, 4), F(3, 4))
    exact = additive_forward_l1(feasible, (F(0), F(0), F(0)), feasible)
    assert exact["signed_inverse"] == feasible
    assert exact["negative_mass"] == exact["minimum_l1"] == exact["residual"] == 0
    target = (F(1, 8), F(3, 8), F(1, 2))
    background = (F(1, 2), F(0), F(0))
    first = additive_forward_l1(target, background, (F(0), F(3, 7), F(4, 7)))
    signed = first["signed_inverse"]
    assert signed == (F(-5, 16), F(9, 16), F(3, 4))
    assert first["negative_mass"] == F(5, 16)
    assert first["minimum_l1"] == first["residual"] == F(5, 12)
    second = additive_forward_l1(target, background, (F(0), F(1, 4), F(3, 4)))
    assert second["residual"] == second["minimum_l1"]
    worse = additive_forward_l1(target, background, (F(1), F(0), F(0)))
    assert worse["residual"] > worse["minimum_l1"]
    for bad_target, bad_background, bad_candidate in [
        ((F(0), F(0), F(0)), background, (F(1), F(0), F(0))),
        (target, (F(-1), F(0), F(0)), (F(1), F(0), F(0))),
        (target, background, (F(0), F(0), F(0))),
        (target, (), (F(1), F(0), F(0))),
    ]:
        with pytest.raises(ValueError):
            additive_forward_l1(bad_target, bad_background, bad_candidate)
