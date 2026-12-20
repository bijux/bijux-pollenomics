"""Bounded covariance certification preserves identity and refusal meaning."""

from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.reconstruction import composition


def _sample_covariance(left: np.ndarray, right: np.ndarray) -> float:
    """Independent centered exact oracle for the represented binary64 draws."""
    x = [Fraction.from_float(float(value)) for value in left]
    y = [Fraction.from_float(float(value)) for value in right]
    xmean, ymean = sum(x) / len(x), sum(y) / len(y)
    return float(
        sum((a - xmean) * (b - ymean) for a, b in zip(x, y, strict=True)) / (len(x) - 1)
    )


def _by_identity(result: pd.DataFrame, rings: tuple[str, ...]) -> pd.DataFrame:
    named = result.copy()
    named["ring"] = named["ring"].map(
        {f"ring_{index + 1}": name for index, name in enumerate(rings)}
    )
    return named.set_index(["ring", "taxon_i", "taxon_j"]).sort_index()


def test_production_budget_depends_on_ring_order_not_draw_identity() -> None:
    # Each 99 x 70 ring uses 252,945 exact-work units; two exceed 500,000.
    taxa = [f"taxon_{index:02}" for index in range(70)]
    values = np.empty((99, 2, len(taxa)))
    values[:, 0, :] = np.where(np.arange(99)[:, None] % 2, 3 / 512, 1 / 512)
    values[:, 1, :] = np.where(np.arange(99)[:, None] % 2, 5 / 512, 1 / 1024)
    status = np.full((99, 2), "valid")
    assert (values.sum(axis=2) <= 1).all()
    first = _by_identity(
        composition.conditioned_draw_covariance(values, status, taxa), ("east", "west")
    )
    reverse = _by_identity(
        composition.conditioned_draw_covariance(values[:, ::-1, :], status, taxa),
        ("west", "east"),
    )
    for index, ring in enumerate(("east", "west")):
        expected = _sample_covariance(values[:, index, 0], values[:, index, 0])
        certified = first if ring == "east" else reverse
        unavailable = reverse if ring == "east" else first
        assert (certified.loc[ring, "covariance_status"] == "estimated").all()
        assert (certified.loc[ring, "covariance"] == expected).all()
        assert (
            unavailable.loc[ring, "covariance_status"] == "numerically_unresolved"
        ).all()
        assert unavailable.loc[ring, "covariance"].isna().all()


def test_sufficient_budget_is_invariant_under_ring_and_taxon_permutations() -> None:
    values = np.array(
        [
            [[1 / 8, 3 / 8], [1 / 4, 1 / 2]],
            [[1 / 4, 1 / 4], [1 / 2, 1 / 4]],
            [[3 / 8, 1 / 8], [3 / 4, 0]],
        ]
    )
    status = np.full((3, 2), "valid")
    baseline = _by_identity(
        composition.conditioned_draw_covariance(values, status, ["oak", "pine"]),
        ("east", "west"),
    )
    permuted = _by_identity(
        composition.conditioned_draw_covariance(
            values[:, ::-1, ::-1], status, ["pine", "oak"]
        ),
        ("west", "east"),
    )
    pd.testing.assert_frame_equal(baseline, permuted)
    assert (baseline["covariance_status"] == "estimated").all()
    for r, ring in enumerate(("east", "west")):
        for i, left in enumerate(("oak", "pine")):
            for j, right in enumerate(("oak", "pine")):
                assert baseline.loc[
                    (ring, left, right), "covariance"
                ] == _sample_covariance(values[:, r, i], values[:, r, j])


def test_zero_certificate_budget_depends_on_taxon_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(composition, "COVARIANCE_EXACT_WORK_BUDGET", 0)
    monkeypatch.setattr(composition, "COVARIANCE_INTEGER_WORK_BUDGET", 0)
    monkeypatch.setattr(composition, "COVARIANCE_EXACT_ZERO_WORK_BUDGET", 12)
    values = np.array([[0, 2, 2], [2, 0, 0], [4, 2, 2], [2, 4, 4]], dtype=float) / 16
    assert _sample_covariance(values[:, 0], values[:, 1]) == 0
    assert _sample_covariance(values[:, 0], values[:, 2]) == 0
    status = np.full((4, 1), "valid")
    original = _by_identity(
        composition.conditioned_draw_covariance(
            values[:, None, :], status, ["a", "b", "c"]
        ),
        ("north",),
    )
    reordered = _by_identity(
        composition.conditioned_draw_covariance(
            values[:, None, [0, 2, 1]], status, ["a", "c", "b"]
        ),
        ("north",),
    )
    for other, winner in (("b", original), ("c", reordered)):
        row = winner.loc[("north", "a", other)]
        assert row["covariance_status"] == "estimated" and row["covariance"] == 0
    assert (
        original.loc[("north", "a", "c"), "covariance_status"]
        == "numerically_unresolved"
    )
    assert (
        reordered.loc[("north", "a", "b"), "covariance_status"]
        == "numerically_unresolved"
    )


def test_constant_and_insufficient_populations_remain_distinct() -> None:
    values = np.full((2, 3, 2), 0.25)
    status = np.array(
        [["valid", "valid", "unsupported"], ["valid", "nonfinite", "unsupported"]]
    )
    rows = _by_identity(
        composition.conditioned_draw_covariance(values, status, ["oak", "pine"]),
        ("constant", "one", "unsupported"),
    )
    assert (rows.loc["constant", "covariance_status"] == "estimated").all()
    assert (rows.loc["constant", "covariance"] == 0).all()
    assert (rows.loc["one", "covariance_status"] == "insufficient_draws").all()
    assert rows.loc["one", "covariance"].isna().all()
    assert (rows.loc["unsupported", "covariance_status"] == "unsupported").all()
    assert rows.loc["unsupported", "covariance"].isna().all()
