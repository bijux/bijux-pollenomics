"""Private release custody includes actual supported and unavailable reader paths."""

from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.completeness.shards import (
    declared_shards,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.assessments import (
    assess_requests,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.execution import (
    ObservationBatch,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.observed_workers import (
    compute_observed_site,
    prepare_observed_jobs,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.planning import (
    native_expected_requests,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.product_requests import (
    native_product_reference,
    receiver_preflight,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.receiver_inventory import (
    load_receiver_inventory,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.release_products import (
    publish_release,
    read_release,
    work_plan_bytes,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.scenarios import (
    chronology_scenarios,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.source_preparation import (
    PreparedObservations,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    decode_neotoma_source,
    native_json_text,
)

from .test_observed_workers import ROOT, inputs
from .test_product_requests import frame as prepared_frame

pa = pytest.importorskip("pyarrow")
pq = pytest.importorskip("pyarrow.parquet")


def publish(
    root: Path, *, interrupted: bool = False, receiver_archive: Path | None = None
) -> tuple[Path, dict[str, Any]]:
    (root / "artifacts").mkdir(exist_ok=True)
    output = root / "artifacts/private-release"
    counts, frame = inputs()
    jobs = prepare_observed_jobs(counts, frame, ROOT)
    prepared = replace(
        prepared_frame(),
        jobs=jobs,
        authority_bytes=b'{"permitted":{"neotoma:dataset:100":{},"neotoma:dataset:200":{}},"scope":"synthetic_contract_test_only"}',
    )
    products = tuple(compute_observed_site(job) for job in jobs)
    batch = ObservationBatch(
        products[:1] if interrupted else products,
        (),
        (2,) if interrupted else (),
        0.0,
        1,
    )
    scenarios = chronology_scenarios(prepared)
    inventory = (
        None
        if receiver_archive is None
        else load_receiver_inventory(root, receiver_archive)
    )
    rows, completeness = assess_requests(
        prepared,
        scenarios,
        batch,
        geometry=receiver_preflight(prepared.frame, inventory),
    )
    declared = declared_shards(
        (
            *native_expected_requests(prepared.native),
            *native_product_reference(prepared),
        ),
        shard_count=96,
    )
    # The canonical partition contains an idle worker with its own receipt.
    assert any(not row.request_ids for row in declared)
    receipts = declared
    completeness["expected_shards"] = [asdict(receipt) for receipt in receipts]
    parent = output.parent.stat()
    result = publish_release(
        root,
        output,
        prepared,
        batch,
        request_rows=rows,
        completeness=completeness,
        scenarios=scenarios,
        rerun_manifest={"returned_shards": [asdict(receipt) for receipt in receipts]},
        runtime_rows=[{"scope": "synthetic_test", "seconds": 0}],
        command=["synthetic_test"],
        expected_parent=(parent.st_dev, parent.st_ino),
        complete=not interrupted,
        receiver_inventory=inventory,
    )
    return output, result


def test_reader_opens_supported_and_unavailable_actual_private_records(
    tmp_path: Path,
) -> None:
    output, result = publish(tmp_path)
    assert result["scientific_admission"] is False
    assert result["second_source_edition_compared"] is False
    readback = read_release(output, trusted_manifest_sha256=result["manifest_sha256"])
    assert readback["request_rows"] == 2 * 25 * 3 + 2 + 4 * 25 * 2 * 3
    assert readback["shard_receipts_verified"] is True
    assert (
        readback["site_records"][0]["depth_panel_status"]
        == "source_labelled_observations"
    )
    assert readback["site_records"][1]["depth_panel_status"].startswith("unavailable")
    assert all(not path.stat().st_mode & 0o077 for path in output.rglob("*"))
    assert (
        sha256((output / "manifest.json").read_bytes()).hexdigest()
        == result["manifest_sha256"]
    )


def test_changed_peer_refuses_clean_release_readback(tmp_path: Path) -> None:
    output, result = publish(tmp_path)
    (output / "sites/1/native-depth.svg").write_bytes(b"changed")
    with pytest.raises(ValueError, match="peer bytes changed"):
        read_release(output, trusted_manifest_sha256=result["manifest_sha256"])


def test_source_preparation_parent_swap_cannot_redirect_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def swap(_self: PreparedObservations) -> None:
        (tmp_path / "artifacts").rename(tmp_path / "retained-parent")
        (tmp_path / "artifacts").mkdir()
        (tmp_path / "artifacts/user-sentinel").write_text("preserve")

    monkeypatch.setattr(PreparedObservations, "assert_unchanged", swap)
    with pytest.raises(ValueError, match="parent changed"):
        publish(tmp_path)
    assert (tmp_path / "artifacts/user-sentinel").read_text() == "preserve"
    assert not (tmp_path / "artifacts/private-release").exists()


@pytest.mark.parametrize(
    "mutation", ["method", "site", "outcome", "publication", "rights"]
)
def test_resealed_bad_producer_rows_fail_semantic_reader_validation(
    tmp_path: Path, mutation: str
) -> None:
    output, _result = publish(tmp_path)
    table = pq.read_table(pa.BufferReader((output / "work-plan.parquet").read_bytes()))
    rows = table.to_pylist()
    row = next(row for row in rows if row["method"] == "native_depth_observations")
    if mutation == "method":
        row["method"] = "local_love"
    elif mutation == "site":
        row["entity_id"] = "neotoma:site:999"
    elif mutation == "outcome":
        row["execution"] = "technical_failure"
    elif mutation == "publication":
        row["publication"] = "public"
    else:
        row.update(
            eligibility="rights_withheld",
            execution="not_attempted",
            publication="private",
        )
    provenance = {
        key.decode(): value.decode() for key, value in table.schema.metadata.items()
    }
    changed = work_plan_bytes(rows, provenance)
    (output / "work-plan.parquet").write_bytes(changed)
    manifest = decode_neotoma_source((output / "manifest.json").read_bytes())
    manifest["product_sha256"]["work-plan.parquet"] = sha256(changed).hexdigest()
    resealed = native_json_text(manifest).encode()
    (output / "manifest.json").write_bytes(resealed)
    # This models a bad producer before issuance; post-issuance tampering also
    # fails the original externally retained manifest digest.
    with pytest.raises(
        ValueError, match="identity|conservation|authority|Rights-withheld"
    ):
        read_release(output, trusted_manifest_sha256=sha256(resealed).hexdigest())


def test_incomplete_attempt_cannot_be_opened_as_a_completed_release(
    tmp_path: Path,
) -> None:
    output, result = publish(tmp_path, interrupted=True)
    with pytest.raises(ValueError, match="Incomplete national attempt"):
        read_release(output, trusted_manifest_sha256=result["manifest_sha256"])
    partial = read_release(
        output,
        trusted_manifest_sha256=result["manifest_sha256"],
        require_complete=False,
    )
    assert partial["execution_complete"] is False
    assert partial["not_attempted_sites"] == [2]
    assert partial["declared_site_count"] == 2
    assert len(partial["site_records"]) == 1


def test_resealed_missing_empty_shard_is_not_hidden_by_unchanged_flat_keys(
    tmp_path: Path,
) -> None:
    output, _result = publish(tmp_path)
    manifest = decode_neotoma_source((output / "manifest.json").read_bytes())
    empty = next(
        name
        for name in manifest["product_sha256"]
        if name.startswith("shards/")
        and not decode_neotoma_source((output / name).read_bytes())["request_ids"]
    )
    (output / empty).unlink()
    del manifest["product_sha256"][empty]
    resealed = native_json_text(manifest).encode()
    (output / "manifest.json").write_bytes(resealed)
    with pytest.raises(ValueError, match="shard file population"):
        read_release(output, trusted_manifest_sha256=sha256(resealed).hexdigest())


@pytest.mark.parametrize(
    "mutation",
    [
        "product_pending",
        "product_failed",
        "duplicate_declared",
        "duplicate_pending",
        "boolean_pending",
        "false_complete",
        "missing_product",
        "extra_owner",
    ],
)
def test_resealed_site_dispositions_cannot_contradict_products_or_plan(
    tmp_path: Path, mutation: str
) -> None:
    output, _result = publish(tmp_path, interrupted=mutation == "duplicate_pending")
    manifest = decode_neotoma_source((output / "manifest.json").read_bytes())
    if mutation == "product_pending":
        manifest["not_attempted_sites"] = [1]
    elif mutation == "product_failed":
        manifest["failed_sites"] = [1]
    elif mutation == "duplicate_declared":
        manifest["declared_native_sites"].append(1)
    elif mutation == "duplicate_pending":
        manifest["not_attempted_sites"] = [2, 2]
    elif mutation == "boolean_pending":
        manifest["not_attempted_sites"] = [True]
    elif mutation == "false_complete":
        manifest["execution_complete"] = False
    elif mutation == "missing_product":
        del manifest["site_products"]["2"]
        manifest["not_attempted_sites"] = [2]
        manifest["execution_complete"] = False
    else:
        manifest["site_owners"]["999"] = "e" * 64
    resealed = native_json_text(manifest).encode()
    (output / "manifest.json").write_bytes(resealed)
    with pytest.raises(
        ValueError, match="site dispositions|completion posture|populations"
    ):
        read_release(
            output,
            trusted_manifest_sha256=sha256(resealed).hexdigest(),
            require_complete=False,
        )


@pytest.mark.parametrize(
    "mutation", ["empty", "co_omission", "plan_digest", "partition"]
)
def test_resealed_shards_are_reconstructed_from_actual_plan_keys(
    tmp_path: Path, mutation: str
) -> None:
    output, _result = publish(tmp_path)
    manifest = decode_neotoma_source((output / "manifest.json").read_bytes())
    completeness = decode_neotoma_source((output / "completeness.json").read_bytes())
    declarations = completeness["expected_shards"]
    if mutation == "empty":
        completeness["expected_shards"] = []
        for name in tuple(manifest["product_sha256"]):
            if name.startswith("shards/"):
                (output / name).unlink()
                del manifest["product_sha256"][name]
        (output / "shards").rmdir()
    else:
        index = next(i for i, row in enumerate(declarations) if row["request_ids"])
        if mutation == "co_omission":
            declarations[index]["request_ids"].pop()
        elif mutation == "plan_digest":
            declarations[index]["plan_sha256"] = "e" * 64
        else:
            other = (index + 1) % len(declarations)
            declarations[other]["request_ids"].append(
                declarations[index]["request_ids"].pop()
            )
            name = f"shards/shard-{other}.json"
            content = native_json_text(declarations[other]).encode()
            (output / name).write_bytes(content)
            manifest["product_sha256"][name] = sha256(content).hexdigest()
        name = f"shards/shard-{index}.json"
        content = native_json_text(declarations[index]).encode()
        (output / name).write_bytes(content)
        manifest["product_sha256"][name] = sha256(content).hexdigest()
    content = native_json_text(completeness).encode()
    (output / "completeness.json").write_bytes(content)
    manifest["product_sha256"]["completeness.json"] = sha256(content).hexdigest()
    resealed = native_json_text(manifest).encode()
    (output / "manifest.json").write_bytes(resealed)
    with pytest.raises(ValueError, match="shard declaration"):
        read_release(output, trusted_manifest_sha256=sha256(resealed).hexdigest())
