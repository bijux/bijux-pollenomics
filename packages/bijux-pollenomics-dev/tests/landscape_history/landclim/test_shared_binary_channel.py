"""Exact and source-bound shared binary channel controls."""

from fractions import Fraction as F
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS
from bijux_pollenomics_dev.landscape_history.landclim.shared_channel import source
from bijux_pollenomics_dev.landscape_history.landclim.shared_channel.binary import (
    Channel,
    Margin,
    MarginError,
    analyze,
    check_channel,
    propagation_bound,
    robust_separation,
)
from bijux_pollenomics_dev.landscape_history.landclim.shared_channel.source import (
    source_panel,
)
from bijux_pollenomics_dev.landscape_history.landclim.turnover import calculation_pins

AXES = ("tree_assigned", "non_tree")


def test_identified_channel_and_identity() -> None:
    rows = (
        Margin("a", F(0), F(1, 5)),
        Margin("b", F(1, 2), F(1, 2)),
        Margin("c", F(1), F(4, 5)),
    )
    result = analyze(AXES, rows)
    assert result.rank == 2 and result.unique and result.status == "feasible"
    channel = Channel(F(4, 5), F(1, 5))
    assert result.channels == (channel,)
    check_channel(result, rows, channel)
    assert propagation_bound(channel, F(1, 10)) == F(3, 50)
    with pytest.raises(ValueError):
        check_channel(result, (Margin("changed", F(0), F(1, 5)), *rows[1:]), channel)
    with pytest.raises(ValueError):
        check_channel(result, rows, Channel(F(1), F(1, 5)))


def test_rank_one_identification_and_refusal() -> None:
    ambiguous = analyze(AXES, (Margin("a", F(1, 2), F(1, 2)),))
    assert not ambiguous.unique and len(ambiguous.channels) == 2
    assert analyze(AXES, (Margin("a", F(1, 2), F(0)),)).unique
    assert not analyze(AXES, (Margin("a", F(0), F(0)),)).unique
    result = analyze(AXES, (Margin("a", F(1, 2), F(0)), Margin("b", F(1, 2), F(1))))
    assert result.status == "infeasible" and result.separator is not None
    with pytest.raises(ValueError):
        analyze(AXES, (Margin("a", F(0), F(0)), Margin("a", F(1), F(1))))


def test_pairwise_contraction_does_not_imply_a_common_channel() -> None:
    rows = (
        Margin("a", F(0), F(0)),
        Margin("b", F(1, 2), F(1, 2)),
        Margin("c", F(1), F(1, 2)),
    )
    assert all(
        abs(a.after - b.after) <= abs(a.before - b.before) for a in rows for b in rows
    )
    result = analyze(AXES, rows)
    assert result.status == "infeasible" and result.separator is not None
    zero = tuple(MarginError(row.identity, F(0), F(0)) for row in rows)
    assert robust_separation(result, rows, zero).remains_infeasible
    at_boundary = (zero[0], MarginError("b", F(1, 4), F(0)), zero[2])
    boundary = robust_separation(result, rows, at_boundary)
    assert boundary.gap == boundary.error_bound and not boundary.remains_infeasible
    large = tuple(MarginError(row.identity, F(1), F(1)) for row in rows)
    assert not robust_separation(result, rows, large).remains_infeasible
    with pytest.raises(ValueError):
        robust_separation(result, rows[::-1], zero)
    with pytest.raises(ValueError):
        robust_separation(result, rows, (MarginError("other", F(0), F(0)), *zero[1:]))


def test_affine_but_unstochastic_channel_has_endpoint_separator() -> None:
    rows = (Margin("a", F(1, 4), F(0)), Margin("b", F(1, 2), F(1, 2)))
    result = analyze(AXES, rows)
    assert result.status == "infeasible" and result.separator is not None
    assert result.separator.input_target == 0 and result.separator.value < 0


def test_retained_cohort_reconciles_and_checks_witness() -> None:
    root = Path(__file__).resolve().parents[5]
    account = source_panel(root, first=WINDOWS[1], second=WINDOWS[0])
    result = account.channel
    if not result.rows or not account.source_sha256 or not account.calculation_sha256:
        pytest.fail(
            "Source account did not retain its complete represented panel",
            pytrace=False,
        )
    if result.status == "feasible":
        for channel in result.channels:
            check_channel(result, result.rows, channel)
    else:
        errors = tuple(MarginError(row.identity, F(0), F(0)) for row in result.rows)
        if not robust_separation(result, result.rows, errors).remains_infeasible:
            pytest.fail("Source separator failed its exact check", pytrace=False)
    with pytest.raises(ValueError):
        source_panel(root, first=(True, WINDOWS[0][1]), second=WINDOWS[0])


def test_changed_runtime_receipt_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[5]
    original = calculation_pins
    count = 0

    def changed(repository: Path) -> dict[str, str]:
        nonlocal count
        count += 1
        pins = original(repository)
        if count == 2:
            pins["changed-owner"] = "different"
        return pins

    monkeypatch.setattr(source, "calculation_pins", changed)
    with pytest.raises(ValueError, match="runtime calculation changed"):
        source_panel(root, first=WINDOWS[1], second=WINDOWS[0])
