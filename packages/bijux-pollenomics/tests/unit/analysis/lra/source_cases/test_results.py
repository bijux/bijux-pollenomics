"""Independent rational controls distinguish raw and per-case adjusted estimands."""

from fractions import Fraction
from importlib import import_module

import pytest


def summary(rows, weighted=True, *, legacy=False):
    return import_module(
        "bijux_pollenomics.analysis.lra.source_cases.results"
    ).design_summaries(rows, weighted=weighted, legacy=legacy)


def rows():
    coords = [{"taxon": "A", "role": "local"}, {"taxon": "B", "role": "local"}]
    return [
        {
            "case_id": "a",
            "status": "success",
            "mass": "1/4",
            "coordinates": coords,
            "raw_values": [-1 / 5, 6 / 5],
            "adjusted_values": [0, 1],
        },
        {
            "case_id": "b",
            "status": "success",
            "mass": "3/4",
            "coordinates": coords,
            "raw_values": [3 / 5, 2 / 5],
            "adjusted_values": [3 / 5, 2 / 5],
        },
    ]


def test_adjust_each_case_before_supplied_design_moments():
    result = summary(rows())
    assert result["raw"]["mean"] == pytest.approx(
        [float(Fraction(2, 5)), float(Fraction(3, 5))]
    )
    assert result["adjusted"]["mean"] == pytest.approx(
        [float(Fraction(9, 20)), float(Fraction(11, 20))]
    )
    assert result["raw"]["population_covariance"][0] == pytest.approx([3 / 25, -3 / 25])
    assert result["adjusted"]["population_covariance"][0] == pytest.approx(
        [27 / 400, -27 / 400]
    )
    assert summary(list(reversed(rows()))) == result


@pytest.mark.parametrize("failed", [1, 2])
def test_refused_mass_stays_in_law_and_moments_unavailable(failed):
    data = rows()
    for row in data[:failed]:
        row.update(
            status="refused", raw_values=None, adjusted_values=None, coordinates=None
        )
    result = summary(data)
    for estimand in result.values():
        assert estimand["mean"] is None and estimand["population_covariance"] is None
        assert estimand["failed_mass"] == (
            {"numerator": 1, "denominator": 4}
            if failed == 1
            else {"numerator": 1, "denominator": 1}
        )


def test_unweighted_sensitivity_does_not_invent_a_probability_law():
    data = rows()
    for row in data:
        row["mass"] = None
    result = summary(data, False)
    for estimand in result.values():
        assert estimand["complete"] is True
        assert estimand["mean"] is None and estimand["requested_mass"] is None
        assert estimand["population_covariance"] is None


@pytest.mark.parametrize("weighted", [False, True])
@pytest.mark.parametrize("legacy", [False, True])
def test_empty_source_case_design_is_never_complete(weighted, legacy):
    if weighted:
        with pytest.raises(ValueError, match="mass must equal one"):
            summary([], weighted, legacy=legacy)
        return
    for estimand in summary([], weighted, legacy=legacy).values():
        assert estimand["complete"] is False
        assert estimand["mean"] is None and estimand["population_covariance"] is None
        assert estimand["empirical_uncertainty_claimed"] is False
        assert estimand["requested_mass"] is None


@pytest.mark.parametrize("legacy", [False, True])
def test_partial_source_case_mass_does_not_supply_moments(legacy):
    data = rows()
    for row, values in zip(data, ([0.4, 0.6], [0.8, 0.2]), strict=True):
        row.update(mass="1/4", raw_values=values, adjusted_values=values)
    with pytest.raises(ValueError, match="mass must equal one"):
        summary(data, legacy=legacy)
