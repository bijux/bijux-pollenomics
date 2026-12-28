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
