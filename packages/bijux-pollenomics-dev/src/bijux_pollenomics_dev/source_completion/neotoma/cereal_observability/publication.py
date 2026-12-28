"""Freshly qualify and publish private literal source-reporting observability."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from ....ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...pollen_count_balance import source
from ...swedish_recent_ages.delivery import publish_bundle
from ...swedish_source_use.purposes import CEREAL_OBSERVABILITY
from . import (
    bundle,
    correspondence,
    effort,
    inventory,
    original,
    persistence,
    products,
    projection,
    recovery,
    reporting,
    summaries,
    windows,
)


@dataclass(frozen=True)
class SourcePaths:
    """Explicit captured sources; paths themselves confer no access or use."""

    raw: Path
    relational: Path
    register: Path
    register_sha256: str
    screen: Path
    authority: Path
    capture_sha256: str
    vocabulary: Path
    original_table: Path
    original_metadata: Path
    original_metadata_sha256: str


def _revision(root: Path) -> str:
    if subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
        text=True,
    ):
        raise ValueError("Reporting producer has uncommitted tracked changes")
    return subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()


def _owner_files(root: Path) -> dict[str, str]:
    """Pin selected executing owners, without claiming whole-runtime attestation."""
    modules = (
        bundle,
        correspondence,
        effort,
        inventory,
        original,
        persistence,
        products,
        projection,
        recovery,
        reporting,
        summaries,
        windows,
        source,
    )
    prefix = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion"
    )
    result = {}
    for module in modules:
        path = Path(str(module.__file__)).resolve(strict=True)
        if not path.is_relative_to(prefix) or path.is_symlink():
            raise ValueError(
                "Executing reporting owner differs from the selected checkout"
            )
        result[path.relative_to(root).as_posix()] = sha256(
            read_regular_file(path, max_bytes=8 * 1024 * 1024)
        ).hexdigest()
    this = Path(__file__).resolve(strict=True)
    if this != prefix / "neotoma/cereal_observability/publication.py":
        raise ValueError("Executing publisher differs from the selected checkout")
    result[this.relative_to(root).as_posix()] = sha256(
        read_regular_file(this, max_bytes=8 * 1024 * 1024)
    ).hexdigest()
    return result


def deliver(
    repository: Path,
    output: Path,
    inputs: SourcePaths,
    *,
    review_context: dict[str, str],
    command: list[str],
) -> dict[str, Any]:
    """Obtain actual fresh source results before writing an absent private bundle.

    Counts, selected metadata, original source review and conditional age uses
    have independent assessments. Historical captures remain unchanged. Only
    named local noncommercial original-table review is supported here.
    """
    root = repository.resolve(strict=True)
    target = output if output.is_absolute() else root / output
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    require_absent_artifact_output(root, target)
    cache = root / "artifacts/cereal-observability-plot-cache"
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    if cache.is_symlink():
        raise ValueError("Plot cache must be an ordinary owned artifacts directory")
    os.environ["XDG_CACHE_HOME"] = str(cache)
    revision = _revision(root)
    owners = _owner_files(root)
    counts = source.collect(
        inputs.raw,
        inputs.relational,
        inputs.register,
        inputs.register_sha256,
        inputs.screen,
        policy=inputs.authority / "neotoma-policy.html",
        capture_receipt=inputs.authority / "current-public-dataset-comparison.json",
        trusted_capture_sha256=inputs.capture_sha256,
        public_responses=inputs.authority / "public-downloads",
        historical_records=inputs.authority,
        purpose=CEREAL_OBSERVABILITY,
    )
    concepts, vocabulary_bytes = inventory.read_review_vocabulary(
        inputs.vocabulary, counts["source_snapshot_id"]
    )
    granted = (
        all(
            row["source_use_status"] == "permitted"
            for row in counts["samples"]
            if row["dataset_id"] == windows.DATASET
        )
        and windows.DATASET in counts["source_use"]["metadata_authorities"]
    )
    captured_original = None
    if granted:
        captured_original = original.capture_original_reporting(
            inputs.original_table,
            inputs.original_metadata,
            inputs.original_metadata_sha256,
            context=review_context,
        )
        original_review = correspondence.compare_original_cereal(
            captured_original, counts
        )
        original_review.update(
            plan=asdict(captured_original.result.plan),
            authorities=[asdict(row) for row in captured_original.result.authorities],
        )
    else:
        original_review = {
            "status": "unavailable_independent_source_correspondence",
            "reason": "native_count_or_selected_metadata_use_refused",
            "rows": [],
        }
    access = windows.capture_reporting_windows(
        counts,
        inputs.raw,
        inputs.relational,
        policy=inputs.authority / "neotoma-policy.html",
        capture_receipt=inputs.authority / "current-public-dataset-comparison.json",
        trusted_capture_sha256=inputs.capture_sha256,
        public_responses=inputs.authority / "public-downloads",
    )
    classified = inventory.build_inventory(
        counts,
        concepts,
        original_rows=original_review["rows"],
        window_review=access.review,
        expected_review_rows=2183
        if counts["counts"]["blocked_datasets"] == 0
        else None,
    )
    metadata = {
        "repository_revision": revision,
        "command": command,
        "source_snapshot_id": counts["source_snapshot_id"],
        "register_sha256": counts["register_sha256"],
        "selected_executing_owner_sha256": owners,
        "owner_scope": "selected owned file bytes, not Python authentication, complete helper closure or whole-process attestation",
        "units": {
            "reporting": "sample-by-native-concept query slots; values retain literal source units",
            "windows": "conditional source point calBP; model alternatives retained",
            "effort": "synthetic independent trials only; original effort unavailable",
        },
        "support": {
            "registered_samples": len(counts["samples"]),
            "query_concepts": len(concepts),
            "source_observations": counts["counts"]["observations"],
        },
        "rights": "private source-specific use; original table CC-BY-NC-3.0 attribution and named local noncommercial review; no public raw export, blanket age, coordinate or scientific grant",
        "scope": "98 Sweden-assigned plus3unassigned sites in the pinned101-site registered-source frame; not an all-Sweden census or complete cereal-positive taxonomy",
    }
    review = {
        "counts": {
            key: value
            for key, value in counts.items()
            if key not in {"samples", "observations"}
        },
        "windows": access.review,
        "original": original_review,
    }

    def assert_unchanged() -> None:
        access.assert_unchanged()
        if captured_original is not None:
            captured_original.assert_unchanged()
        if _revision(root) != revision or _owner_files(root) != owners:
            raise ValueError("Executing reporting source changed during publication")
        for path, expected in (
            (inputs.register, counts["register_sha256"]),
            (inputs.screen, counts["retained_screen_sha256"]),
            *[
                (Path(name), digest)
                for name, digest in counts["source_use"][
                    "authority_input_sha256"
                ].items()
            ],
        ):
            if (
                sha256(read_regular_file(path, max_bytes=128 * 1024 * 1024)).hexdigest()
                != expected
            ):
                raise ValueError("Source or authority changed during publication")
        if (
            read_regular_file(inputs.vocabulary, max_bytes=8 * 1024 * 1024)
            != vocabulary_bytes
        ):
            raise ValueError("Historical query roster changed during publication")

    assert_unchanged()
    peers = bundle.encode_bundle(classified, review, metadata)
    assert_unchanged()
    publish_bundle(root, output, peers)
    assert_unchanged()
    manifest_sha256 = sha256(peers["manifest.json"]).hexdigest()
    readback = bundle.read_bundle(target, manifest_sha256)
    return {
        "repository_revision": revision,
        "manifest_sha256": manifest_sha256,
        "samples": len(classified["samples"]),
        "query_slots": len(classified["rows"]),
        "review_audit": classified["review_audit"],
        "native_status_counts": classified["native_status_counts"],
        "reporting_status_counts": classified["reporting_status_counts"],
        "recovery": readback["recovery"],
        "scope": metadata["scope"],
    }


def main() -> None:
    """Create a fresh private bundle with explicit local noncommercial review."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "output",
        "raw",
        "relational",
        "register",
        "screen",
        "authority",
        "vocabulary",
        "original-table",
        "original-metadata",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("register-sha256", "capture-sha256", "original-metadata-sha256"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument(
        "--local-noncommercial-review", action="store_true", required=True
    )
    args = parser.parse_args()
    import sys

    inputs = SourcePaths(
        **{name: getattr(args, name) for name in SourcePaths.__dataclass_fields__}
    )
    result = deliver(
        args.repository,
        args.output,
        inputs,
        review_context=dict(original.CONDITIONS),
        command=[sys.executable, "-m", __package__ + ".publication", *sys.argv[1:]],
    )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
