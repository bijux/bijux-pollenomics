"""Verify the finite inclusive-tie decisions and retained comparison identities."""

from fractions import Fraction as F
from itertools import product
from math import prod
from pathlib import Path

from bijux_pollenomics_dev.essd_reproduction.common_cover import cohort
from bijux_pollenomics_dev.essd_reproduction.common_cover.simulation_diagnostics import (
    replay,
)
from bijux_pollenomics_dev.essd_reproduction.common_cover.within_site_homogeneity import (
    BASE_SEED,
    conditional_homogeneity,
    integer_score,
    prepare,
    sample_tables,
)

ROOT = Path(__file__).resolve().parents[5]


def test_finite_fixed_margin_inclusive_ties() -> None:
    weights = prepare(((1, 1), (1, 1)))[4]
    tables = [((k, 2 - k), (2 - k, k)) for k in range(3)]
    scores = [integer_score(t, weights) for t in tables]
    assert scores == [8, 4, 8]
    probabilities = (F(1, 6), F(4, 6), F(1, 6))
    inclusive = strict = F()
    for observed, *draws in product(range(3), repeat=4):
        mass = probabilities[observed] * prod(probabilities[d] for d in draws)
        if not any(scores[d] >= scores[observed] for d in draws):
            inclusive += mass
        if not any(scores[d] > scores[observed] for d in draws):
            strict += mass
    assert (inclusive, strict) == (F(8, 81), F(43, 81))
    assert F(14 + 1, 10000) <= F(1, 640) < F(15 + 1, 10000)


def test_maintained_roster_and_crossing_tail_replay() -> None:
    result = replay(ROOT)
    assert len(result["simulation_roster"]) == 32
    assert list(result["simulation_roster"].values()).count("uninformative") == 2
    assert len(result["unmatched_across"]) == 6
    assert result["classifications"] == {
        (True, True): 5,
        (True, False): 2,
        (False, True): 2,
        (False, False): 4,
    }
    assert ((3200, 3700), "uninformative", "retain", True) in result["paired"]
    ((key, extremes, p_value, bounds),) = result["crossing"]
    assert (key, extremes, p_value) == (("BUS", 4700, 5200), 22, F(23, 10000))
    assert bounds[0] < F(1, 640) < bounds[1]
    loaded = cohort.load_sample_count_groups(ROOT)
    for index, (site, table) in enumerate(sample_tables(loaded)):
        if (site["core"], *site["window_cal_bp"]) == key:
            break
    else:
        raise AssertionError("Missing crossing source table")
    checked = conditional_homogeneity(table, seed=BASE_SEED + index)
    assert checked.draws_completed == 9999
    assert checked.extreme_count == extremes
    assert checked.p_value == p_value
    assert checked.mc_tail_interval == tuple(map(float, bounds))
