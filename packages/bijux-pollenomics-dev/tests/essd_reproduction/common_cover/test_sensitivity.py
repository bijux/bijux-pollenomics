"""Exact sensitivity replay against the maintained source cohort and retained report."""

import csv
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.essd_reproduction.common_cover.sensitivity import (
    _inclusive_tails,
    replay,
    root_comparison,
    two_owner_bootstrap,
    verify_cover_odds_bracket,
)

ROOT = Path(__file__).resolve().parents[5]
RESPONSE = ((F(1), F(1)), (F(2), F(2)))


def test_root_bracket_reports_candidate_error_and_refuses_zero_support() -> None:
    counts = ((2, 6), (4, 8))
    candidate = F(3, 10) + F(1, 1000)
    result = root_comparison(counts, RESPONSE, candidate)
    assert result.root[0] <= F(3, 10) <= result.root[1] < candidate
    assert F(1, 1000) <= result.fitted_error_upper < F(1, 999)
    assert result.corrected_pool_cover == F(2, 7)
    with pytest.raises(ValueError, match="both sites and both taxa"):
        root_comparison(((2, 0), (4, 0)), RESPONSE, candidate)
    with pytest.raises(ValueError, match="responses"):
        root_comparison(counts, ((F(0), F(1)), RESPONSE[1]), candidate)


def test_fixed_margin_tails_include_ties_and_move_in_opposite_directions() -> None:
    counts = ((0, 2), (2, 0))
    lower, upper = _inclusive_tails(counts, F(1))
    assert (lower, upper) == (F(1, 6), F(1))
    for odds in (F(1, 4), F(1, 2), F(1), F(2), F(4)):
        low, high = _inclusive_tails(((1, 1), (1, 1)), odds)
        larger_low, larger_high = _inclusive_tails(((1, 1), (1, 1)), 2 * odds)
        assert larger_low < low and larger_high > high
    assert _inclusive_tails(((0, 2), (0, 3)), F(1)) == (F(1), F(1))


def test_two_owner_classes_equal_ordered_words() -> None:
    counts = ((2, 1), (1, 7))
    for draws in range(1, 9):
        words = list(product((0, 1), repeat=draws))
        closed = []
        for word in words:
            b, u = (sum(F(counts[i][j]) / RESPONSE[i][j] for i in word) for j in (0, 1))
            closed.append(b / (b + u))
        assert two_owner_bootstrap(counts, RESPONSE, draws) == sum(closed, F()) / len(
            words
        )
    with pytest.raises(ValueError, match="effort"):
        two_owner_bootstrap(((0, 0), counts[1]), RESPONSE, 2)


def test_retained_common_cover_cohort() -> None:
    result = replay(ROOT)
    source = json.loads(
        (
            ROOT / "reports/science/pollen-reconstruction/common-cover/report.json"
        ).read_text()
    )
    assert [(c["core"], c["response_PPE_times_K"]) for c in result["cores"]] == [
        (c["core"], c["response_PPE_times_K"]) for c in source["cores"]
    ]
    with (
        ROOT
        / "reports/science/pollen-reconstruction/common-cover/conditional-adequacy.csv"
    ).open() as stream:
        test_rows = {
            (float(r["window_younger_cal_bp"]), float(r["window_older_cal_bp"])): r
            for r in csv.DictReader(stream)
            if r["status"] == "computed"
        }
    assert len(test_rows) == len(result["rows"]) == 13
    assert len(result["rows"]) == 13 and result["unmatched"] == source["unmatched"]
    for current, retained in zip(result["rows"], source["groups"], strict=True):
        assert current["window"] == tuple(retained["window_cal_bp"])
        assert current["sample_ids"] == [s["sample_ids"] for s in retained["sites"]]
        assert current["counts"] == tuple(
            tuple(s["projected_counts"]) for s in retained["sites"]
        )
        tested = test_rows[current["window"]]
        assert current["odds"] == F(tested["fixed_response_odds_exact"])
        assert (
            F(tested["p_value_lower"])
            <= current["p_value"]
            <= F(tested["p_value_upper"])
        )
        comparison = current["comparison"]
        assert comparison.root[1] - comparison.root[0] <= F(1, 2**60)
        assert comparison.fitted_error_upper < F(3, 10**13)
        assert abs(
            comparison.fitted_cover - F(retained["common_cover_fit"]["cover"][0])
        ) < F(1, 10**13)
        assert abs(comparison.corrected_pool_cover - F(current["maintained_pool"])) < F(
            1, 10**14
        )
        shifts = current["bootstrap_shifts"]
        assert all(x < 0 for x in shifts) or all(x > 0 for x in shifts)
    assert float(result["rows"][0]["bootstrap_shifts"][1]) == pytest.approx(
        -0.048007211296640304
    )
    assert len(result["bonferroni_rejects"]) == 7
    assert [w[0] for w in result["uniform_response_rejects"]] == [
        2200,
        2700,
        3700,
        4200,
        4700,
    ]
    assert len(result["holm_rejects"]) == 9
    assert set(result["holm_rejects"]) - set(result["bonferroni_rejects"]) == {
        (0, 100),
        (100, 350),
    }

    recent = result["rows"][0]
    first = F("1.63524"), F("1.63525")
    second = F("14.14294"), F("14.14295")
    assert verify_cover_odds_bracket(
        recent["counts"], recent["odds"], first, second
    ) == (first, second)
    with pytest.raises(ValueError, match="Tail inequalities"):
        verify_cover_odds_bracket(recent["counts"], F(1), first, second)

    source = recent["counts"]
    (b1, u1), (b2, u2) = source
    swapped = ((u1, b1), (u2, b2))
    (r_b1, r_u1), (r_b2, r_u2) = RESPONSE
    swapped_response = ((r_u1, r_b1), (r_u2, r_b2))
    from_source = root_comparison(source, RESPONSE, F(1, 2)).root
    from_swap = root_comparison(swapped, swapped_response, F(1, 2)).root
    assert from_source == (1 - from_swap[1], 1 - from_swap[0])
    changed = ((source[0][0] + 1, source[0][1]), source[1])
    assert root_comparison(changed, RESPONSE, F(1, 2)).root[0] > from_source[1]
