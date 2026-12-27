"""Unconditional finite-law moments require complete unit probability support."""

from collections.abc import Callable
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.uncertainty import legacy_statistics, statistics

Summary = Callable[[list[dict[str, Any]], list[str]], dict[str, Any]]


def _rows(numerator: int = 1, denominator: int = 4) -> list[dict[str, Any]]:
    coordinates = [
        {"role": "regional", "taxon": "Cerealia", "unit": "fraction"},
        {"role": "regional", "taxon": "Other", "unit": "fraction"},
    ]
    return [
        {
            "bin_id": "b",
            "status": "success",
            "mass": {"numerator": numerator, "denominator": denominator},
            "coordinates": coordinates,
            "values": values,
        }
        for values in ([0.4, 0.6], [0.8, 0.2])
    ]


@pytest.mark.parametrize(
    "summarize", [statistics.summaries, legacy_statistics.summaries]
)
def test_empty_probability_support_is_refused(summarize: Summary) -> None:
    with pytest.raises(ValueError, match="mass must equal one"):
        summarize([], ["b"])


@pytest.mark.parametrize(
    "summarize", [statistics.summaries, legacy_statistics.summaries]
)
@pytest.mark.parametrize("arithmetic_control", [False, True])
def test_partial_mass_is_refused_without_renormalization(
    summarize: Summary, arithmetic_control: bool
) -> None:
    rows = _rows()
    if arithmetic_control:
        rows[0]["values"] = [1.0, 0.0]
        rows[1]["values"] = [2.0, 0.0]
    with pytest.raises(ValueError, match="mass must equal one"):
        summarize(rows, ["b"])


@pytest.mark.parametrize(
    "summarize", [statistics.summaries, legacy_statistics.summaries]
)
@pytest.mark.parametrize("failed_child", [False, True])
def test_excess_mass_is_refused_even_if_a_child_failed(
    summarize: Summary, failed_child: bool
) -> None:
    rows = _rows(3, 4)
    if failed_child:
        rows[0].update(status="refused", values=None, coordinates=None)
    with pytest.raises(ValueError, match="mass must equal one"):
        summarize(rows, ["b"])


@pytest.mark.parametrize(
    "summarize", [statistics.summaries, legacy_statistics.summaries]
)
def test_failed_child_retains_mass_without_moments(summarize: Summary) -> None:
    rows = _rows(1, 2)
    rows[0].update(status="refused", values=None, coordinates=None)
    result = summarize(rows, ["b"])["b"]
    assert result["complete"] is False
    assert result["successful_mass"] == {"numerator": 1, "denominator": 2}
    assert result["failed_mass"] == {"numerator": 1, "denominator": 2}
    assert result["mean"] is None and result["population_covariance"] is None


@pytest.mark.parametrize(
    "summarize", [statistics.summaries, legacy_statistics.summaries]
)
def test_unit_mass_cover_moments_obey_the_convex_hull(summarize: Summary) -> None:
    rows = _rows(1, 2)
    result = summarize(rows, ["b"])["b"]
    assert result["complete"] is True
    assert result["successful_mass"] == {"numerator": 1, "denominator": 1}
    assert result["failed_mass"] == {"numerator": 0, "denominator": 1}
    assert result["mean"] == pytest.approx([0.6, 0.4], abs=1e-15)
    assert sum(result["mean"]) == pytest.approx(1.0, abs=1e-15)
    for axis, mean in enumerate(result["mean"]):
        values = [row["values"][axis] for row in rows]
        assert min(values) <= mean <= max(values)
    assert result["population_covariance"][0] == pytest.approx([0.04, -0.04])
    assert result["population_covariance"][1] == pytest.approx([-0.04, 0.04])
    assert result["automatic_renormalization"] is False
