"""Check conditional planar Gram constructions against the laminar owner."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
from itertools import product
import json
from math import hypot, sqrt
from pathlib import Path

import pytest

from bijux_pollenomics_dev.essd_reproduction.pft_covariance.lengths import (
    LengthInterval,
    assess_laminar_uncertainty,
)
from bijux_pollenomics_dev.essd_reproduction.pft_covariance.rounding_sensitivity import (
    minimum_uniform_half_width,
)


def _point(value: int | Fraction) -> LengthInterval:
    return LengthInterval(Fraction(value), Fraction(value))


def _fixed_range(lengths: list[float]) -> tuple[float, float]:
    if not lengths:
        return 0.0, 0.0
    total = sum(lengths)
    return max(0.0, 2 * max(lengths) - total), total


def _planar_sum(
    lengths: list[float], target: tuple[float, float]
) -> list[tuple[float, float]]:
    """Construct fixed-length vectors backward through feasible triangles."""
    if not lengths:
        assert hypot(*target) == pytest.approx(0.0, abs=1e-12)
        return []
    remaining = lengths[:-1]
    radius = lengths[-1]
    magnitude = hypot(*target)
    lower, upper = _fixed_range(remaining)
    left = max(lower, abs(magnitude - radius))
    right = min(upper, magnitude + radius)
    assert left <= right + 1e-12
    prefix_length = min(left, right)
    if magnitude == 0:
        prefix = (prefix_length, 0.0)
    else:
        along = (magnitude**2 + prefix_length**2 - radius**2) / (2 * magnitude)
        sideways = sqrt(max(0.0, prefix_length**2 - along**2))
        prefix = (
            (along * target[0] - sideways * target[1]) / magnitude,
            (along * target[1] + sideways * target[0]) / magnitude,
        )
    last = (target[0] - prefix[0], target[1] - prefix[1])
    return [*_planar_sum(remaining, prefix), last]


def test_planar_forest_and_three_draw_gram_witness() -> None:
    """One Gram matrix realizes internal sums, an empty node and two roots."""
    vectors = {
        "a": (3.0, 0.0),
        "b": (0.0, 4.0),
        "group": (3.0, 4.0),
        "c": (-3.0, 0.0),
        "zero": (0.0, 0.0),
        "root": (0.0, 4.0),
        "separate": (0.0, 2.0),
    }
    groups = {"group": ("a", "b"), "zero": (), "root": ("group", "c", "zero")}
    lengths = {name: _point(int(hypot(*vector))) for name, vector in vectors.items()}
    result = assess_laminar_uncertainty(lengths, groups)
    assert result.feasible
    assert set(result.roots) == {"root", "separate"}
    assert result.ungrouped_variables == ("separate",)
    for parent, children in groups.items():
        assert (
            tuple(sum(vectors[child][i] for child in children) for i in (0, 1))
            == vectors[parent]
        )
    q = [(sqrt(2), 0.0), (-sqrt(2) / 2, sqrt(6) / 2), (-sqrt(2) / 2, -sqrt(6) / 2)]
    observations = {
        name: [x * first + y * second for first, second in q]
        for name, (x, y) in vectors.items()
    }
    for first, first_values in observations.items():
        assert sum(first_values) == pytest.approx(0.0, abs=1e-12)
        for second, second_values in observations.items():
            covariance = (
                sum(a * b for a, b in zip(first_values, second_values, strict=True)) / 3
            )
            dot = sum(
                a * b for a, b in zip(vectors[first], vectors[second], strict=True)
            )
            assert covariance == pytest.approx(dot, abs=1e-12)
    # Three rank-one unit vectors can only carry signs ±1, which cannot sum to zero.
    assert all(sum(signs) != 0 for signs in product((-1, 1), repeat=3))


def test_arbitrary_arity_triangle_witness_and_incompatible_root() -> None:
    """A four-child construction is checked by the actual interval consumer."""
    magnitudes = [3.0, 4.0, 1.0, 2.0]
    vectors = _planar_sum(magnitudes, (3.0, 0.0))
    assert [hypot(*vector) for vector in vectors] == pytest.approx(magnitudes)
    assert tuple(sum(vector[i] for vector in vectors) for i in (0, 1)) == pytest.approx(
        (3.0, 0.0)
    )
    lengths = {
        "a": LengthInterval(Fraction(2), Fraction(3)),
        "b": LengthInterval(Fraction(3), Fraction(5)),
        "c": LengthInterval(Fraction(0), Fraction(2)),
        "d": LengthInterval(Fraction(1), Fraction(2)),
        "root": _point(3),
    }
    for name, magnitude in zip(("a", "b", "c", "d"), magnitudes, strict=True):
        assert lengths[name].lower <= magnitude <= lengths[name].upper
    assert assess_laminar_uncertainty(lengths, {"root": ("a", "b", "c", "d")}).feasible
    assert not assess_laminar_uncertainty(
        {"a": _point(1), "b": _point(1), "root": _point(3)}, {"root": ("a", "b")}
    ).feasible
    pair = _planar_sum([1.0, 1.0], (0.0, 0.0))
    assert len(pair) == 2
    assert pair[0] == pytest.approx((1.0, 0.0))
    assert pair[1] == pytest.approx((-1.0, 0.0))
    unit_vectors = _planar_sum([1.0, 1.0, 1.0], (0.0, 0.0))
    assert [hypot(*vector) for vector in unit_vectors] == pytest.approx([1.0] * 3)
    assert tuple(
        sum(vector[i] for vector in unit_vectors) for i in (0, 1)
    ) == pytest.approx((0.0, 0.0), abs=1e-12)
    assert assess_laminar_uncertainty(
        {"a": _point(1), "b": _point(1), "c": _point(1), "root": _point(0)},
        {"root": ("a", "b", "c")},
    ).feasible


def test_retained_row_conditional_nonclosure_and_repair() -> None:
    """Verify the retained row and the bounded three-marginal calculation."""
    root = Path(__file__).resolve().parents[5]
    name = "reports/science/publication-correspondence/pft-crosswalk/joint-covariance/refusals.csv"
    payload = (root / name).read_bytes()
    lock = json.loads((root / "reports/source-lock.json").read_text())
    assert hashlib.sha256(payload).hexdigest() == lock["sources"][name]
    rows = list(csv.DictReader(payload.decode().splitlines()))
    selected = [
        row for row in rows if row["window"] == "14" and row["LCGRID_ID"] == "2356"
    ]
    assert len(selected) == 1
    row = selected[0]
    assert row["disposition"] == "conditional_point_covariance_infeasible"
    claims = json.loads(row["child_se_literals"])
    assert set(claims) == {"ET", "ST", "OL"}
    magnitudes = tuple(Fraction(claims[name]) for name in ("ET", "ST", "OL"))
    delta = max(Fraction(0), 2 * max(magnitudes) - sum(magnitudes))
    assert delta == Fraction(row["violation_magnitude_exact"])
    assert delta**2 == Fraction(411074241333483557970885601866681, 10**28)
    epsilon = minimum_uniform_half_width(magnitudes)
    assert epsilon == delta / 3
    names = ("ET", "ST", "OL")
    groups = {"total": names}
    point_lengths = {
        name: _point(value) for name, value in zip(names, magnitudes, strict=True)
    }
    point_lengths["total"] = _point(0)
    assert not assess_laminar_uncertainty(point_lengths, groups).feasible
    repaired = {
        name: LengthInterval(max(Fraction(0), value - epsilon), value + epsilon)
        for name, value in zip(names, magnitudes, strict=True)
    }
    repaired["total"] = _point(0)
    assert assess_laminar_uncertainty(repaired, groups).feasible
    below = epsilon - Fraction(1, 10**15)
    too_narrow = {
        name: LengthInterval(max(Fraction(0), value - below), value + below)
        for name, value in zip(names, magnitudes, strict=True)
    }
    too_narrow["total"] = _point(0)
    assert not assess_laminar_uncertainty(too_narrow, groups).feasible


def test_disconnected_incompatible_root_refuses_the_forest() -> None:
    """One feasible component cannot conceal a contradictory separate root."""
    lengths = {
        "a": _point(1),
        "b": _point(1),
        "compatible": _point(2),
        "c": _point(1),
        "d": _point(1),
        "incompatible": _point(3),
    }
    groups = {"compatible": ("a", "b"), "incompatible": ("c", "d")}
    assessment = assess_laminar_uncertainty(lengths, groups)
    by_name = {node.variable: node for node in assessment.nodes}
    assert set(assessment.roots) == {"compatible", "incompatible"}
    assert by_name["compatible"].attainable is not None
    assert by_name["incompatible"].refusal == "sum_length_outside_supplied_interval"
    assert not assessment.feasible
