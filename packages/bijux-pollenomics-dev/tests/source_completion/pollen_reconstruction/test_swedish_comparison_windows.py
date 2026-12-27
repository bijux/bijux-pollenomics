"""Reject malformed age identities before conditional scenario reconciliation."""

from typing import cast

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
