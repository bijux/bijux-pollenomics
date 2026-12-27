"""Reject malformed age identities before conditional scenario reconciliation."""

import hashlib
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_parameter_transfer.comparison import (
    baseline_rows,
    compare_cases,
)


def _case(lower: object, upper: object) -> dict[str, object]:
    return {
        "core": "controlled_core",
        "scenario": "controlled_panel",
        "parameter_taxa": ["controlled_taxon"],
        "results": [
            {
                "transport_profile": "metadata_radius_wind_3",
                "younger_cal_bp": lower,
                "older_cal_bp_exclusive": upper,
                "conditional_cover": [1.0],
                "panel_NISP_sum": 10,
                "retained_reported_pollen_mass_fraction": 1.0,
            }
        ],
    }


@pytest.mark.parametrize(
    "lower,upper",
    [
        (False, 100),
        (0, True),
        (float("nan"), 100),
        (0, float("inf")),
        (float("-inf"), 100),
        (350, 100),
        (100, 100),
        ("0", 100),
        (None, 100),
    ],
)
def test_invalid_window_refuses_before_reconciliation(
    lower: object, upper: object
) -> None:
    with pytest.raises(ValueError, match="window boundaries"):
        compare_cases(_case(lower, upper), _case(0, 100))


@pytest.mark.parametrize("lower,upper", [(0, 100), (0.0, 100.0), (-100, 0)])
def test_ordered_finite_signed_window_retains_exact_identity(
    lower: float, upper: float
) -> None:
    assert list(baseline_rows(_case(lower, upper))) == [(lower, upper)]
    assert (
        len(
            cast(
                list[object],
                compare_cases(_case(lower, upper), _case(lower, upper))["windows"],
            )
        )
        == 1
    )


def test_integer_and_float_equal_windows_remain_duplicate_identities() -> None:
    case = _case(0, 100)
    rows = cast(list[object], case["results"])
    rows.extend(cast(list[object], _case(0.0, 100.0)["results"]))
    with pytest.raises(ValueError, match="Duplicate baseline age window"):
        baseline_rows(case)


@pytest.mark.parametrize("edge", [False, True, "0", None, float("nan"), float("inf")])
def test_protocol_ingress_refuses_invalid_edge_before_float_conversion(
    edge: object,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_static_basin.reconstruction import (
        validate_protocol,
    )

    protocol = {
        "age_window_edges_cal_bp": [edge, 100],
        "profiles": [
            {
                "id": "metadata_radius_wind_3",
                "radius_multiplier": 1,
                "wind_speed_m_s": 3,
            }
        ],
        "historical_reproduction": False,
        "full_31_taxon_claim": False,
    }
    with pytest.raises(ValueError, match="calendar BP windows"):
        validate_protocol(protocol)


def test_retained_conditional_comparisons_reproduce_without_model_reexecution() -> None:
    """Recompare saved conditional panels, independently of malformed controls."""
    root = Path(__file__).resolve().parents[5]
    path = (
        root
        / "docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios/report.json"
    )
    raw = path.read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "580fc3271b85a3c67eb325db4bd4a57ce96d614b81d225c9dc62da5d880d2dcc"
    )
    retained = json.loads(raw)
    cases: dict[tuple[str, str], dict[str, Any]] = {}
    for case in retained["cases"]:
        rows = []
        for row in case["results"]:
            baseline = next(
                profile
                for profile in row["numerical_profiles"]
                if profile["transport_profile"] == "metadata_radius_wind_3"
            )
            rows.append(
                {
                    **{k: v for k, v in row.items() if k != "numerical_profiles"},
                    **baseline,
                }
            )
        cases[case["core"], case["scenario"]] = {**case, "results": rows}
    windows = 0
    for saved in retained["adjacent_profile_comparisons"]:
        actual = compare_cases(
            cases[saved["core"], saved["left"]],
            cases[saved["core"], saved["right"]],
        )
        assert actual == saved
        windows += len(cast(list[object], actual["windows"]))
    assert len(cases) == 16
    assert len(retained["adjacent_profile_comparisons"]) == 8
    assert windows == 158
    assert path.read_bytes() == raw
