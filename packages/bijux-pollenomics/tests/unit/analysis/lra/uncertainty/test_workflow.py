"""Public child execution, global failures and complete interruption accounting."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.uncertainty import workflow
from bijux_pollenomics.analysis.lra.uncertainty.api import (
    JointLRAPlan,
    read_joint_lra_ensemble,
    run_joint_lra_ensemble,
)

from .test_contracts import fixture, requires_engine, update_base


@pytest.mark.parametrize("where", ["input", "output"])
def test_cache_cannot_mutate_source_or_output(tmp_path: Path, where: str) -> None:
    source = tmp_path / "source"
    _, p = fixture(source)
    target = tmp_path / "product"
    cache = (source if where == "input" else target) / "cache"
    with pytest.raises(LRARefusal, match="disjoint"):
        run_joint_lra_ensemble(
            JointLRAPlan.from_dict(p),
            input_root=source,
            destination=target,
            cache_directory=cache,
        )
    assert not cache.exists() and not target.exists()


@requires_engine
def test_invalid_original_configuration_not_overwritten(tmp_path: Path) -> None:
    source = tmp_path / "source"
    base, p = fixture(source)
    base["configuration"]["reveals"]["iterations"] = -1
    update_base(source, base, p)
    with pytest.raises(LRARefusal) as caught:
        run_joint_lra_ensemble(
            JointLRAPlan.from_dict(p),
            input_root=source,
            destination=tmp_path / "product",
        )
    assert caught.value.reason_code == "invalid_engine_configuration"
    assert not (tmp_path / "product").exists()


@pytest.mark.parametrize(
    "code",
    [
        "lra_extension_missing",
        "lra_output_busy",
        "lra_code_changed_during_run",
        "evidence_hash_mismatch",
    ],
)
@requires_engine
def test_infrastructure_failure_is_global(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: str
) -> None:
    source = tmp_path / "source"
    _, p = fixture(source)

    def fail(*args: Any, **kwargs: Any) -> Any:
        raise LRARefusal(code, "controlled infrastructure refusal")

    monkeypatch.setattr(workflow, "run_lra_request", fail)
    with pytest.raises(LRARefusal) as caught:
        run_joint_lra_ensemble(
            JointLRAPlan.from_dict(p),
            input_root=source,
            destination=tmp_path / "product",
        )
    assert caught.value.reason_code == code and not (tmp_path / "product").exists()


@requires_engine
def test_numerical_diagnostic_and_mass_retained(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source"
    _, p = fixture(source)

    def fail(*args: Any, **kwargs: Any) -> Any:
        raise LRARefusal(
            "no_valid_local_rings",
            "controlled numerical refusal",
            diagnostics={"finite_rings": 0},
        )

    monkeypatch.setattr(workflow, "run_lra_request", fail)
    result = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(p), input_root=source, destination=tmp_path / "product"
    )
    m = result.manifest()
    assert m["denominators"]["refused_draw_bins"] == 4 and m["status"] == "incomplete"
    assert m["rows"][0]["error"]["diagnostics"] == {"finite_rings": 0}
    assert m["summaries"]["target"]["failed_mass"] == {"numerator": 1, "denominator": 1}
    assert m["summaries"]["target"]["mean"] is None


@pytest.mark.parametrize("code", ["zero_positive_love_cover", "nonfinite_love_cover"])
@requires_engine
def test_love_cover_refusal_preserves_partial_joint_mass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: str
) -> None:
    source = tmp_path / "source"
    _, p = fixture(source)
    original = run_lra_request
    calls = 0

    def child(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise LRARefusal(code, "controlled LOVE cover refusal")
        return original(*args, **kwargs)

    monkeypatch.setattr(workflow, "run_lra_request", child)
    result = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(p), input_root=source, destination=tmp_path / "product"
    )
    manifest = read_joint_lra_ensemble(
        result.directory, expected_manifest_sha256=result.manifest_sha256
    ).manifest()
    assert manifest["denominators"]["refused_draw_bins"] == 1
    assert manifest["denominators"]["successful_draw_bins"] == 3
    assert manifest["rows"][0]["error"]["reason_code"] == code
    summary = manifest["summaries"]["target"]
    assert summary["failed_mass"] == {"numerator": 1, "denominator": 4}
    assert summary["successful_mass"] == {"numerator": 3, "denominator": 4}
    assert summary["mean"] is None and summary["population_covariance"] is None


@requires_engine
def test_interrupted_partial_staging_not_in_product(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source"
    _, p = fixture(source)

    def stop(*args: Any, **kwargs: Any) -> Any:
        path = kwargs["destination"]
        path.parent.mkdir(parents=True, exist_ok=True)
        (path.parent / "pending.txt").write_text("partial child evidence")
        raise KeyboardInterrupt

    monkeypatch.setattr(workflow, "run_lra_request", stop)
    result = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(p), input_root=source, destination=tmp_path / "product"
    )
    m = result.manifest()
    assert m["interrupted"] is True and m["denominators"]["not_run_draw_bins"] == 4
    assert not any("pending" in name for name in m["files"])
    assert len(list(tmp_path.glob(".product.joint-attempts-*/pending.txt"))) == 1


@requires_engine
def test_actual_cold_warm_coupling_and_null_sd(tmp_path: Path) -> None:
    source = tmp_path / "source"
    _, p = fixture(source)
    plan = JointLRAPlan.from_dict(p)
    cold = run_joint_lra_ensemble(
        plan,
        input_root=source,
        destination=tmp_path / "cold",
        cache_directory=tmp_path / "cache",
    )
    warm = run_joint_lra_ensemble(
        plan,
        input_root=source,
        destination=tmp_path / "warm",
        cache_directory=tmp_path / "cache",
    )
    a, b = cold.manifest(), warm.manifest()
    assert a["scientific_content_sha256"] == b["scientific_content_sha256"]
    assert a["denominators"]["successful_draw_bins"] == 4
    summary = a["summaries"]["target"]
    assert summary["mean"][0] == pytest.approx(2 / 5, abs=1e-12)
    assert summary["mean"][2] == pytest.approx(2 / 5, abs=1e-12)
    assert summary["population_covariance"][0][2] == pytest.approx(49 / 800, abs=1e-12)
    draws = {draw["draw_id"]: draw for draw in p["realizations"]}
    expected_alnus = {"d0-1": 0.75, "d0-3": 0.50, "d1-1": 0.25, "d1-3": 0.10}
    for row in a["rows"]:
        draw = draws[row["draw_id"]]
        child = json.loads((cold.directory / row["child"] / "request.json").read_text())
        assert child["taxa"] == ["Alnus", "Betula"]
        assert [x["ppe"] for x in child["parameters"]] == [
            draw["ppe_by_taxon"][taxon] for taxon in child["taxa"]
        ]
        assert child["configuration"]["reveals"]["iterations"] == 1
        assert child["configuration"]["love"]["repeats"] == 1
        evidence = {entry["evidence_id"]: entry for entry in child["evidence"]}
        for role in ("regional", "local"):
            sample = child[role]["samples"][0]
            assert sample["sample_id"] == row["selected_samples"][role][0]
            assert sample["counts"] == draw["counts_by_sample_id"][sample["sample_id"]]
            reference = evidence[sample["raw_evidence_id"]]
            modeled = json.loads(
                (cold.directory / "source" / reference["path"]).read_text()
            )
            assert modeled["draw"]["draw_id"] == row["draw_id"]
            assert modeled["detail"]["realized_counts"] == sample["counts"]
        assert [(x["role"], x["taxon"]) for x in row["coordinates"]] == [
            ("regional", "Alnus"),
            ("regional", "Betula"),
            ("local", "Alnus"),
            ("local", "Betula"),
        ]
        assert row["values"][0] == pytest.approx(
            expected_alnus[row["draw_id"]], abs=1e-12
        )
        assert row["values"][0] == pytest.approx(row["values"][2], abs=1e-12)
        numerical = cold.directory / row["child"] / "numerical"
        with np.load(
            numerical / "regional_reveals" / "monte_carlo_samples.npz"
        ) as regional:
            assert regional["cover"].shape == (1, 1, 2)
            assert regional["cover"][0, 0, 0] == pytest.approx(100 * row["values"][0])
        with np.load(numerical / "local_love" / "monte_carlo_samples.npz") as local:
            assert local["cover"].shape == (1, 1, 2)
            assert local["cover"][0, 0, 0] == pytest.approx(row["values"][2])
        sd = (
            cold.directory / row["child"] / "numerical/local_love/cover_sd.csv"
        ).read_text()
        assert ",," in sd


@pytest.mark.parametrize("kind", ["missing_engine", "source_changed", "code_changed"])
@requires_engine
def test_global_preflight_and_postflight(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    source = tmp_path / "source"
    _, p = fixture(source)

    def missing() -> Any:
        raise LRARefusal("lra_extension_missing", "controlled absence")

    def child(*args: Any, **kwargs: Any) -> Any:
        if kind == "source_changed":
            (source / "raw_snapshot.txt").write_text("changed after admission")
        raise LRARefusal("no_valid_local_rings", "numerical refusal")

    def changed(*args: Any, **kwargs: Any) -> Any:
        raise LRARefusal("lra_code_changed_during_run", "controlled byte change")

    monkeypatch.setattr(workflow, "run_lra_request", child)
    if kind == "missing_engine":
        monkeypatch.setattr(workflow, "load_engine", missing)
    if kind == "code_changed":
        monkeypatch.setattr(workflow, "verify_code_identity", changed)
    with pytest.raises(LRARefusal) as caught:
        run_joint_lra_ensemble(
            JointLRAPlan.from_dict(p),
            input_root=source,
            destination=tmp_path / "product",
        )
    assert caught.value.reason_code in {
        "lra_extension_missing",
        "joint_source_changed",
        "evidence_digest_mismatch",
        "lra_code_changed_during_run",
    }
    assert not (tmp_path / "product").exists()


@requires_engine
def test_signal_after_child_publication_retains_completed_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source"
    _, p = fixture(source)
    original = run_lra_request

    def published(*args: Any, **kwargs: Any) -> Any:
        original(*args, **kwargs)
        raise KeyboardInterrupt

    monkeypatch.setattr(workflow, "run_lra_request", published)
    result = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(p), input_root=source, destination=tmp_path / "product"
    )
    m = result.manifest()
    assert m["interrupted"] is True
    assert m["denominators"] == {
        "requested_draw_bins": 4,
        "successful_draw_bins": 1,
        "refused_draw_bins": 0,
        "not_run_draw_bins": 3,
    }
    assert m["summaries"]["target"]["mean"] is None


@pytest.mark.parametrize(
    ("changed_role", "regional_expected", "local_expected"),
    [
        ("regional", [0.75, 0.50], [0.0, 0.0]),
        ("local", [0.25, 0.10], [1.0, 1.0]),
    ],
)
@requires_engine
def test_asymmetric_modeled_counts_remain_specific_to_each_stage(
    tmp_path: Path,
    changed_role: str,
    regional_expected: list[float],
    local_expected: list[float],
) -> None:
    source = tmp_path / "source"
    _, plan = fixture(source)
    plan["realizations"] = [
        draw for draw in plan["realizations"] if draw["draw_id"] in {"d1-1", "d1-3"}
    ]
    for draw in plan["realizations"]:
        draw["mass"] = {"numerator": 1, "denominator": 2}
        draw["counts_by_sample_id"][changed_role + "1"] = [3, 1]
    result = run_joint_lra_ensemble(
        JointLRAPlan.from_dict(plan),
        input_root=source,
        destination=tmp_path / "product",
    )
    rows = result.manifest()["rows"]
    assert [row["draw_id"] for row in rows] == ["d1-1", "d1-3"]
    assert [row["status"] for row in rows] == ["success", "success"]
    assert [row["values"][0] for row in rows] == pytest.approx(regional_expected)
    assert [row["values"][2] for row in rows] == pytest.approx(local_expected)
    for row, draw in zip(rows, plan["realizations"], strict=True):
        child = json.loads(
            (result.directory / row["child"] / "request.json").read_text()
        )
        assert child["taxa"] == ["Alnus", "Betula"]
        assert [(axis["role"], axis["taxon"]) for axis in row["coordinates"]] == [
            ("regional", "Alnus"),
            ("regional", "Betula"),
            ("local", "Alnus"),
            ("local", "Betula"),
        ]
        assert [parameter["ppe"] for parameter in child["parameters"]] == [
            draw["ppe_by_taxon"][taxon] for taxon in child["taxa"]
        ]
        for role in ("regional", "local"):
            sample = child[role]["samples"][0]
            assert sample["sample_id"] == role + "1"
            assert sample["counts"] == draw["counts_by_sample_id"][role + "1"]
            evidence = next(
                item
                for item in child["evidence"]
                if item["evidence_id"] == sample["raw_evidence_id"]
            )
            modeled = json.loads(
                (result.directory / "source" / evidence["path"]).read_text()
            )
            assert modeled["draw"]["draw_id"] == row["draw_id"]
            assert modeled["detail"]["realized_counts"] == sample["counts"]


@requires_engine
def test_invalid_ready_child_is_refused_before_any_child_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.analysis.lra.uncertainty.projection import projections

    source = tmp_path / "source"
    _, plan = fixture(source)

    def corrupt(admitted: Any) -> Any:
        rows = projections(admitted)
        first = next(request for _, request, _ in rows if request is not None)
        first["configuration"]["series_seed_profile"] = "position-v1"
        return rows

    def no_child(*args: Any, **kwargs: Any) -> Any:
        pytest.fail("Invalid ready child reached numerical execution")

    monkeypatch.setattr(workflow, "projections", corrupt)
    monkeypatch.setattr(workflow, "run_lra_request", no_child)
    destination = tmp_path / "joint"
    with pytest.raises(LRARefusal) as error:
        run_joint_lra_ensemble(
            JointLRAPlan.from_dict(plan), input_root=source, destination=destination
        )
    assert error.value.reason_code == "unused_lra_configuration"
    assert not destination.exists()
