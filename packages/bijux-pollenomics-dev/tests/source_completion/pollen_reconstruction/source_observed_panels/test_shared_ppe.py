"""Shared PPE covariance preserves the retained Swedish result support."""

from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.source_observed_panels import (
    shared_ppe,
)


def test_actual_retained_swedish_support_and_exact_gram() -> None:
    root = Path(__file__).resolve().parents[6]
    result = shared_ppe.read(root)
    assert result["classification_counts"] == {
        "complete_membership": 45,
        "partial_membership": 27,
        "all_members_absent": 3,
    }
    assert len(result["dispositions"]) == 75
    assert len(result["result_axes"]) == 45
    factors = [Fraction(value) for value in result["first_taxon_factors"]]
    alpha = Fraction(result["shared_ppe_scale"])
    assert len(factors) == 45 and alpha > 0
    assert shared_ppe.entry(result, 0, 44) == alpha * factors[0] * factors[44]
    assert shared_ppe.entry(result, 0, 44, second_taxon="Ulmus") == -shared_ppe.entry(
        result, 0, 44
    )
    assert shared_ppe.entry(
        result, 0, 44, first_taxon="Ulmus", second_taxon="Ulmus"
    ) == shared_ppe.entry(result, 0, 44)
    assert result["assumption_id"] == "shared-diagonal-ppe-delta.v1"
    assert float(shared_ppe.entry(result, 0, 44)) == pytest.approx(0.0003041675244)
    vector = [(-1) ** i * (i + 1) for i in range(45)]
    lhs = sum(
        Fraction(vector[i] * vector[j]) * shared_ppe.entry(result, i, j)
        for i in range(45)
        for j in range(45)
    )
    assert (
        lhs
        == alpha
        * sum(Fraction(v) * f for v, f in zip(vector, factors, strict=True)) ** 2
        >= 0
    )


def inputs() -> tuple[dict[str, Any], dict[str, Any], list[tuple[float, float]]]:
    root = Path(__file__).resolve().parents[6]
    report = json.loads((root / shared_ppe.REPORT).read_bytes())
    domain = json.loads((root / shared_ppe.DOMAIN).read_bytes())
    return (
        report,
        domain,
        shared_ppe._parameters((root / shared_ppe.PARAMETERS).read_bytes()),
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "taxa",
        "ppe",
        "window",
        "missing",
        "duplicate",
        "missing_zero",
        "count",
        "cover",
        "se",
    ],
)
def test_invalid_axes_assumptions_and_support_refuse(mutation: str) -> None:
    report, domain, params = inputs()
    if mutation == "taxa":
        report["scientific_assumptions"]["pooling_panel"].reverse()
    elif mutation == "ppe":
        params.reverse()
    elif mutation == "window":
        report["multisite_baseline_windows"][0]["younger_cal_bp"] += 1
    elif mutation == "missing":
        domain["windows"].pop()
    elif mutation == "duplicate":
        domain["windows"][0] = deepcopy(domain["windows"][1])
    elif mutation == "missing_zero":
        domain["windows"][0]["missing_units_filled_as_zero"] = True
    elif mutation == "count":
        first = report["multisite_baseline_windows"][0][
            "selected_panel_counts_by_dataset"
        ]
        first[next(iter(first))] = [0, 0]
    elif mutation == "cover":
        report["multisite_baseline_windows"][0]["conditional_panel_cover"].reverse()
        report["multisite_baseline_windows"][0]["conditional_panel_cover"][0] = 2
    else:
        report["multisite_baseline_windows"][0]["conditional_standard_error"] = [0, 0]
    with pytest.raises(ValueError):
        shared_ppe.derive(report, domain, params)


@pytest.mark.parametrize("path", list(shared_ppe.PINS))
def test_changed_retained_source_refuses(tmp_path: Path, path: str) -> None:
    root = Path(__file__).resolve().parents[6]
    for source in shared_ppe.PINS:
        destination = tmp_path / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((root / source).read_bytes())
    target = tmp_path / path
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(ValueError, match="source identity"):
        shared_ppe.read(tmp_path)


def test_source_change_during_calculation_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]
    for source in shared_ppe.PINS:
        destination = tmp_path / source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((root / source).read_bytes())
    original = shared_ppe.derive

    def changed(
        report: dict[str, Any],
        domain: dict[str, Any],
        parameters: list[tuple[float, float]],
    ) -> dict[str, Any]:
        result = original(report, domain, parameters)
        target = tmp_path / shared_ppe.DOMAIN
        target.write_bytes(target.read_bytes() + b" ")
        return result

    monkeypatch.setattr(shared_ppe, "derive", changed)
    with pytest.raises(ValueError, match="source changed"):
        shared_ppe.read(tmp_path)


def test_invalid_entry_axis_refuses() -> None:
    result = shared_ppe.read(Path(__file__).resolve().parents[6])
    with pytest.raises(ValueError, match="index"):
        shared_ppe.entry(result, True, 0)
    with pytest.raises(ValueError, match="taxon"):
        shared_ppe.entry(result, 0, 1, first_taxon="Poaceae")


def test_independent_pooled_site_ppe_derivatives() -> None:
    """Two unequal sites use a shared PPE vector before panel closure."""
    counts = ((31, 7), (5, 23))
    deposition = ((0.31, 0.19), (0.22, 0.47))
    means = (5.106, 1.27)

    def first_cover(ppe: tuple[float, float]) -> float:
        weights = [
            sum(
                row[taxon] / (factor[taxon] * ppe[taxon])
                for row, factor in zip(counts, deposition, strict=True)
            )
            for taxon in range(2)
        ]
        return weights[0] / sum(weights)

    q = first_cover(means)
    for axis, sign in enumerate((-1, 1)):
        h = means[axis] * 1e-5
        low, high = list(means), list(means)
        low[axis] -= h
        high[axis] += h
        numerical = (
            first_cover((high[0], high[1])) - first_cover((low[0], low[1]))
        ) / (2 * h)
        assert numerical == pytest.approx(sign * q * (1 - q) / means[axis], rel=1e-8)


def test_exact_other_taxon_signs_and_units() -> None:
    result = shared_ppe.read(Path(__file__).resolve().parents[6])
    assert result["unit"] == "fraction_squared"
    for i, j in ((0, 0), (0, 44), (17, 21)):
        value = shared_ppe.entry(result, i, j)
        assert value == shared_ppe.entry(result, j, i)
        assert -value == shared_ppe.entry(result, i, j, second_taxon="Ulmus")
        assert -value == shared_ppe.entry(result, i, j, first_taxon="Ulmus")
        assert value == shared_ppe.entry(
            result, i, j, first_taxon="Ulmus", second_taxon="Ulmus"
        )
