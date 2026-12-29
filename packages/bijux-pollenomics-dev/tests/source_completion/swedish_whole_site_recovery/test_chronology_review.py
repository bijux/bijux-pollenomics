"""Exercise coherent chronology alternatives and independently verified private peers."""

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, cast
from unittest.mock import Mock

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_review import (
    publication,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_review import (
    source as source_module,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_review.decisions import (
    build_review,
    compatible_models,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_review.source import (
    ReviewInputs,
    SourceReview,
)


@pytest.fixture
def authorized_case(tmp_path: Path) -> tuple[ReviewInputs, SourceReview]:
    """Use a constructed authority projection to test decision and product consumers."""
    dataset, site, unit = (
        "neotoma:dataset:19909",
        "neotoma:site:1",
        "neotoma:collection-unit:2",
    )
    ids = tuple(f"neotoma:sample:{i}" for i in (101, 102, 103))
    ages = ((99, 100), (80, 125), (200, 250))
    rows = tuple(
        {
            "dataset_id": dataset,
            "site_id": site,
            "collection_unit_id": unit,
            "sample_id": sample,
            "country_code": "SE",
            "screen_status": "necessary_candidate",
        }
        for sample in ids
    )
    model_prefix = "neotoma:chronology:2:"

    def claim(sample: str, model: int, age: int, scale: str) -> dict[str, Any]:
        return {
            "chronology_id": model_prefix + str(model),
            "chronology_claim_id": f"{sample}:claim:{model}",
            "source_payload": {"age": age, "agetype": scale},
        }

    bound = {
        dataset: {
            "status": "permitted",
            "reason": None,
            "chronologies": {
                "present": True,
                "value": [
                    {
                        "chronology": {
                            "chronologyid": model,
                            "chroncontrols": [],
                            "chronology": {"isdefault": model == 1},
                        }
                    }
                    for model in (1, 2, 3, 4)
                ],
            },
            "samples": {
                sample: {
                    "ages_present": True,
                    "ages_null": False,
                    "claims": [
                        claim(sample, 2, b, "Calibrated radiocarbon years BP"),
                        claim(sample, 1, a, "Calendar years BP"),
                        claim(sample, 3, a, "Radiocarbon years BP"),
                    ],
                }
                for sample, (a, b) in zip(ids, ages, strict=True)
            },
            "sample_support": {"101": {"depth": {"present": True, "value": 4}}},
            "collection_date": {"present": False, "value": None},
            "authority": {"purpose": "swedish-chronology-review"},
        }
    }
    return (
        ReviewInputs(
            tmp_path, tmp_path, tmp_path, "a" * 64, tmp_path, tmp_path, "b" * 64
        ),
        SourceReview(
            rows,
            bound,
            {"source_snapshot_id": "constructed-fixture"},
            cast(NeotomaEvidence, Mock(spec=NeotomaEvidence)),
            (),
            (),
        ),
    )


def test_coherent_calibrated_choices_cross_the_exact_100_bp_edge(
    authorized_case: tuple[ReviewInputs, SourceReview],
) -> None:
    _, source = authorized_case
    reviewed = build_review(source)
    (dataset,) = reviewed["datasets"]
    first, second, raw, missing = dataset["models"]
    assert first["endpoints"] == {
        "younger": ["neotoma:sample:101", "neotoma:sample:102"],
        "older": ["neotoma:sample:103"],
    }
    assert second["endpoints"] == {
        "younger": [],
        "older": ["neotoma:sample:101", "neotoma:sample:102", "neotoma:sample:103"],
    }
    assert first["native_model_default_flag"] is True
    assert first["selection"] == second["selection"] == "unresolved"
    assert dataset["collection_unit_default_reference"] == "outside_current_authority"
    assert raw["conditional_window_sample_count"] == 0
    assert {row["status"] for row in raw["memberships"]} == {"uncalibrated_radiocarbon"}
    assert missing["status"] == "source_model_without_sample_claims"
    assert dataset["common_support"]["common_endpoint_sample_ids"] == {
        "younger": [],
        "older": ["neotoma:sample:103"],
    }
    witness = dataset["common_support"]["mixed_model_witness"]
    assert witness["unattainable_mixed_assignment"] == {
        "neotoma:sample:101": 0,
        "neotoma:sample:102": 1,
    }
    assert (
        compatible_models(dataset["models"], witness["unattainable_mixed_assignment"])
        == ()
    )
    for support in witness["whole_model_assignments"]:
        assert compatible_models(dataset["models"], support["sample_windows"]) == (
            support["chronology_id"],
        )
    assert reviewed["counts"]["historical_alternative_cases"] == 3
    assert reviewed["counts"]["historical_changed_slots"] == 2


def test_order_and_ambiguous_source_rows(
    authorized_case: tuple[ReviewInputs, SourceReview],
) -> None:
    _, source = authorized_case
    bound = deepcopy(source.chronologies)
    owner = bound["neotoma:dataset:19909"]
    owner["chronologies"]["value"].reverse()
    for record in owner["samples"].values():
        record["claims"].reverse()
    reordered = replace(
        source, samples=tuple(reversed(source.samples)), chronologies=bound
    )
    assert build_review(reordered) == build_review(source)
    duplicated = dict(owner["samples"]["neotoma:sample:101"]["claims"][-1])
    duplicated["chronology_claim_id"] = "new-occurrence"
    owner["samples"]["neotoma:sample:101"]["claims"].append(duplicated)
    actual = build_review(reordered)["datasets"][0]
    assert actual["models"][1]["status"] == "ambiguous_whole_model"
    assert actual["models"][1]["conditional_window_sample_count"] is None


def test_default_flags_do_not_change_whole_model_support(
    authorized_case: tuple[ReviewInputs, SourceReview],
) -> None:
    _, source = authorized_case
    before = build_review(source)
    changed = deepcopy(source.chronologies)
    models = changed["neotoma:dataset:19909"]["chronologies"]["value"]
    for item in models:
        item["chronology"]["chronology"]["isdefault"] = not item["chronology"][
            "chronology"
        ]["isdefault"]
    after = build_review(replace(source, chronologies=changed))
    assert before["switches"] == after["switches"]
    assert (
        before["datasets"][0]["common_support"]
        == after["datasets"][0]["common_support"]
    )


def test_registered_dataset_refusal_and_owner_mismatch(
    authorized_case: tuple[ReviewInputs, SourceReview],
) -> None:
    _, source = authorized_case
    extra = dict(source.samples[0])
    extra.update(
        dataset_id="neotoma:dataset:555",
        sample_id="neotoma:sample:555",
        source_owner_disposition="quarantined",
        current_lra_admission_status="excluded",
    )
    outcomes = deepcopy(source.chronologies)
    outcomes[extra["dataset_id"]] = {"status": "refused", "reason": "unavailable"}
    expanded = replace(source, samples=(*source.samples, extra), chronologies=outcomes)
    result = build_review(expanded)
    refusal = next(
        row for row in result["datasets"] if row["dataset_id"] == extra["dataset_id"]
    )
    assert refusal["source_refusal"] == "unavailable"
    assert refusal["source_owner_disposition"] == "quarantined"
    assert refusal["models"] == []
    assert result["counts"]["decision_samples"] == 4
    assert (
        build_review(replace(expanded, samples=tuple(reversed(expanded.samples))))
        == result
    )
    leak = deepcopy(outcomes)
    leak[extra["dataset_id"]]["samples"] = {"withheld": 1}
    with pytest.raises(ValueError, match="must not expose"):
        build_review(replace(expanded, chronologies=leak))
    conflicting = dict(extra, sample_id="neotoma:sample:556", site_id="neotoma:site:2")
    with pytest.raises(ValueError, match="inconsistent registered owners"):
        build_review(replace(expanded, samples=(*expanded.samples, conflicting)))
    changed = deepcopy(source.chronologies)
    owner = changed["neotoma:dataset:19909"]["samples"]
    owner["neotoma:sample:999"] = owner.pop("neotoma:sample:101")
    with pytest.raises(ValueError, match="source sample roster differs"):
        build_review(replace(source, chronologies=changed))


def test_register_frame_accounts_for_unassigned_and_empty_dataset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    sample = {
        "entity_kind": "sample",
        "sample_id": "neotoma:sample:1",
        "dataset_id": "neotoma:dataset:1",
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:1",
        "country_code": "SE",
        "screen_status": "necessary_candidate",
        "source_owner_disposition": "accepted",
        "current_lra_admission_status": "requires_reassessment",
    }
    site = {"entity_kind": "site", "site_id": "neotoma:site:1", "country_code": "SE"}
    unit = {
        "entity_kind": "collection_unit",
        "collection_unit_id": "neotoma:collection-unit:1",
        "site_id": "neotoma:site:1",
        "country_code": "SE",
    }
    dataset = {
        "entity_kind": "dataset",
        "dataset_id": "neotoma:dataset:1",
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:1",
        "country_code": "SE",
        "source_owner_disposition": "accepted",
    }
    empty = {**dataset, "dataset_id": "neotoma:dataset:2"}
    rows = [sample, site, unit, dataset, empty]
    table = Mock()
    table.to_pylist.return_value = rows
    monkeypatch.setattr(pq, "read_table", Mock(return_value=table))
    monkeypatch.setattr(
        source_module,
        "coverage",
        Mock(
            return_value={
                "provenance": {},
                "countries": {"SE": {"sample": 1}, "UNASSIGNED": {"sample": 1}},
                "totals": {"sample": 2},
            }
        ),
    )
    monkeypatch.setattr(source_module, "require_register_sources", Mock())
    screen = {"sample_decisions": [sample]}
    monkeypatch.setattr(
        source_module, "decode_neotoma_source", Mock(return_value=screen)
    )
    evidence = Mock()
    evidence.rows.return_value = [Mock(payload=Mock(return_value=sample))]
    retained, frame = source_module._registered_samples(b"", b"", evidence)
    assert [row["sample_id"] for row in retained] == [sample["sample_id"]]
    assert frame["register_countries"]["UNASSIGNED"]["sample"] == 1
    assert frame["datasets_without_samples"][0]["dataset_id"] == empty["dataset_id"]
    assert frame["datasets_without_samples"][0]["outcome"] == "no_registered_samples"
    rows.reverse()
    assert source_module._registered_samples(b"", b"", evidence) == (retained, frame)
    screen["sample_decisions"] = [{**sample, "sample_id": "neotoma:sample:2"}]
    with pytest.raises(ValueError, match="screen does not cover"):
        source_module._registered_samples(b"", b"", evidence)


@pytest.mark.parametrize(
    "peer", ["endpoint-support.json", "source-support.json", "manifest.json"]
)
def test_resealed_owner_support_or_source_still_refuses(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    authorized_case: tuple[ReviewInputs, SourceReview],
    peer: str,
) -> None:
    pytest.importorskip("pyarrow")
    inputs, source = authorized_case
    capture = Mock(return_value=source)
    monkeypatch.setattr(publication, "capture_review", capture)
    parent = tmp_path / "artifacts"
    parent.mkdir()
    output = parent / "decision-review"
    digest = publication.publish(tmp_path, output, inputs)
    publication.verify(output, digest, inputs)
    assert capture.call_count == 2
    file = output / peer
    payload = json.loads(file.read_bytes())
    manifest_path = output / "manifest.json"
    if peer == "endpoint-support.json":
        payload["datasets"][0]["collection_unit_id"] = "neotoma:collection-unit:999"
    elif peer == "source-support.json":
        payload["neotoma:dataset:19909"]["sample_support"]["101"]["depth"]["value"] = (
            999
        )
    else:
        payload["source"]["source_snapshot_id"] = "different-source"
    data = json.dumps(payload, sort_keys=True).encode()
    file.write_bytes(data)
    if peer != "manifest.json":
        manifest = json.loads(manifest_path.read_bytes())
        manifest["product_sha256"][peer] = sha256(data).hexdigest()
        manifest_path.write_bytes(json.dumps(manifest, sort_keys=True).encode())
    resealed = sha256(manifest_path.read_bytes()).hexdigest()
    with pytest.raises(
        ValueError, match="differs from independently authorized source"
    ):
        publication.verify(output, resealed, inputs)
