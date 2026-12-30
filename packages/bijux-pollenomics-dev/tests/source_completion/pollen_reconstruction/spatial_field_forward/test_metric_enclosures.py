"""Regression controls for represented spatial prediction score enclosures."""

from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    closed_distance,
    scoring,
    sources,
)


def test_equal_represented_components_keep_zero_inside_each_score() -> None:
    """Neither component is reconstructed from its rounded complement."""
    vector = [0.9, 0.1]
    ranges = scoring.metric_ranges([[v, v] for v in vector], vector)
    for name, value in scoring.metrics(vector, vector).items():
        assert ranges[name][0] <= value <= ranges[name][1]
        assert ranges[name][0] == 0


def test_second_component_support_is_not_discarded() -> None:
    """Changing only the second axis can increase the admitted score."""
    ranges = scoring.metric_ranges([[0.9, 0.9], [0.1 - 1e-10, 0.1 + 1e-10]], [0.9, 0.1])
    for predicted in ([0.9, 0.1 - 1e-10], [0.9, 0.1], [0.9, 0.1 + 1e-10]):
        for name, value in scoring.metrics(predicted, [0.9, 0.1]).items():
            assert ranges[name][0] <= value <= ranges[name][1]


def test_binary64_neighbor_and_zero_axis_scores_are_enclosed() -> None:
    """Both axes, near-zero values and disjoint supports retain the point score."""
    import math

    smallest = math.nextafter(0.0, math.inf)
    for vector, observed in (
        ([0.0, 1.0], [1.0, 0.0]),
        ([smallest, 1.0], [0.0, 1.0]),
        ([0.5, 0.5], [0.500000001, 0.499999999]),
        ([0.9, 0.1], [0.9, 0.1]),
    ):
        bounds = [
            [
                max(0.0, math.nextafter(v, -math.inf)),
                min(1.0, math.nextafter(v, math.inf)),
            ]
            for v in vector
        ]
        ranges = scoring.metric_ranges(bounds, observed)
        for key, value in scoring.metrics(vector, observed).items():
            assert ranges[key][0] <= value <= ranges[key][1]


def test_invalid_second_axis_is_refused() -> None:
    with pytest.raises(ValueError, match="Invalid frozen prediction range"):
        scoring.metric_ranges([[0.4, 0.6], [0.7, 0.3]], [0.5, 0.5])


def test_persisted_producer_rows_and_comparisons_remain_enclosed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The maintained freeze/reopen path retains each score and comparison."""
    from .test_producer import publish_control

    result = publish_control(monkeypatch, tmp_path / "published")
    rows = result["scores"]
    assert len(rows) == 54
    assert len({(row["context_id"], row["family"]) for row in rows}) == 54
    for row in rows:
        for key in scoring.METRICS:
            lower, upper = row["numerical_ranges"][key]
            assert lower <= row[key] <= upper
    for family in result["summaries"]["families"]:
        for record in [*family["places"], family["equal_place"]]:
            for key in scoring.METRICS:
                lower, upper = record["numerical_ranges"][key]
                assert lower <= record["metrics"][key] <= upper
    for comparison in result["summaries"]["pairwise"]:
        for detail in comparison["metrics"].values():
            lower, upper = detail["numerical_difference_range"]
            assert lower <= detail["point_difference"] <= upper
            if lower <= 0 <= upper:
                assert detail["resolution"] == "numerically_unresolved"


def test_high_precision_reference_and_binary64_score_over_enclosed_inputs() -> None:
    """Exact represented inputs and their host scores both lie in the box."""
    from decimal import Decimal, localcontext
    import math
    import random

    randomizer = random.Random(1199)
    with localcontext() as context:
        context.prec = 100
        for _ in range(300):
            first = randomizer.random()
            observation = randomizer.random()
            vector = [first, 1 - first]
            observed = [observation, 1 - observation]
            bounds = [
                [
                    max(0.0, math.nextafter(value, -math.inf)),
                    min(1.0, math.nextafter(value, math.inf)),
                ]
                for value in vector
            ]
            intervals = scoring.metric_ranges(bounds, observed)
            exact_p = [Decimal.from_float(value) for value in vector]
            exact_o = [Decimal.from_float(value) for value in observed]
            mae = (
                sum(
                    (abs(p - o) for p, o in zip(exact_p, exact_o, strict=True)),
                    Decimal(0),
                )
                / 2
            )
            h = (
                sum(
                    (
                        (p.sqrt() - o.sqrt()) ** 2
                        for p, o in zip(exact_p, exact_o, strict=True)
                    ),
                    Decimal(0),
                )
                / 2
            ).sqrt()
            actual = scoring.metrics(vector, observed)
            for key, reference in zip(scoring.METRICS, (mae, mae, h), strict=True):
                low, high = intervals[key]
                assert Decimal.from_float(low) <= reference <= Decimal.from_float(high)
                assert low <= actual[key] <= high


def test_retained_keyed_points_fit_singleton_enclosures() -> None:
    """Check the saved 54 points, without reconstructing their lost ranges."""
    import csv

    path = (
        Path(__file__).resolve().parents[6]
        / "reports/science/pollen-reconstruction/spatial-field-forward/scores.csv"
    )
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 54
    assert len({(row["context_id"], row["family"]) for row in rows}) == 54
    for row in rows:
        assert row["status"] == "scored"
        predicted = [float(row["predicted_Betula"]), float(row["predicted_Ulmus"])]
        observed = [float(row["observed_Betula"]), float(row["observed_Ulmus"])]
        intervals = scoring.metric_ranges([[v, v] for v in predicted], observed)
        for key in scoring.METRICS:
            point = float(row[key])
            assert scoring.metrics(predicted, observed)[key] == point
            assert intervals[key][0] <= point <= intervals[key][1]


def test_smallest_positive_axis_keeps_a_positive_hellinger_lower_bound() -> None:
    """The subnormal input is not narrowed away before the square root."""
    from decimal import Decimal, localcontext
    import math

    tiny = math.nextafter(0.0, math.inf)
    predicted = [tiny, 1.0]
    observed = [0.0, 1.0]
    interval = scoring.metric_ranges([[tiny, tiny], [1.0, 1.0]], observed)[
        "hellinger_distance"
    ]
    actual = scoring.metrics(predicted, observed)["hellinger_distance"]
    with localcontext() as context:
        context.prec = 800
        exact = (Decimal.from_float(tiny) / 2).sqrt()
    assert 0 < interval[0] <= actual <= interval[1]
    assert Decimal.from_float(interval[0]) <= exact <= Decimal.from_float(interval[1])


def test_non_binary64_profile_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """The stated runtime premise is checked before calculating bounds."""
    from types import SimpleNamespace

    monkeypatch.setattr(
        scoring, "float_info", SimpleNamespace(radix=2, mant_dig=53, rounds=0)
    )
    with pytest.raises(ValueError, match="binary64 with round-to-nearest"):
        scoring.metric_ranges([[0.5, 0.5], [0.5, 0.5]], [0.5, 0.5])


def test_widened_zero_containing_comparison_cannot_claim_separation() -> None:
    """An enclosing range that crosses zero removes a strict resolution."""
    from copy import deepcopy

    scores = []
    for index, family in enumerate(sources.FAMILIES):
        value = 0.2 + index * 0.1
        for core in ("BOKE", "BUS", "SOLSOE83"):
            for _ in range(6):
                scores.append(
                    {
                        "family": family,
                        "core": core,
                        "status": "scored",
                        **dict.fromkeys(scoring.METRICS, value),
                        "numerical_ranges": {
                            metric: [value, value] for metric in scoring.METRICS
                        },
                    }
                )
    narrow = scoring.summarize(scores, ["BOKE", "BUS", "SOLSOE83"])
    assert all(
        detail["resolution"] == "separated_conditional_numerical_ranges"
        for detail in narrow["pairwise"][0]["metrics"].values()
    )
    wide = deepcopy(scores)
    for row in wide:
        if row["family"] == sources.FAMILIES[0]:
            row["numerical_ranges"] = {metric: [0.0, 0.4] for metric in scoring.METRICS}
    widened = scoring.summarize(wide, ["BOKE", "BUS", "SOLSOE83"])
    for detail in widened["pairwise"][0]["metrics"].values():
        lower, upper = detail["numerical_difference_range"]
        assert lower <= 0 <= upper
        assert detail["resolution"] == "numerically_unresolved"


@pytest.mark.parametrize(
    ("predicted", "observed"),
    [
        ([1.0, 0.0], [0.0, 1.0]),
        ([1.0, 2.0**-55], [0.0, 1.0]),
        ([0.9, 0.1], [0.9, 0.1]),
        ([2.0**-1074, 1.0], [0.0, 1.0]),
    ],
)
def test_closed_distance_profiles_preserve_residuals_and_enclose_reference(
    predicted: list[float], observed: list[float]
) -> None:
    bounds = [[value, value] for value in predicted]
    receipt = closed_distance.score(predicted, observed, bounds)
    assert receipt["distance_profile"] == closed_distance.PROFILE
    assert (
        Fraction(receipt["prediction_raw_mass_residual"])
        == sum(map(Fraction, predicted)) - 1
    )
    assert (
        Fraction(receipt["observation_raw_mass_residual"])
        == sum(map(Fraction, observed)) - 1
    )
    with localcontext() as context:
        context.prec = 1100
        p = list(map(Decimal.from_float, predicted))
        q = list(map(Decimal.from_float, observed))
        left = [value / sum(p) for value in p]
        right = [value / sum(q) for value in q]
        reference = {
            "total_variation": sum(abs(a - b) for a, b in zip(left, right, strict=True))
            / 2,
            "hellinger_distance": (
                sum(
                    (
                        (a.sqrt() - b.sqrt()) ** 2
                        for a, b in zip(left, right, strict=True)
                    ),
                    Decimal(0),
                )
                / 2
            ).sqrt(),
        }
    for key, value in reference.items():
        lo, hi = receipt["numerical_ranges"][key]
        assert 0 <= lo <= receipt[key] <= hi <= 1
        assert Decimal.from_float(lo) <= value <= Decimal.from_float(hi)
        assert receipt[key] == pytest.approx(float(value), rel=2e-15, abs=0)


def test_closed_distance_refuses_overmass_beyond_binary64_conversion() -> None:
    declared = [0.5, 0.5000000008]
    residual = sum(map(Fraction, declared)) - 1
    with pytest.raises(ValueError, match=f"exact signed residual {residual}"):
        closed_distance.score(
            declared, [0.0, 1.0], [[value, value] for value in declared]
        )
