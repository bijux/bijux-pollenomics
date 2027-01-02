import csv
from fractions import Fraction as F
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.uncertainty.design import finite_population
from bijux_pollenomics.analysis.uncertainty.design.finite_population import (
    Outcome,
    Unit,
    horvitz_thompson,
    transport_mean,
    two_source_calibration,
)


def test_unequal_probability_outcomes_and_pairwise_variance() -> None:
    units = (Unit("a", F(1), F(1)), Unit("b", F(1), F(0)))
    law = (
        Outcome(frozenset({"a"}), F(1, 2)),
        Outcome(frozenset({"b"}), F(1, 4)),
        Outcome(frozenset({"a", "b"}), F(1, 4)),
    )
    total, mean, variance = horvitz_thompson(units, law)
    assert (total, mean, variance) == (F(1), F(1), F(1, 3))
    # Independently substitute pi_a = pi_aa = 3/4.
    assert variance == (F(3, 4) - F(3, 4) ** 2) / F(3, 4) ** 2
    both_positive = (Unit("a", F(1), F(1)), Unit("b", F(1), F(1)))
    total2, mean2, variance2 = horvitz_thompson(both_positive, law)
    assert (total2, mean2, variance2) == (F(2), F(2), F(2, 3))
    # Pairwise inclusion pi_ab=1/4 is not pi_a*pi_b=3/8.
    assert variance2 == F(1, 3) + 1 + 2 * (F(1, 4) - F(3, 8)) / F(3, 8)
    with pytest.raises(ValueError, match="duplicate population"):
        horvitz_thompson((units[0], units[0]), law)
    with pytest.raises(ValueError, match="positive-area"):
        horvitz_thompson((Unit("a", F(0), F(1)),), (Outcome(frozenset({"a"}), F(1)),))
    with pytest.raises(ValueError, match="normalized"):
        horvitz_thompson(units, (Outcome(frozenset({"foreign"}), F(1)),))
    with pytest.raises(ValueError, match="positive inclusion"):
        horvitz_thompson(units, (Outcome(frozenset({"a"}), F(1)),))
    with pytest.raises(ValueError, match="normalized"):
        horvitz_thompson(units, (Outcome(frozenset({"a"}), F(1, 2)),))
    with pytest.raises(ValueError, match="unique"):
        horvitz_thompson(
            units,
            (Outcome(frozenset({"a"}), F(1, 2)), Outcome(frozenset({"a"}), F(1, 2))),
        )


def test_two_source_calibration_and_singular_refusal() -> None:
    w1, w2, objective = two_source_calibration(F(2), F(1), F(4))
    assert (w1, w2, objective) == (F(8, 5), F(2, 5), F(16, 5))
    for candidate in (F(0), F(1, 2), F(1), F(8, 5), F(2)):
        assert candidate**2 + 4 * (2 - candidate) ** 2 >= objective
    with pytest.raises(ValueError):
        two_source_calibration(F(-1), F(1), F(4))
    with pytest.raises(ValueError):
        two_source_calibration(F(2), F(0), F(0))


def test_transport_requires_positive_target_support_and_conditional_means() -> None:
    strata = (("north", F(1, 2)), ("south", F(1, 2)))
    assert transport_mean(strata, {"north": F(0), "south": F(1)}) == F(1, 2)
    with pytest.raises(ValueError, match="each target"):
        transport_mean(strata, {"south": F(1)})
    with pytest.raises(ValueError, match="positive"):
        transport_mean(
            (("north", F(0)), ("south", F(1))), {"north": F(0), "south": F(1)}
        )


def test_retained_table_matches_design_fixture() -> None:
    path = Path(finite_population.__file__).with_name("finite-population.csv")
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["source_identity"] for row in rows] == [
        "synthetic-two-cell-unequal-inclusion"
    ] * 3
    assert [F(row["probability"]) for row in rows] == [F(1, 2), F(1, 4), F(1, 4)]
    assert [F(row["ht_total"]) for row in rows] == [F(4, 3), F(0), F(4, 3)]
