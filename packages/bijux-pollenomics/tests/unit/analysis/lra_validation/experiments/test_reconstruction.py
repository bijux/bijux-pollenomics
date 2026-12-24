"""Regional ancestry and source-domain failures precede numerical submission."""

from pathlib import Path
from copy import deepcopy
import csv
from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.lra_validation import (
    ValidationRefusal,
    grouped_leave_one_out,
)
from bijux_pollenomics.analysis.lra_validation.experiments.configuration import (
    ExperimentSpec,
)
from bijux_pollenomics.analysis.lra_validation.experiments.reconstruction import (
    extract_reconstruction,
    reconstruct_fold,
)
from bijux_pollenomics.analysis.lra.api import LRABatchItem, run_lra_request
from bijux_pollenomics.analysis.lra_validation.experiments.inputs import make_request

from .test_inputs import fixture_inputs


def test_real_ordered_and_legacy_products_preserve_selected_ring(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inputs = tmp_path / "inputs"
    spec = ExperimentSpec(fixture_inputs(inputs))
    fold = grouped_leave_one_out([site.record for site in spec.sites])[0]
    training = [
        site for site in spec.sites if site.record.record_id in fold.train_record_ids
    ]
    legacy = make_request(spec, training[0], training[1], fold, inputs)
    selected_mean = legacy["rings"][1]["mean_m"]
    ordered = deepcopy(legacy)
    ordered["configuration"]["love"]["ring_identity_profile"] = "ordered-ring-id-v1"
    first = run_lra_request(legacy, input_root=inputs, destination=tmp_path / "legacy")
    second = run_lra_request(
        ordered, input_root=inputs, destination=tmp_path / "ordered"
    )
    legacy_composition, legacy_regional, legacy_identity = extract_reconstruction(
        first, legacy, spec
    )
    ordered_composition, ordered_regional, ordered_identity = extract_reconstruction(
        second, ordered, spec
    )
    assert ordered_composition == legacy_composition
    assert ordered_regional == legacy_regional
    false_identity = replace(second, scientific_content_sha256="0" * 64)
    _, _, identity = extract_reconstruction(false_identity, ordered, spec)
    assert identity["scientific_content_sha256"] == second.scientific_content_sha256
    reordered = json.loads(json.dumps(ordered, sort_keys=True))
    assert extract_reconstruction(second, reordered, spec)[0] == ordered_composition
    assert (
        ordered_identity["source_radius_label_m"]
        == legacy_identity["source_radius_label_m"]
        == selected_mean
    )
    assert (
        ordered_identity["local_support_radius_m"]
        == legacy_identity["local_support_radius_m"]
        == 1000
    )

    different_parameter = deepcopy(ordered)
    different_parameter["parameters"][0]["ppe"] += 1
    with pytest.raises(ValidationRefusal) as mismatch:
        extract_reconstruction(second, different_parameter, spec)
    assert mismatch.value.reason_code == "reconstruction_request_mismatch"
    different_count = deepcopy(ordered)
    different_count["local"]["samples"][0]["counts"][0] += 1
    different_chronology = deepcopy(ordered)
    different_chronology["local"]["samples"][0]["chronology_evidence_id"] = "other"
    for changed in (different_count, different_chronology):
        with pytest.raises(ValidationRefusal) as mismatch:
            extract_reconstruction(second, changed, spec)
        assert mismatch.value.reason_code == "reconstruction_request_mismatch"

    altered = deepcopy(ordered)
    altered["rings"][0]["inner_m"] += 1
    with pytest.raises(ValidationRefusal) as error:
        extract_reconstruction(second, altered, spec)
    assert error.value.reason_code == "reconstruction_request_mismatch"

    # This controlled duplicate-display case is not admitted by the host's
    # strict interior-ring geometry contract; exercise extractor identity alone.
    geometry = second.directory / "numerical/local_love/aux_ring_geometry.csv"
    with geometry.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        rows = list(reader)
    assert fields is not None
    rows[0]["mean_m"] = rows[1]["mean_m"]
    with geometry.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    duplicate = deepcopy(ordered)
    duplicate["rings"][0]["mean_m"] = duplicate["rings"][1]["mean_m"]
    monkeypatch.setattr(
        "bijux_pollenomics.analysis.lra_validation.experiments.reconstruction.read_lra_product",
        lambda *args, **kwargs: SimpleNamespace(
            product=second,
            manifest=lambda: {
                "scientific_identity": {},
                "request_sha256": LRABatchItem("controlled", duplicate).request_sha256,
            },
        ),
    )
    duplicate_composition, _, _ = extract_reconstruction(second, duplicate, spec)
    assert duplicate_composition == ordered_composition
    rows[0]["ring_id"], rows[1]["ring_id"] = rows[1]["ring_id"], rows[0]["ring_id"]
    with geometry.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValidationRefusal) as error:
        extract_reconstruction(second, duplicate, spec)
    assert error.value.reason_code == "reconstruction_radius_mismatch"


def test_withheld_priority_cannot_become_regional_anchor(tmp_path: Path) -> None:
    payload = fixture_inputs(tmp_path)
    payload["regional_priority"] = ["p01"]
    spec = ExperimentSpec(payload)
    folds = grouped_leave_one_out([site.record for site in spec.sites])
    fold = next(fold for fold in folds if "p01" in fold.test_record_ids)
    groups = {
        record: other.test_group_ids[0]
        for other in folds
        for record in other.test_record_ids
    }
    with pytest.raises(ValidationRefusal) as error:
        reconstruct_fold(
            spec,
            fold,
            groups,
            input_root=tmp_path,
            cache_root=tmp_path / "cache",
            report_root=tmp_path / "batch",
            workers=1,
        )
    assert error.value.reason_code == "missing_regional_anchor"
    assert not (tmp_path / "batch").exists()


def test_alias_group_observations_need_explicit_selection(tmp_path: Path) -> None:
    payload = fixture_inputs(tmp_path, 5)
    payload["sites"][0]["identity_keys"] = ["same-physical-core"]
    payload["sites"][1]["identity_keys"] = ["same-physical-core"]
    spec = ExperimentSpec(payload)
    folds = grouped_leave_one_out([site.record for site in spec.sites])
    fold = next(fold for fold in folds if "p05" in fold.test_record_ids)
    groups = {
        record: other.test_group_ids[0]
        for other in folds
        for record in other.test_record_ids
    }
    with pytest.raises(ValidationRefusal) as error:
        reconstruct_fold(
            spec,
            fold,
            groups,
            input_root=tmp_path,
            cache_root=tmp_path / "cache",
            report_root=tmp_path / "batch",
            workers=1,
        )
    assert error.value.reason_code == "unsupported_multi_record_group"
