"""Source admission precedes numerical or outcome access."""

from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.uncertainty.admission import admit, revalidate
from bijux_pollenomics.analysis.lra.uncertainty.contracts import JointLRAPlan

from ..inputs.test_point_age_request import point_request
from .test_contracts import fixture, update_base


@pytest.mark.parametrize("value", [None, True, "1", 0, -1, 1.5, 10**400])
def test_max_ring_is_bounded_before_engine(tmp_path: Path, value: object) -> None:
    base, p = fixture(tmp_path)
    if value is None:
        del base["configuration"]["love"]["max_ring"]
    else:
        base["configuration"]["love"]["max_ring"] = value
    update_base(tmp_path, base, p)
    with pytest.raises(LRARefusal):
        admit(JointLRAPlan.from_dict(p), tmp_path)


@pytest.mark.parametrize(
    "kind",
    ["calibrated", "outside", "gap", "denominator", "missing_sample", "changed_source"],
)
def test_source_support_and_inventory(tmp_path: Path, kind: str) -> None:
    base, p = fixture(tmp_path)
    if kind == "calibrated":
        for role in ("regional", "local"):
            for s in base[role]["samples"]:
                s["age_type"] = "calibrated_bp"
    elif kind == "gap":
        base["regional"]["samples"][0]["age_support_bp"] = [[50, 60], [140, 150]]
    if kind in ("calibrated", "gap"):
        update_base(tmp_path, base, p)
    for row in p["realizations"]:
        if kind == "outside":
            row["ages_by_sample_id"]["regional1"] = 49
        elif kind == "gap":
            row["ages_by_sample_id"]["regional1"] = 100
        elif kind == "denominator":
            row["counts_by_sample_id"]["regional1"] = [1, 4]
        elif kind == "missing_sample":
            del row["counts_by_sample_id"]["regional1"]
    if kind == "changed_source":
        (tmp_path / "raw_snapshot.txt").write_text("changed")
    with pytest.raises(LRARefusal):
        admit(JointLRAPlan.from_dict(p), tmp_path)


def test_reread_detects_late_evidence_change(tmp_path: Path) -> None:
    _, p = fixture(tmp_path)
    a = admit(JointLRAPlan.from_dict(p), tmp_path)
    (tmp_path / "law.txt").write_text("late")
    with pytest.raises(LRARefusal, match="law.txt"):
        revalidate(a, tmp_path)


def test_point_age_product_cannot_enter_joint_uncertainty(tmp_path: Path) -> None:
    _, plan = fixture(tmp_path)
    base = point_request(tmp_path)
    update_base(tmp_path, base, plan)
    with pytest.raises(LRARefusal, match="paired/series"):
        admit(JointLRAPlan.from_dict(plan), tmp_path)


@pytest.mark.parametrize(
    ("override", "value"),
    [
        ({"joint_ppe_draws": [[8, 1]]}, "joint_ppe_draws"),
        (
            {"regional_pollen_contract": "fixed-total-counts-v1"},
            "regional_pollen_contract",
        ),
        ({"local_pollen_contract": "fixed-total-counts-v1"}, "local_pollen_contract"),
        (
            {
                "regional_pollen_draws": [[[3, 1]]],
                "regional_pollen_contract": "fixed-total-counts-v1",
            },
            "regional_pollen_draws",
        ),
        (
            {
                "local_pollen_draws": [[3, 1]],
                "local_pollen_contract": "fixed-total-counts-v1",
            },
            "local_pollen_draws",
        ),
    ],
)
def test_joint_realization_refuses_inherited_draws_before_execution(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    override: dict[str, Any],
    value: str,
) -> None:
    from bijux_pollenomics.analysis.lra.uncertainty import workflow

    source = tmp_path / "source"
    base, plan = fixture(source)
    base["operation"] = "lra"
    for role in ("regional", "local"):
        base[role]["samples"] = base[role]["samples"][:1]
    for draw in plan["realizations"]:
        for field in ("ages_by_sample_id", "counts_by_sample_id"):
            draw[field] = {
                key: value for key, value in draw[field].items() if key.endswith("1")
            }
    base["configuration"].update(override)
    update_base(source, base, plan)

    def no_engine(*args: object, **kwargs: object) -> None:
        pytest.fail("The conflicting request reached engine selection")

    monkeypatch.setattr(workflow, "_selected_engine", no_engine)
    destination = tmp_path / "product"
    with pytest.raises(LRARefusal) as caught:
        workflow.run_joint_lra_ensemble(
            JointLRAPlan.from_dict(plan), input_root=source, destination=destination
        )
    assert caught.value.reason_code == "joint_conflicting_supplied_draws"
    assert value in str(caught.value)
    assert not destination.exists()
    assert not list(tmp_path.glob(".product.joint-*"))


@pytest.mark.parametrize(
    "seed_profile", ["position-v1", "coordinate-rational-sha256-v1"]
)
def test_series_seed_profile_is_consumed_before_validating_each_ready_child(
    tmp_path: Path, seed_profile: str
) -> None:
    from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
    from bijux_pollenomics.analysis.lra.execution.adapter import (
        validate_engine_configuration,
    )
    from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
    from bijux_pollenomics.analysis.lra.uncertainty.projection import projections
    from bijux_pollenomics_lra import api as engine_api

    source = tmp_path / "source"
    base, payload = fixture(source)
    base["configuration"]["series_seed_profile"] = seed_profile
    update_base(source, base, payload)
    admitted = admit(JointLRAPlan.from_dict(payload), source)
    assert admitted.base()["configuration"]["series_seed_profile"] == seed_profile
    generated_root = tmp_path / "generated"
    generated_root.mkdir()
    for name, data in admitted.files:
        path = generated_root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    binding = EngineBinding(
        "bijux-pollenomics-lra", "0", "python-numpy-scipy", engine_api
    )
    rows = projections(admitted)
    ready = [
        (row, request, files) for row, request, files in rows if request is not None
    ]
    assert ready
    for row, request, files in ready:
        assert row["status"] == "ready" and request is not None
        assert "series_seed_profile" not in request["configuration"]
        for name, data in files.items():
            path = generated_root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        validate_engine_configuration(
            binding, validate_request(request, input_root=generated_root)
        )
