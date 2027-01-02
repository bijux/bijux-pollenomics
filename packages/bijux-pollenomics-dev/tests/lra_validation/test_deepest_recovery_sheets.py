"""Compare sheet-level requests with the maintained cell-level host plan."""

from pathlib import Path
from typing import cast

import pytest

from bijux_pollenomics_dev.lra_validation import deepest_resolution_plan as host
from bijux_pollenomics_dev.lra_validation.deepest_recovery_sheets import (
    RecoverySheet,
    VariableSeries,
    checked_sheet_zero_plans,
)


def test_shared_sheet_cost_and_explicit_cell_findings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[list[dict[str, object]]] = []
    monkeypatch.setattr(
        host, "_check_requests", lambda value, checker: requests.append(value)
    )
    series = (
        VariableSeries("cereal", ("deep", "known", "later"), (None, True, None)),
        VariableSeries("grass", ("deep", "known", "later"), (None, True, None)),
    )
    # The sheet establishes cereal only: the grass blank remains unknown.
    result = checked_sheet_zero_plans(
        series, (RecoverySheet("sheet", "deep", 7, ("cereal",)),), Path("checker")
    )
    assert result.sheet_cost == 7
    assert result.plans[0][1].remaining_predecessors == ()
    assert result.plans[1][1].remaining_predecessors == ("deep",)
    assert requests[0][0]["mask"] == [True, False, False]
    assert requests[0][1]["mask"] == [False, False, False]
    both = checked_sheet_zero_plans(
        series,
        (RecoverySheet("sheet", "deep", 7, ("cereal", "grass")),),
        Path("checker"),
    )
    assert both.sheet_cost == 7
    assert all(not plan.remaining_predecessors for _, plan in both.plans)


def test_known_missing_and_conflicting_cells_are_not_imputed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(host, "_check_requests", lambda value, checker: None)
    series = (
        VariableSeries(
            "cereal", ("known-zero", "known-positive", "unknown"), (False, True, None)
        ),
    )
    result = checked_sheet_zero_plans(
        series, (RecoverySheet("sheet", "known-zero", 2, ("cereal",)),), Path("checker")
    )
    assert result.already_zero == (("known-zero", "cereal"),)
    with pytest.raises(ValueError, match="conflicts"):
        checked_sheet_zero_plans(
            series,
            (RecoverySheet("sheet", "known-positive", 2, ("cereal",)),),
            Path("checker"),
        )
    with pytest.raises(ValueError, match="source axes"):
        checked_sheet_zero_plans(
            series, (RecoverySheet("sheet", "missing", 2, ()),), Path("checker")
        )
    with pytest.raises(ValueError, match="unique source"):
        checked_sheet_zero_plans(
            series, (RecoverySheet("sheet", "unknown", 2, ("other",)),), Path("checker")
        )
    with pytest.raises(ValueError, match="sheet"):
        checked_sheet_zero_plans(
            series, (RecoverySheet("sheet", "unknown", True, ()),), Path("checker")
        )


def test_duplicate_source_findings_and_one_shot_inputs_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(host, "_check_requests", lambda value, checker: None)
    series = (VariableSeries("cereal", ("deep", "known"), (None, True)),)
    sheet = RecoverySheet("sheet-a", "deep", 1, ("cereal",))
    with pytest.raises(ValueError, match="unique source"):
        checked_sheet_zero_plans(
            series,
            (sheet, RecoverySheet("sheet-b", "deep", 1, ("cereal",))),
            Path("checker"),
        )
    with pytest.raises(ValueError, match="sheet"):
        checked_sheet_zero_plans(series, (sheet, sheet), Path("checker"))
    with pytest.raises(ValueError, match="retained"):
        checked_sheet_zero_plans(series, iter((sheet,)), Path("checker"))  # type: ignore[arg-type]


def test_checker_failure_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    def reject(value: object, checker: Path) -> None:
        raise ValueError("checker rejected plan")

    monkeypatch.setattr(host, "_check_requests", reject)
    series = (VariableSeries("cereal", ("deep", "known"), (None, True)),)
    with pytest.raises(ValueError, match="checker rejected"):
        checked_sheet_zero_plans(
            series, (RecoverySheet("sheet", "deep", 1, ("cereal",)),), Path("checker")
        )


def test_source_binding_uses_the_retained_inventory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.lra_validation.deepest_recovery_sheets import (
        source_sheet_zero_plans,
    )

    monkeypatch.setattr(host, "_check_requests", lambda value, checker: None)
    source = {
        "source_identity": "archive",
        "sites": [
            {
                "site_id": "s",
                "feature_sample_inventories": [
                    {
                        "variable_id": "v",
                        "rows": [
                            {"sample_id": "a", "observation": None},
                            {"sample_id": "b", "observation": {"source_value": 1}},
                        ],
                    }
                ],
            }
        ],
    }
    monkeypatch.setattr(host, "_source_readiness", lambda repository: source)
    result = source_sheet_zero_plans(
        Path("repository"),
        "s",
        ("v",),
        (RecoverySheet("sheet", "a", 3, ("v",)),),
        Path("checker"),
    )
    assert result["source_identity"] == "archive"
    assert result["sheet_cost"] == 3
    assert result["sheets"] == (RecoverySheet("sheet", "a", 3, ("v",)),)
    plans = cast(tuple[tuple[str, host.ZeroResolutionPlan], ...], result["plans"])
    assert plans[0][1].remaining_predecessors == ()
    with pytest.raises(ValueError, match="variable identity"):
        source_sheet_zero_plans(
            Path("repository"), "s", ("absent",), (), Path("checker")
        )


def test_host_checker_subprocess_receives_the_sheet_selection(tmp_path: Path) -> None:
    """Exercise the real JSON transport with a deterministic synthetic checker."""
    import sys

    checker = tmp_path / "checker"
    checker.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "payload = json.load(sys.stdin)\n"
        "if len(payload) != 1 or payload[0]['mask'] != [True, False]:\n"
        "    raise SystemExit(1)\n"
        "print('accepted')\n",
        encoding="utf-8",
    )
    checker.chmod(0o700)
    series = (VariableSeries("cereal", ("deep", "known"), (None, True)),)
    result = checked_sheet_zero_plans(
        series, (RecoverySheet("sheet", "deep", 3, ("cereal",)),), checker
    )
    assert result.plans[0][1].remaining_predecessors == ()
    with pytest.raises(ValueError, match="checker refused"):
        checked_sheet_zero_plans(series, (), checker)
