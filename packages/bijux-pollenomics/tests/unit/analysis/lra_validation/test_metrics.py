"""Separate vegetation/pollen denominators, zeros and invalid analytical outputs."""

from decimal import Decimal, localcontext
import json
from math import fsum, inf, isclose, log, nextafter, sqrt
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra_validation import (
    ValidationRefusal,
    pollen_deviance,
    score_pollen,
    score_vegetation,
)
from bijux_pollenomics.analysis.lra_validation.metrics import (
    admit_composition,
    hellinger_distance,
)
from bijux_pollenomics.analysis.lra_validation.metrics import (
    score_pollen as direct_score_pollen,
)


@pytest.mark.parametrize("large", [0.999999989, 0.999999991])
def test_composition_admission_reports_signed_mass_independent_of_order(
    large: float,
) -> None:
    values = [(f"small-{index}", 1e-9) for index in range(10)] + [("large", large)]
    expected = fsum([*(value for _, value in values), -1.0])
    for ordered in (values, values[::-1], values[::2] + values[1::2]):
        with pytest.raises(ValidationRefusal, match="Signed mass residual") as exc:
            admit_composition(dict(ordered))
        assert exc.value.reason_code == "unclosed_composition"
        assert float(str(exc.value).split("Signed mass residual: ")[1]) == expected
    assert (expected > 0) == (large > 0.99999999)


def test_composition_admission_exposes_residual_without_normalizing() -> None:
    values = {"a": 0.5, "b": nextafter(0.5, inf)}
    admitted = admit_composition(values)
    assert admitted.fractions == values
    assert admitted.mass_residual == fsum([*values.values(), -1.0])
    assert admitted.mass_residual > 0


def test_partial_observation_mass_refusal_is_order_independent() -> None:
    observations = [(f"small-{index}", 1e-9) for index in range(10)]
    observations += [("large", 0.999999991), ("unknown", None)]
    predicted = {name: (1.0 if name == "large" else 0.0) for name, _ in observations}
    for ordered in (observations, observations[::-1]):
        with pytest.raises(ValidationRefusal) as exc:
            score_vegetation(predicted, dict(ordered))
        assert exc.value.reason_code == "invalid_composition"


def test_historical_hellinger_keeps_source_admission_order() -> None:
    values = [(f"small-{index}", 1e-9) for index in range(10)]
    values.append(("large", 0.999999991))
    for ordered in (values, values[::-1]):
        supplied = dict(ordered)
        if isclose(sum(supplied.values()), 1.0, rel_tol=0, abs_tol=1e-9):
            assert (
                hellinger_distance(
                    supplied, supplied, arithmetic_profile="source-compatible-22c6e480"
                )
                == 0.0
            )
        else:
            with pytest.raises(ValidationRefusal):
                hellinger_distance(
                    supplied, supplied, arithmetic_profile="source-compatible-22c6e480"
                )
        with pytest.raises(ValidationRefusal, match="Signed mass residual"):
            hellinger_distance(supplied, supplied)


def test_current_vegetation_and_pollen_scores_refuse_superunit_distances() -> None:
    prediction = {"a": 0.5, "b": 0.5000000008, "c": 0.0, "d": 0.0}
    with pytest.raises(ValidationRefusal, match="Signed mass residuals") as vegetation:
        score_vegetation(prediction, {"a": 0.0, "b": 0.0, "c": 0.5, "d": 0.5})
    with pytest.raises(ValidationRefusal, match="Signed mass residuals") as pollen:
        score_pollen(prediction, {"a": 0, "b": 0, "c": 1, "d": 1})
    assert (
        vegetation.value.reason_code
        == pollen.value.reason_code
        == ("distance_outside_unit_interval")
    )


def test_bounded_scores_preserve_near_closed_admitted_components() -> None:
    prediction = {"a": 0.9, "b": 0.1 + 1e-10}
    observation = {"a": 0.9, "b": 0.1}
    vegetation = score_vegetation(prediction, observation)
    pollen = score_pollen(prediction, {"a": 9, "b": 1})
    delta = prediction["b"] - observation["b"]
    assert vegetation.total_variation == pollen.total_variation == delta / 2
    assert dict(vegetation.signed_error_by_taxon) == {"a": 0.0, "b": delta}


def test_current_vegetation_scores_keep_disjoint_boundary_with_conversion_noise() -> (
    None
):
    prediction = {"a": 0.5, "b": nextafter(0.5, inf), "c": 0.0, "d": 0.0}
    observation = {"a": 0.0, "b": 0.0, "c": 0.5, "d": nextafter(0.5, inf)}
    assert score_vegetation(prediction, observation).total_variation == 1.0
    assert score_vegetation(prediction, prediction).total_variation == 0.0


def test_disjoint_distance_recovers_from_sequential_roundoff() -> None:
    weights = (236, 448, 360, 860, 629, 790, 300)
    fractions = tuple(weight / sum(weights) for weight in weights)
    prediction = {
        f"{side}{index}": value if side == "a" else 0.0
        for side in ("a", "b")
        for index, value in enumerate(fractions)
    }
    observation = {
        f"{side}{index}": value if side == "b" else 0.0
        for side in ("a", "b")
        for index, value in enumerate(fractions)
    }
    assert score_vegetation(prediction, observation).total_variation == 1.0


def test_vegetation_fraction_metrics_have_explicit_taxon_denominator() -> None:
    score = score_vegetation({"tree": 0.8, "grass": 0.2}, {"tree": 0.6, "grass": 0.4})
    assert score.target == "vegetation_cover"
    assert score.status == "scored"
    assert score.mae_fraction == pytest.approx(0.2)
    assert score.rmse_fraction == pytest.approx(0.2)
    assert score.bias_fraction == pytest.approx(0)
    assert score.total_variation == pytest.approx(0.2)
    assert score.scored_taxon_count == 2


def test_missing_vegetation_never_becomes_zero_or_a_pollen_score() -> None:
    cover = {"tree": 1.0, "grass": 0.0}
    missing = score_vegetation(cover, {"tree": None, "grass": 0.0})
    zero = score_vegetation(cover, {"tree": 0.0, "grass": 1.0})
    pollen = score_pollen(cover, {"tree": 10, "grass": 0})
    assert missing.status == "missing_observation"
    assert missing.missing_observed_taxa == ("tree",)
    assert missing.mae_fraction is None and missing.scored_taxon_count == 0
    assert zero.mae_fraction == 1.0
    assert pollen.target == "pollen_composition" and pollen.mae_fraction == 0


@pytest.mark.parametrize(
    "predicted",
    [
        {"tree": -0.2, "grass": 1.2},
        {"tree": 0.2, "grass": 0.2},
        {"tree": float("nan"), "grass": 0.2},
        {"tree": True, "grass": 0},
    ],
)
def test_invalid_or_negative_analytical_love_is_not_clipped(
    predicted: dict[str, float],
) -> None:
    with pytest.raises(ValidationRefusal):
        score_vegetation(predicted, {"tree": 0.8, "grass": 0.2})


def test_absent_taxon_is_not_imputed_zero() -> None:
    with pytest.raises(ValidationRefusal) as error:
        score_vegetation({"tree": 1.0, "grass": 0}, {"tree": 1.0})
    assert error.value.reason_code == "taxon_denominator_mismatch"


def test_pollen_count_conditioned_deviance_uses_natural_log_no_pseudocounts() -> None:
    score = score_pollen({"tree": 0.25, "grass": 0.75}, {"tree": 5, "grass": 5})
    assert score.count_conditioned_deviance == pytest.approx(
        2 * (5 * log(2) + 5 * log(2 / 3))
    )
    assert score.observed_total_count == 10
    assert score.mae_fraction == 0.25


def test_impossible_pollen_prediction_has_explicit_json_safe_failure() -> None:
    score = score_pollen({"tree": 1.0, "grass": 0.0}, {"tree": 9, "grass": 1})
    assert score.zero_probability_positive_count
    assert score.count_conditioned_deviance is None
    json.dumps(score.as_dict(), allow_nan=False)


def test_zero_count_is_not_missing_and_zero_total_is_unscorable() -> None:
    prediction = {"tree": 1.0, "grass": 0.0}
    assert (
        score_pollen(prediction, {"tree": 10, "grass": 0}).count_conditioned_deviance
        == 0
    )
    empty = score_pollen(prediction, {"tree": 0, "grass": 0})
    assert empty.status == "zero_total_count" and empty.observed_total_count == 0
    assert (
        score_pollen(prediction, {"tree": 10, "grass": None}).status
        == "missing_observation"
    )


@pytest.mark.parametrize("count", [-1, True, 0.5, float("inf")])
def test_non_count_units_are_refused(count: Any) -> None:
    with pytest.raises(ValidationRefusal):
        score_pollen({"tree": 1.0}, {"tree": count})


def test_extremely_small_positive_probability_has_finite_deviance() -> None:
    score = score_pollen({"tree": 5e-324, "grass": 1.0}, {"tree": 1, "grass": 0})
    assert score.count_conditioned_deviance == pytest.approx(-2 * log(5e-324))
    assert not score.zero_probability_positive_count
    json.dumps(score.as_dict(), allow_nan=False)


def test_imprecise_count_total_and_unrepresentable_fractions_refuse() -> None:
    with pytest.raises(ValidationRefusal, match="exact binary64 integer"):
        score_pollen({"tree": 1.0}, {"tree": 2**53 + 1})
    with pytest.raises(ValidationRefusal, match="binary64 range"):
        score_vegetation({"tree": 10**1000}, {"tree": 1.0})


def test_signed_errors_remain_available_by_taxon_for_cohort_bias() -> None:
    score = score_vegetation({"tree": 0.8, "grass": 0.2}, {"tree": 0.6, "grass": 0.4})
    assert dict(score.signed_error_by_taxon) == pytest.approx(
        {"tree": 0.2, "grass": -0.2}
    )


def _decimal_rmse(predicted: dict[str, float], observed: dict[str, float]) -> float:
    from decimal import Decimal, localcontext

    with localcontext() as context:
        context.prec = 1100
        errors = [
            Decimal.from_float(predicted[key]) - Decimal.from_float(observed[key])
            for key in sorted(predicted)
        ]
        mean_square = sum((value * value for value in errors), Decimal(0)) / len(errors)
        return float(mean_square.sqrt())


@pytest.mark.parametrize("value", [1e-154, 1e-160, 1e-200, 1e-300, 1e-320, 5e-324])
@pytest.mark.parametrize("reverse", [False, True])
def test_tiny_composition_rmse_preserves_representable_fraction_error(
    value: float, reverse: bool
) -> None:
    from math import ulp

    predicted = {"rare": value, "tree": 0.5, "grass": 0.5}
    observed = {"rare": 0.0, "tree": 0.5, "grass": 0.5}
    if reverse:
        predicted, observed = observed, predicted
    expected = _decimal_rmse(predicted, observed)
    result = score_vegetation(predicted, observed)
    assert expected > 0 and result.rmse_fraction is not None
    assert result.rmse_fraction > 0
    assert abs(result.rmse_fraction - expected) <= 2 * ulp(expected)
    assert result.target == "vegetation_cover" and result.status == "scored"
    assert result.taxon_count == result.scored_taxon_count == 3
    assert result.mae_fraction == value / 3
    assert result.total_variation == value / 2
    assert result.signed_error_by_taxon == tuple(
        (key, predicted[key] - observed[key]) for key in sorted(predicted)
    )
    reordered = score_vegetation(
        dict(reversed(list(predicted.items()))), dict(reversed(list(observed.items())))
    )
    assert reordered == result
    json.dumps(result.as_dict(), allow_nan=False)


@pytest.mark.parametrize("value", [1e-160, 1e-200, 1e-300])
def test_tiny_pollen_rmse_keeps_count_denominator_and_deviance(value: float) -> None:
    from math import ulp

    predicted = {"rare": value, "tree": 0.5, "grass": 0.5}
    counts = {"rare": 0, "tree": 1, "grass": 1}
    expected = _decimal_rmse(predicted, {"rare": 0.0, "tree": 0.5, "grass": 0.5})
    result = score_pollen(predicted, counts)
    assert result.rmse_fraction is not None and result.rmse_fraction > 0
    assert abs(result.rmse_fraction - expected) <= 2 * ulp(expected)
    assert result.observed_total_count == 2
    assert result.count_conditioned_deviance == 0
    assert not result.zero_probability_positive_count
    assert result.target == "pollen_composition" and result.scored_taxon_count == 3


@pytest.mark.parametrize(
    ("predicted", "observed"),
    [
        ({"tree": 0.8, "grass": 0.2}, {"tree": 0.6, "grass": 0.4}),
        ({"tree": 1.0, "grass": 0.0}, {"tree": 0.0, "grass": 1.0}),
        (
            {"rare": 1e-300, "tree": 0.75, "grass": 0.25},
            {"rare": 0.0, "tree": 0.5, "grass": 0.5},
        ),
    ],
)
def test_normal_mean_square_keeps_existing_bitwise_arithmetic(
    predicted: dict[str, float], observed: dict[str, float]
) -> None:
    errors = [predicted[key] - observed[key] for key in sorted(predicted)]
    expected = sqrt(sum(value * value for value in errors) / len(errors))
    result = score_vegetation(predicted, observed)
    assert result.rmse_fraction is not None
    assert result.rmse_fraction.hex() == expected.hex()


def test_true_zero_and_missing_observation_keep_their_postures() -> None:
    composition = {"rare": 1e-300, "tree": 0.5, "grass": 0.5}
    zero = score_vegetation(composition, composition)
    assert zero.rmse_fraction == 0 and zero.status == "scored"
    missing = score_vegetation(composition, {"rare": None, "tree": 0.5, "grass": 0.5})
    assert missing.status == "missing_observation"
    assert missing.rmse_fraction is None and missing.scored_taxon_count == 0


def _smallest_subnormal_axis(
    taxon_count: int, changed_taxa: int
) -> tuple[dict[str, float], dict[str, float]]:
    from math import nextafter

    smallest = nextafter(0.0, 1.0)
    predicted = {
        f"rare{index:02}": smallest if index < changed_taxa else 0.0
        for index in range(taxon_count - 2)
    }
    observed = dict.fromkeys(predicted, 0.0)
    predicted.update(tree=0.5, grass=0.5)
    observed.update(tree=0.5, grass=0.5)
    return predicted, observed


@pytest.mark.parametrize("taxon_count,changed_taxa", [(17, 5), (31, 7)])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("permutation", ["original", "reverse", "rotate"])
def test_smallest_subnormal_rmse_rounds_only_the_final_fraction(
    taxon_count: int, changed_taxa: int, reverse: bool, permutation: str
) -> None:
    from math import nextafter

    predicted, observed = _smallest_subnormal_axis(taxon_count, changed_taxa)
    if reverse:
        predicted, observed = observed, predicted
    keys = list(predicted)
    if permutation == "reverse":
        keys.reverse()
    elif permutation == "rotate":
        keys = keys[3:] + keys[:3]
    predicted = {key: predicted[key] for key in keys}
    observed = {key: observed[key] for key in reversed(keys)}
    expected = _decimal_rmse(predicted, observed)
    assert expected == (nextafter(0.0, 1.0) if taxon_count == 17 else 0.0)
    result = score_vegetation(predicted, observed)
    assert result.rmse_fraction == expected
    assert result.taxon_count == result.scored_taxon_count == taxon_count
    assert result.target == "vegetation_cover" and result.status == "scored"


@pytest.mark.parametrize("taxon_count,changed_taxa", [(17, 5), (31, 7)])
def test_pollen_smallest_subnormal_rmse_keeps_declared_axis(
    taxon_count: int, changed_taxa: int
) -> None:
    predicted, observed = _smallest_subnormal_axis(taxon_count, changed_taxa)
    counts = {key: 1 if key in {"tree", "grass"} else 0 for key in observed}
    result = score_pollen(predicted, counts)
    assert result.observed_total_count == 2 and result.taxon_count == taxon_count
    assert result.rmse_fraction == _decimal_rmse(predicted, observed)
    assert result.count_conditioned_deviance == 0
    assert not result.zero_probability_positive_count


@pytest.mark.parametrize(
    "taxon_count,units,expected_units",
    [(100, 5, 0), (36, 3, 0), (4, 3, 2), (16, 6, 2), (16, 10, 2)],
)
@pytest.mark.parametrize("reverse", [False, True])
def test_exact_subnormal_half_ties_choose_even_final_fraction(
    taxon_count: int, units: int, expected_units: int, reverse: bool
) -> None:
    from math import nextafter

    smallest = nextafter(0.0, 1.0)
    predicted, observed = _smallest_subnormal_axis(taxon_count, 0)
    predicted["rare00"] = units * smallest
    if reverse:
        predicted, observed = observed, predicted
    reference = _decimal_rmse(predicted, observed)
    assert reference == expected_units * smallest
    assert score_vegetation(predicted, observed).rmse_fraction == reference


@pytest.mark.parametrize("taxon_count,changed_taxa", [(3, 1), (17, 15), (100, 98)])
@pytest.mark.parametrize("offset", [-3, -2, -1, 0, 1, 2, 3])
@pytest.mark.parametrize("reverse", [False, True])
def test_rmse_minimum_normal_seam_rounds_exact_declared_axis(
    taxon_count: int, changed_taxa: int, offset: int, reverse: bool
) -> None:
    from decimal import Decimal, localcontext
    from math import nextafter
    from sys import float_info

    smallest = nextafter(0.0, 1.0)
    with localcontext() as context:
        context.prec = 1100
        center = float(
            Decimal.from_float(float_info.min)
            * (Decimal(taxon_count) / Decimal(changed_taxa)).sqrt()
        )
    predicted, observed = _smallest_subnormal_axis(taxon_count, 0)
    for index in range(changed_taxa):
        predicted[f"rare{index:02}"] = center + offset * smallest
    if reverse:
        predicted, observed = observed, predicted
    expected = _decimal_rmse(predicted, observed)
    result = score_vegetation(predicted, observed)
    assert result.rmse_fraction == expected
    assert result.taxon_count == result.scored_taxon_count == taxon_count
    assert result.target == "vegetation_cover" and result.status == "scored"
    assert result.signed_error_by_taxon == tuple(
        (key, predicted[key] - observed[key]) for key in sorted(predicted)
    )
    assert (
        score_vegetation(
            dict(reversed(list(predicted.items()))),
            dict(reversed(list(observed.items()))),
        )
        == result
    )


@pytest.mark.parametrize("taxon_count,changed_taxa", [(3, 1), (17, 15), (100, 98)])
def test_pollen_rmse_minimum_normal_seam_retains_counts_and_refusals(
    taxon_count: int, changed_taxa: int
) -> None:
    from decimal import Decimal, localcontext
    from math import nextafter
    from sys import float_info

    with localcontext() as context:
        context.prec = 1100
        center = float(
            Decimal.from_float(float_info.min)
            * (Decimal(taxon_count) / Decimal(changed_taxa)).sqrt()
        )
    predicted, observed = _smallest_subnormal_axis(taxon_count, 0)
    for index in range(changed_taxa):
        predicted[f"rare{index:02}"] = center - nextafter(0.0, 1.0)
    counts: dict[str, int | None] = {
        key: 1 if key in {"tree", "grass"} else 0 for key in observed
    }
    result = score_pollen(predicted, counts)
    assert result.rmse_fraction == _decimal_rmse(predicted, observed)
    assert result.taxon_count == taxon_count and result.observed_total_count == 2
    assert result.count_conditioned_deviance == 0
    assert not result.zero_probability_positive_count
    counts["rare00"] = None
    missing = score_pollen(predicted, counts)
    assert missing.status == "missing_observation" and missing.rmse_fraction is None
    with pytest.raises(ValidationRefusal, match="nonnegative integer"):
        score_pollen(
            predicted,
            {key: True if key == "rare00" else value for key, value in counts.items()},
        )


@pytest.mark.parametrize("offset", [-4, -2, -1, 0, 1, 2, 4])
def test_rmse_adjacent_normal_guard_edge_has_bounded_fraction_error(
    offset: int,
) -> None:
    from decimal import Decimal, localcontext
    from math import nextafter, ulp
    from sys import float_info

    with localcontext() as context:
        context.prec = 1100
        center = float(Decimal.from_float(1.5 * float_info.min) * Decimal(3).sqrt())
    predicted = {
        "rare": center + offset * nextafter(0.0, 1.0),
        "tree": 0.5,
        "grass": 0.5,
    }
    observed = {"rare": 0.0, "tree": 0.5, "grass": 0.5}
    expected = _decimal_rmse(predicted, observed)
    result = score_vegetation(predicted, observed)
    assert result.rmse_fraction is not None
    assert abs(result.rmse_fraction - expected) <= 2 * ulp(expected)


def _independent_deviance(
    prediction: dict[str, float], counts: dict[str, int]
) -> float:
    with localcontext() as context:
        context.prec = 150
        total = Decimal(sum(counts.values()))
        return float(
            max(
                Decimal(0),
                2
                * sum(
                    Decimal(count)
                    * (
                        Decimal(count) / (total * Decimal.from_float(prediction[taxon]))
                    ).ln()
                    for taxon, count in counts.items()
                    if count
                ),
            )
        )


@pytest.mark.parametrize(
    ("size", "offset"),
    [
        (2**52, 2**-28),
        (2**52, 2**-23),
        (2**52, 2**-24),
        (2**52, 2**-53),
        (500, 0.500000001 - 0.5),
        (500, 2**-16),
        (500, 0.0),
    ],
)
def test_pollen_deviance_preserves_small_supported_differences(
    size: int, offset: float
) -> None:
    prediction = {"tree": 0.5 + offset, "grass": 0.5 - offset}
    counts = dict.fromkeys(prediction, size)
    expected = _independent_deviance(prediction, counts)
    assert (expected > 0) == (offset > 0)
    assert score_pollen(prediction, counts).count_conditioned_deviance == expected
    assert (
        direct_score_pollen(prediction, counts).count_conditioned_deviance == expected
    )
    reversed_prediction = dict(reversed(list(prediction.items())))
    assert (
        score_pollen(reversed_prediction, counts).count_conditioned_deviance == expected
    )


def test_retained_deviance_profile_preserves_log_difference_rounding() -> None:
    prediction = {"tree": 0.5 + 2**-28, "grass": 0.5 - 2**-28}
    counts = dict.fromkeys(prediction, 2**52)
    historical = score_pollen(
        prediction, counts, deviance_profile="source-compatible-f2c3fd6d"
    )
    assert historical.count_conditioned_deviance == 0.0
    assert score_pollen(prediction, counts).count_conditioned_deviance == 0.5


@pytest.mark.parametrize("equal", [False, True])
def test_pollen_deviance_resolves_500_distinct_taxa_at_the_count_limit(
    equal: bool,
) -> None:
    terms = [2**44 + index for index in range(499)]
    terms.append(2**53 - sum(terms))
    counts = {str(index): term for index, term in enumerate(terms)}
    shifted = list(terms)
    if not equal:
        shifted[0] += 256
        shifted[1] -= 256
    prediction = {str(index): term / 2**53 for index, term in enumerate(shifted)}
    expected = _independent_deviance(prediction, counts)
    assert (expected > 0) == (not equal)
    assert score_pollen(prediction, counts).count_conditioned_deviance == expected


def test_pollen_deviance_refuses_when_enclosure_cannot_determine_rounding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(pollen_deviance, "_PRECISIONS", (2,))
    with pytest.raises(ValidationRefusal) as refused:
        score_pollen(
            {"tree": 0.5 + 2**-28, "grass": 0.5 - 2**-28}, {"tree": 500, "grass": 500}
        )
    assert refused.value.reason_code == "pollen_deviance_uncertified"
