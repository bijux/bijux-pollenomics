"""Private protocol review publication and replacement controls."""

from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.counting_protocols import (
    review,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance.products import (
    csv_bytes,
)


def complete_product() -> dict[str, Any]:
    value: dict[str, Any] = {
        "source_use": {"purpose": "swedish-counting-protocol-review"},
        "counts": {"datasets": 2, "samples": 2},
        "denominator_constraints": [
            {
                "dataset_id": "neotoma:dataset:1",
                "site_id": "neotoma:site:1",
                "collection_unit_id": "neotoma:collection-unit:1",
                "country_code": "SE",
                "metadata_use_status": "permitted",
            },
            {
                "dataset_id": "neotoma:dataset:2",
                "site_id": "neotoma:site:2",
                "collection_unit_id": "neotoma:collection-unit:2",
                "country_code": "SE",
                "metadata_use_status": "unresolved",
            },
        ],
        "samples": [
            {
                "sample_id": "neotoma:sample:1",
                "dataset_id": "neotoma:dataset:1",
                "site_id": "neotoma:site:1",
                "collection_unit_id": "neotoma:collection-unit:1",
                "country_code": "SE",
                "source_use_status": "permitted",
            },
            {
                "sample_id": "neotoma:sample:2",
                "dataset_id": "neotoma:dataset:2",
                "site_id": "neotoma:site:2",
                "collection_unit_id": "neotoma:collection-unit:2",
                "country_code": "SE",
                "source_use_status": "blocked",
            },
        ],
    }
    value.update(
        source_snapshot_id="sha256:" + "a" * 64,
        register_sha256="b" * 64,
        retained_screen_sha256="c" * 64,
        source_inputs=[],
    )
    return value


def test_private_bundle_retains_receipts_and_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: "d" * 40 + "\n"
    )
    output = tmp_path / "artifacts" / "protocols"
    receipt = review.publish(tmp_path, output, complete_product(), ["source-command"])
    assert (receipt["dataset_count"], receipt["sample_count"]) == (2, 2)
    assert set(receipt["outputs_sha256"]) == {
        "dataset-protocols.csv",
        "sample-protocol-status.csv",
        "controlled-stopping-rules.csv",
        "detection.svg",
        "estimator-bias.svg",
    }
    bias = (output / "estimator-bias.svg").read_text()
    assert "Bias of naive target fraction" in bias
    assert ">0.12<" in bias
    assert not output.stat().st_mode & 0o077
    assert all(not path.stat().st_mode & 0o077 for path in output.iterdir())
    with pytest.raises(ValueError):
        review.publish(tmp_path, output, complete_product(), ["source-command"])


def test_parent_swap_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    parent = artifacts / "review"
    parent.mkdir()
    original = artifacts / "original"
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: "d" * 40 + "\n"
    )
    original_encoder = csv_bytes
    swapped = False

    def swap(rows: list[dict[str, Any]]) -> bytes:
        nonlocal swapped
        if not swapped:
            parent.rename(original)
            parent.symlink_to(outside, target_is_directory=True)
            swapped = True
        return original_encoder(rows)

    monkeypatch.setattr(review, "csv_bytes", swap)
    with pytest.raises(ValueError):
        review.publish(
            tmp_path, parent / "result", complete_product(), ["source-command"]
        )
    assert not (outside / "result").exists()
    assert not (original / "result").exists()
