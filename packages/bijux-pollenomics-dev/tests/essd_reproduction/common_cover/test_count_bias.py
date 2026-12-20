"""Exact binomial inverse expectations and their retained source binding."""

import csv
from fractions import Fraction
from itertools import product
from pathlib import Path

import pytest

from bijux_pollenomics_dev.essd_reproduction.common_cover import count_bias

ROOT = Path(__file__).resolve().parents[5]


def enumerate_paths(n: int, p: Fraction, a: Fraction, b: Fraction) -> Fraction:
    """Independent Bernoulli-path enumeration without binomial coefficients."""
    total = Fraction()
    for path in product((0, 1), repeat=n):
        k = sum(path)
        x = Fraction(k, n)
        mass = p**k * (1 - p) ** (n - k)
        total += mass * b * x / (a * (1 - x) + b * x)
    return total


@pytest.mark.parametrize("n", [1, 2, 4, 7])
@pytest.mark.parametrize("p", [Fraction(0), Fraction(1, 3), Fraction(1)])
@pytest.mark.parametrize(
    "a,b",
    [
        (Fraction(3), Fraction(1)),
        (Fraction(1), Fraction(3)),
        (Fraction(2), Fraction(2)),
    ],
)
def test_exact_expectation_matches_independent_bernoulli_paths(
    n: int, p: Fraction, a: Fraction, b: Fraction
) -> None:
    result = count_bias.inverse_expectation(n, p, a, b)
    assert result.expectation == enumerate_paths(n, p, a, b)
    if a > b:
        assert result.bias >= 0
    elif a < b:
        assert result.bias <= 0
    else:
        assert result.bias == 0
    if p in (0, 1):
        assert result.bias == 0


def test_one_count_exposes_nonzero_curvature_bias() -> None:
    result = count_bias.inverse_expectation(1, Fraction(1, 2), Fraction(3), Fraction(1))
    assert result.plugin == Fraction(1, 4)
    assert result.expectation == Fraction(1, 2)
    assert result.bias == Fraction(1, 4)


@pytest.mark.parametrize(
    "args",
    [
        (0, Fraction(1, 2), Fraction(1), Fraction(1)),
        (True, Fraction(1, 2), Fraction(1), Fraction(1)),
        (257, Fraction(1, 2), Fraction(1), Fraction(1)),
        (1, Fraction(-1, 2), Fraction(1), Fraction(1)),
        (1, Fraction(3, 2), Fraction(1), Fraction(1)),
        (1, Fraction(1, 2), Fraction(0), Fraction(1)),
        (1, Fraction(1, 2), Fraction(1), Fraction(-1)),
        (1, 0.5, Fraction(1), Fraction(1)),
        (9, Fraction(1, 2**4095), Fraction(1), Fraction(1)),
    ],
)
def test_invalid_or_oversized_inputs_refuse(args: tuple[object, ...]) -> None:
    with pytest.raises(ValueError):
        count_bias.inverse_expectation(*args)  # type: ignore[arg-type]


def test_retained_bus_input_and_independent_weight_recurrence() -> None:
    observed = count_bias.evaluate_bus_source(ROOT)
    assert observed["counts"] == [52, 8]
    assert observed["window_cal_bp"] == [0, 100]
    p = Fraction(observed["probability_exact"])
    a, b = map(Fraction, observed["responses_binary64_exact"])
    assert p == Fraction(13, 15)
    assert a == Fraction.from_float(1.5502938582570158)
    assert b == Fraction.from_float(0.3108596585360142)
    with (
        ROOT
        / "reports/science/pollen-reconstruction/common-cover/conditional-adequacy.csv"
    ).open(newline="") as handle:
        retained = [
            row
            for row in csv.DictReader(handle)
            if row["window_younger_cal_bp"] == "0.0"
            and row["window_older_cal_bp"] == "100.0"
        ]
    assert len(retained) == 1
    assert [int(retained[0]["bus_Betula"]), int(retained[0]["bus_Ulmus"])] == observed[
        "counts"
    ]
    assert [
        Fraction.from_float(float(retained[0][name]))
        for name in ("bus_response_Betula", "bus_response_Ulmus")
    ] == [a, b]
    # The recurrence starts at P(K=0) and independently traverses the law.
    weight = (1 - p) ** 60
    expected = Fraction()
    for k in range(61):
        x = Fraction(k, 60)
        expected += weight * b * x / (a * (1 - x) + b * x)
        if k < 60:
            weight *= Fraction(60 - k, k + 1) * p / (1 - p)
    assert Fraction(observed["expectation_exact"]) == expected
    assert float(expected) == pytest.approx(0.5765764465559652, abs=1e-15)
    assert float(Fraction(observed["plugin_exact"])) == pytest.approx(
        0.5658512336456041, abs=1e-15
    )
    assert Fraction(observed["bias_exact"]) > 0
    certificate = observed["integer_certificate"]
    ca, cb = map(int, certificate["response_integers"])
    scale = int(certificate["common_scale"])
    shares = list(map(int, certificate["inverse_outcomes"]))
    assert Fraction(ca, cb) == a / b
    assert len(shares) == 61
    assert all(
        share * (ca * (60 - k) + cb * k) == scale * cb * k
        for k, share in enumerate(shares)
    )
    assert Fraction(int(certificate["inverse_at_probability"]), scale) == Fraction(
        observed["plugin_exact"]
    )
    assert (
        Fraction(
            int(certificate["unnormalized_weighted_sum"]),
            scale * int(certificate["weight_total"]),
        )
        == expected
    )
    assert len(observed["source_identities"]) >= 9
