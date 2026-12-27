"""Private release custody includes actual supported and unavailable reader paths."""

from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.execution import (
    ObservationBatch,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.native_reference import (
    NativeReference,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.observed_workers import (
    compute_observed_site,
    prepare_observed_jobs,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.release_products import (
    publish_release,
    read_release,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.source_preparation import (
    PreparedObservations,
)

from .test_observed_workers import ROOT, inputs


def publish(root: Path) -> tuple[Path, dict[str, Any]]:
    (root / "artifacts").mkdir()
    output = root / "artifacts/private-release"
    counts, frame = inputs()
    jobs = prepare_observed_jobs(counts, frame, ROOT)
    native = NativeReference(
        frame.source_snapshot,
        "b" * 64,
        frame.register_sha256,
        tuple(site for site, _country in frame.sites),
        frame.units,
        frame.datasets,
        frame.samples,
        (),
    )
    prepared = PreparedObservations(
        frame, native, jobs, b'{"authorities":{},"refusals":{}}', b"{}", ()
    )
    products = tuple(compute_observed_site(job) for job in jobs)
    batch = ObservationBatch(products, (), (), 0.0, 1)
    parent = output.parent.stat()
    result = publish_release(
        root,
        output,
        prepared,
        batch,
        request_rows=[
            {"request_id": str(product.site_id), "status": "synthetic_test"}
            for product in products
        ],
        completeness={"request_ids": [str(product.site_id) for product in products]},
        scenarios={"scope": "synthetic_test_only"},
        rerun_manifest={},
        runtime_rows=[{"scope": "synthetic_test", "seconds": 0}],
        command=["synthetic_test"],
        expected_parent=(parent.st_dev, parent.st_ino),
    )
    return output, result


def test_reader_opens_supported_and_unavailable_actual_private_records(
    tmp_path: Path,
) -> None:
    output, result = publish(tmp_path)
    assert result["scientific_admission"] is False
    assert result["second_source_edition_compared"] is False
    readback = read_release(output, trusted_manifest_sha256=result["manifest_sha256"])
    assert readback["request_rows"] == 2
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
