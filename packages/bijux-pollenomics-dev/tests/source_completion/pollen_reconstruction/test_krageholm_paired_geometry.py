"""Source custody is required before a conditional geometry comparison."""

from __future__ import annotations

from dataclasses import replace
import hashlib
import importlib.util
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    krageholm_covariance_reference,
)
from bijux_pollenomics_lra import api

ROOT = Path(__file__).resolve().parents[5]


def producer() -> ModuleType:
    path = (
        ROOT
        / "reports/science/krageholm-static-geometry-sensitivity/paired_covariance.py"
    )
    spec = importlib.util.spec_from_file_location("krageholm_paired_geometry", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "corruption",
    ["digest", "size", "missing", "parent", "absolute", "symlink", "root_symlink"],
)
def test_source_mutation_refuses_before_evaluation(
    tmp_path: Path, corruption: str
) -> None:
    module = producer()
    root = tmp_path / "source"
    root.mkdir()
    source = root / "sample.json"
    source.write_bytes(b"retained source")
    custody = {
        "sample.json": {
            "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "bytes": source.stat().st_size,
        }
    }
    module.verify_sources(root, custody)
    if corruption == "digest":
        source.write_bytes(b"changed source!")
    elif corruption == "size":
        custody["sample.json"]["bytes"] = 1
    elif corruption == "missing":
        source.unlink()
    elif corruption == "parent":
        custody = {"../sample.json": custody["sample.json"]}
    elif corruption == "absolute":
        custody = {str(source): custody["sample.json"]}
    elif corruption == "symlink":
        source.unlink()
        other = tmp_path / "other.json"
        other.write_bytes(b"retained source")
        source.symlink_to(other)
    else:
        alias = tmp_path / "alias"
        alias.symlink_to(root, target_is_directory=True)
        root = alias
    with pytest.raises(ValueError):
        module.verify_sources(root, custody)


def test_numerical_qualification_keeps_full_archival_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = producer()
    source = tmp_path / "source"
    source.mkdir()
    output = tmp_path / "output"
    checked: list[set[str]] = []

    def refuse(path: Path, custody: dict[str, object]) -> None:
        assert path == source
        checked.append(set(custody))
        raise ValueError("Source custody missing")

    monkeypatch.setattr(module, "verify_sources", refuse)
    with pytest.raises(ValueError, match="custody missing"):
        module.qualify(source, output)
    with pytest.raises(ValueError, match="custody missing"):
        module.prepare_numerical_inputs(source)
    assert checked[1] == set(module.NUMERICAL_INPUTS)
    assert checked[0] - checked[1] == {
        "comparison/independent-audit.json",
        "native/private-source-support.json",
        "terminal.json",
    }
    assert not output.exists()


@pytest.mark.parametrize(
    "defect", ["contrast", "count_jacobian", "cross_window_ppe", "matrix_axis"]
)
def test_reference_detects_numeric_and_signed_axis_changes(defect: str) -> None:
    axis = ("Betula", "Poaceae")
    ppe = np.array([5.106, 1.0])
    covariance = np.diag([0.303**2, 0.0])
    cases = []
    for window, counts in enumerate(([900, 12], [1100, 29])):
        support = api.CountSupport(
            16622, 23013, 13366, window * 100, window * 100 + 100, str(window) * 64
        )
        for geometry, factor in enumerate(([0.19, 0.125], [0.20, 0.13])):
            cases.append(
                api.ConditionalResultInput(
                    f"window{window}/geometry{geometry}",
                    support,
                    axis,
                    np.array(counts),
                    np.array(factor),
                    np.array([True, True]),
                )
            )
    requests = tuple(cases)
    joint = api.joint_fixed_site_covariance(
        requests,
        parameter_ids=axis,
        ppe=ppe,
        ppe_covariance=covariance,
        assume_disjoint_window_count_independence=True,
        assume_distinct_unit_count_independence=False,
    )
    contrast = np.zeros((4, 8))
    contrast[:2, :2], contrast[:2, 2:4] = -np.eye(2), np.eye(2)
    contrast[2:, 4:6], contrast[2:, 6:] = -np.eye(2), np.eye(2)
    receipt = krageholm_covariance_reference.verify_source_arithmetic(
        requests, ppe, covariance, joint, contrast
    )
    assert receipt["joint_count_jacobian"]["cells"] == 32
    assert receipt["joint_ppe"]["cells"] == 64
    assert joint.ppe_covariance[0, 4] > 0
    assert joint.counting_covariance[0, 4] == 0
    if defect == "contrast":
        contrast[0] *= -1
    elif defect == "count_jacobian":
        gradient = joint.count_jacobian.copy()
        gradient[0, 0], gradient[0, 1] = gradient[0, 1], gradient[0, 0]
        joint = replace(joint, count_jacobian=gradient)
    elif defect == "matrix_axis":
        joint = replace(joint, ppe_covariance=joint.ppe_covariance[:-1, :-1])
    else:
        ppe_covariance = joint.ppe_covariance.copy()
        ppe_covariance[0, 4] = ppe_covariance[4, 0] = 0
        joint = replace(joint, ppe_covariance=ppe_covariance)
    message = {
        "contrast": "signed contrast order",
        "count_jacobian": "count Jacobian differs",
        "cross_window_ppe": "ppe differs",
        "matrix_axis": "dimensions differ",
    }[defect]
    with pytest.raises(ValueError, match=message):
        krageholm_covariance_reference.verify_source_arithmetic(
            requests, ppe, covariance, joint, contrast
        )
