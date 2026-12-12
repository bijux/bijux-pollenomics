"""Source admission keeps pooled support and explicit design authority distinct."""

from importlib import import_module
import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal

from .support import fixture, store


def admit(root, plan, workspace):
    api = import_module("bijux_pollenomics.analysis.lra.source_cases.admission")
    from bijux_pollenomics.analysis.lra.source_cases.contracts import SourceCasePlan

    return api.admit_source_cases(
        SourceCasePlan.from_dict(plan), input_root=root, workspace=workspace
    )


def test_design_mass_does_not_supply_native_pollen_denominator(tmp_path: Path):
    root = tmp_path / "inputs"
    _, plan = fixture(root)
    with admit(root, plan, tmp_path / "private") as accepted:
        assert accepted.masses == {"comparison": "3/4", "nominal": "1/4"}
        assert all(
            row["native_full_pollen_N"] is None
            and row["excluded_native_pollen_N"] is None
            for row in accepted.coverage
        )
        assert {row["record_kind"] for row in accepted.coverage} == {
            "pooled_source_bin"
        }
        assert (
            accepted.requests["nominal"].payload()["regional"]["samples"][0][
                "sample_id"
            ]
            == "pooled-regional-bin"
        )


@pytest.mark.parametrize("damage", ["counts", "stationarity", "law", "alias", "bytes"])
def test_admission_refuses_source_or_support_changes(tmp_path: Path, damage: str):
    root = tmp_path / "inputs"
    _, plan = fixture(root)
    case = plan["cases"][0]
    if damage in {"counts", "stationarity"}:
        request = json.loads((root / case["request_ref"]["path"]).read_bytes())
        if damage == "counts":
            request["local"]["samples"][0]["counts"] = [71, 29]
        else:
            request["temporal_matching"]["bins"][0]["younger_bp"] = 5401
        case["request_ref"] = store(root, case["request_ref"]["path"], request)
    elif damage == "law":
        law = json.loads((root / "law.json").read_bytes())
        law["masses"][0]["numerator"] = 2
        plan["design"]["law_ref"] = store(root, "law.json", law)
    elif damage == "alias":
        original = root / "base.json"
        original.rename(root / "hidden.json")
        original.symlink_to("hidden.json")
    else:
        (root / "base.json").write_bytes(b"changed")
    with (
        pytest.raises((LRARefusal, ValueError)),
        admit(root, plan, tmp_path / "private"),
    ):
        pass


def test_source_replacement_is_detected_after_admission(tmp_path: Path):
    root = tmp_path / "inputs"
    _, plan = fixture(root)
    with (
        pytest.raises((LRARefusal, ValueError)),
        admit(root, plan, tmp_path / "private") as accepted,
    ):
        (root / "base.json").write_bytes(b"changed")
        accepted.check()


@pytest.mark.parametrize("budget", [8, 31])
def test_covariance_bound_covers_both_full_joint_estimands(tmp_path: Path, budget: int):
    root = tmp_path / "inputs"
    request, plan = fixture(root)
    dimension = len(request["taxa"]) * (
        1 + request["configuration"]["love"]["max_ring"]
    )
    assert 2 * dimension * dimension == 32
    plan["limits"]["max_covariance_cells"] = budget
    with pytest.raises(LRARefusal), admit(root, plan, tmp_path / "private"):
        pass


@pytest.mark.parametrize("target", ["base", "case"])
@pytest.mark.parametrize(
    ("override", "key"),
    [
        ({"joint_ppe_draws": [[8, 1]]}, "joint_ppe_draws"),
        (
            {
                "regional_pollen_draws": [[[15, 85]]],
                "regional_pollen_contract": "fixed-total-counts-v1",
            },
            "regional_pollen_draws",
        ),
        (
            {
                "local_pollen_draws": [[15, 85]],
                "local_pollen_contract": "fixed-total-counts-v1",
            },
            "local_pollen_draws",
        ),
        (
            {"regional_pollen_contract": "fixed-total-counts-v1"},
            "regional_pollen_contract",
        ),
        ({"local_pollen_contract": "fixed-total-counts-v1"}, "local_pollen_contract"),
    ],
)
def test_fixed_source_cases_refuse_inherited_draw_configuration(
    tmp_path: Path, target: str, override: dict[str, object], key: str
) -> None:
    root = tmp_path / "inputs"
    _, plan = fixture(root)
    if target == "base":
        base = json.loads((root / "base.json").read_bytes())
        base["configuration"].update(override)
        envelope = json.loads((root / "envelope.json").read_bytes())
        envelope["base_request_ref"] = store(root, "base.json", base)
        plan["envelope_ref"] = store(root, "envelope.json", envelope)
    else:
        case = plan["cases"][0]
        request = json.loads((root / case["request_ref"]["path"]).read_bytes())
        request["configuration"].update(override)
        case["request_ref"] = store(root, case["request_ref"]["path"], request)
    with (
        pytest.raises(LRARefusal, match=key) as caught,
        admit(root, plan, tmp_path / "private"),
    ):
        pytest.fail("fixed source case accepted competing draw configuration")
    assert caught.value.reason_code == "invalid_source_cases"


def test_case_missing_configuration_retains_fixed_support_refusal(
    tmp_path: Path,
) -> None:
    root = tmp_path / "inputs"
    _, plan = fixture(root)
    case = plan["cases"][0]
    request = json.loads((root / case["request_ref"]["path"]).read_bytes())
    del request["configuration"]
    case["request_ref"] = store(root, case["request_ref"]["path"], request)
    with (
        pytest.raises(LRARefusal, match="fixed support and configuration") as caught,
        admit(root, plan, tmp_path / "private"),
    ):
        pytest.fail("case without configuration was accepted")
    assert caught.value.reason_code == "invalid_source_cases"
