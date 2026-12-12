"""Check explicitly hypothetical SE-envelope sensitivity of retained rows."""

from fractions import Fraction
from itertools import permutations
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.essd_reproduction.pft_covariance.rounding_sensitivity import (
    diagnostic,
    minimum_uniform_half_width,
)


def test_exact_uniform_envelope_boundary() -> None:
    """A maximal component needs one-third of the triangle deficit."""
    assert minimum_uniform_half_width(
        (Fraction(7), Fraction(2), Fraction(1))
    ) == Fraction(4, 3)
    assert all(
        minimum_uniform_half_width(p) == Fraction(4, 3)
        for p in permutations((Fraction(7), Fraction(2), Fraction(1)))
    )
    assert minimum_uniform_half_width((Fraction(3), Fraction(2), Fraction(1))) == 0
    assert minimum_uniform_half_width((Fraction(0), Fraction(0), Fraction(0))) == 0
    with pytest.raises(ValueError, match="nonnegative"):
        minimum_uniform_half_width((Fraction(-1), Fraction(2), Fraction(3)))


def test_retained_sweden_source_and_hypothetical_thresholds() -> None:
    """Reconcile the historical refusals with exact native SE literals."""
    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    result = diagnostic(root)
    assert result["population"] == {
        "total": 650,
        "assessed": 567,
        "not_assessed": 83,
        "no_data": 82,
        "invalid": 1,
    }
    assert result["point_triangle_failures"] == 341
    assert result["point_triangle_not_excluded"] == 226
    assert [x["still_excluded"] for x in result["thresholds"]] == [
        341,
        340,
        339,
        330,
        256,
    ]
    assert all(
        x["still_excluded"] + x["not_excluded"] == 567 for x in result["thresholds"]
    )
    extreme = max(
        result["assessed_rows"], key=lambda r: Fraction(r["minimum_epsilon_pp"])
    )
    assert (extreme["grid_id"], extreme["window"]) == ("779", 20)
    assert Fraction(extreme["minimum_epsilon_pp"]) == Fraction("8.89689163202177")
    assert len(result["unassessed_rows"]) == 83


def test_source_pin_drift_refuses_before_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A changed pinned input cannot silently enter the calculation."""
    from bijux_pollenomics_dev.essd_reproduction.pft_covariance import (
        rounding_sensitivity,
    )

    monkeypatch.setattr(rounding_sensitivity, "_pins", lambda _: {})
    with pytest.raises(ValueError, match="identity changed"):
        diagnostic(Path.cwd())


def test_changed_disposition_is_refused_by_actual_reconciliation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Changing a parsed eligibility decision cannot enter the diagnostic."""
    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import CellWindow

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    original = paired_sensitivity._reconcile

    def changed(cells: tuple[CellWindow, ...], rows: list[dict[str, str]]) -> None:
        altered = [row.copy() for row in rows]
        eligible = next(row for row in altered if row["status"] == "eligible")
        eligible["status"] = "no_data"
        original(cells, altered)

    monkeypatch.setattr(paired_sensitivity, "_reconcile", changed)
    with pytest.raises(ValueError, match="Disposition mask changed"):
        diagnostic(root)


def test_exact_threshold_includes_boundary() -> None:
    """Equality is distinct from a positive exact exceedance."""
    from bijux_pollenomics_dev.essd_reproduction.pft_covariance.rounding_sensitivity import (
        _threshold_counts,
    )

    rows = [
        {"minimum_epsilon_pp": "1/3"},
        {"minimum_epsilon_pp": "1000000000000000001/3000000000000000000"},
    ]
    assert _threshold_counts(rows, Fraction(1, 3)) == {
        "still_excluded": 1,
        "not_excluded": 1,
    }


def test_swapped_receipt_views_refuse_current_analysis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The current consumer must not interpret a predecessor view as current."""
    from bijux_pollenomics.collection.sources.landclim.collection.receipt import (
        predecessor as receipt,
    )

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    capture = receipt.capture_receipt_views

    def swapped(raw: Path, predecessor: Path) -> receipt.LandClimReceiptViews:
        views = capture(raw, predecessor)
        return receipt.LandClimReceiptViews(views.successor, views.predecessor)

    monkeypatch.setattr(receipt, "capture_receipt_views", swapped)
    with pytest.raises(ValueError, match="Current archive receipt changed"):
        diagnostic(root, use_receipt_views=True)


def test_current_analysis_does_not_require_historical_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The independent current result survives an unavailable predecessor."""
    from bijux_pollenomics.collection.sources.landclim.collection.receipt import (
        predecessor as receipt,
    )

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )

    def unavailable(raw: Path, predecessor: Path) -> receipt.LandClimReceiptViews:
        raise ValueError("historical receipt unavailable")

    monkeypatch.setattr(receipt, "capture_receipt_views", unavailable)
    assert diagnostic(root)["population"]["assessed"] == 567
    with pytest.raises(ValueError, match="historical receipt unavailable"):
        diagnostic(root, use_receipt_views=True)


def test_changed_receipt_after_capture_refuses_view_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The optional shared view rechecks its historical receipt before returning."""
    from bijux_pollenomics.core.filesystem import regular_inputs as bounded_inputs

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    monkeypatch.setattr(
        bounded_inputs, "read_regular_file", lambda *_a, **_kw: b"changed"
    )
    with pytest.raises(ValueError, match="Historical receipt changed"):
        diagnostic(root, use_receipt_views=True)
