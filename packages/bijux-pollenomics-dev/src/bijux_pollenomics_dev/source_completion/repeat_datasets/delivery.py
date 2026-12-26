"""Produce a private repeat-dataset comparison from evaluated source authorities."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from hashlib import sha256
from pathlib import Path
import sys
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id
from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)
from bijux_pollenomics.evidence.source_use.materialization import InternalResult

from ..pollen_count_balance.access import capture_access
from ..pollen_count_balance.licensed_native import materialize_count_details
from ..swedish_source_use.neotoma_chronology import materialize_selected_chronology
from .access import PURPOSE
from .products import publish
from .records import unique_rows
from .sources import collect


def repeat_targets(rows: list[dict[str, Any]]) -> dict[int, tuple[int, ...]]:
    """Select every assigned-SE multi-dataset site by exact native identities."""
    datasets = unique_rows(
        [r for r in rows if r["entity_kind"] == "dataset"], "dataset_id"
    )
    samples = unique_rows(
        [r for r in rows if r["entity_kind"] == "sample"], "sample_id"
    )
    counts = Counter(
        row["site_id"] for row in datasets.values() if row["country_code"] == "SE"
    )
    selected = {
        key
        for key, row in datasets.items()
        if row["country_code"] == "SE" and counts[row["site_id"]] > 1
    }
    if not selected:
        raise ValueError("No assigned Swedish site has multiple datasets")
    targets: dict[int, list[int]] = defaultdict(list)
    for key in selected:
        prefix = "neotoma:dataset:"
        if not key.startswith(prefix):
            raise ValueError("Repeat dataset is not a native identity")
        number = positive_native_id(key.removeprefix(prefix), allow_decimal_text=True)
        if key != f"{prefix}{number}":
            raise ValueError("Repeat dataset identity is not canonical")
        targets[number] = []
    for key, row in samples.items():
        dataset = row["dataset_id"]
        if dataset not in selected:
            continue
        prefix = "neotoma:sample:"
        if not key.startswith(prefix):
            raise ValueError("Repeat sample is not a native identity")
        number = positive_native_id(key.removeprefix(prefix), allow_decimal_text=True)
        if key != f"{prefix}{number}":
            raise ValueError("Repeat sample identity is not canonical")
        targets[int(dataset.removeprefix("neotoma:dataset:"))].append(number)
    return {key: tuple(sorted(values)) for key, values in sorted(targets.items())}


def deliver(
    repository: Path,
    register: Path,
    register_sha256: str,
    authority: Path,
    capture_sha256: str,
    output: Path,
    command: list[str],
    *,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> dict[str, Any]:
    """Authorize exact source classes before creating private comparison products."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    from ..swedish_register.coverage import coverage

    root = repository.resolve(strict=True)
    raw = read_regular_file(register, max_bytes=16_000_000)
    if sha256(raw).hexdigest() != register_sha256:
        raise ValueError("Register differs from its declared identity")
    table = pq.read_table(pa.BufferReader(raw))
    coverage(table)
    targets = repeat_targets(table.to_pylist())
    evidence = read_neotoma_evidence(
        root / "data/neotoma/raw/neotoma_pollen_dataset_downloads",
        root / "data/neotoma/relational",
    )
    policy, capture = (
        authority / "neotoma-policy.html",
        authority / "current-public-dataset-comparison.json",
    )
    access = capture_access(
        evidence,
        tuple(targets),
        policy=policy,
        capture_receipt=capture,
        trusted_capture_sha256=capture_sha256,
        public_responses=authority / "public-downloads",
        purpose=PURPOSE,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    access = materialize_count_details(
        evidence,
        access,
        historical_records=authority,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    captured = dict(access.files)
    public = {
        identity: captured[path]
        for identity in targets
        if (path := authority / "public-downloads" / f"{identity}.json") in captured
    }
    populated = {key: values for key, values in targets.items() if values}
    chronology: dict[int, InternalResult] = {}
    refusals: dict[int, str] = {}
    if populated:
        chronology, refusals = materialize_selected_chronology(
            evidence,
            populated,
            policy_bytes=captured[policy],
            capture_receipt_bytes=captured[capture],
            trusted_capture_sha256=capture_sha256,
            public_responses=public,
            historical_records=authority,
            purpose=PURPOSE,
            reviewer_records=reviewer_records,
            reviewer_context=reviewer_context,
            verify_reviewer=verify_reviewer,
        )
    refusals.update(
        {key: "no_registered_samples" for key, values in targets.items() if not values}
    )
    if set(chronology) & set(refusals) or set(chronology) | set(refusals) != set(
        targets
    ):
        raise ValueError("Chronology outcomes differ from the repeat-source roster")
    product = collect(
        root, register, register_sha256, source_use=access, chronology_use=chronology
    )
    product["conditional_followups"] = {
        "core_splice": {
            "status": "unavailable_without_source_qualified_core_horizon_and_offset",
            "scope": "No real physical sequence is combined by this source review.",
        },
        "within_basin_local_results": {
            "status": "deferred_pending_qualified_local_reconstructions_and_physical_independence",
            "scope": "No local OL or cereal estimate is inferred from source overlap.",
        },
    }
    product["chronology_refusals"] = {
        str(key): value for key, value in sorted(refusals.items())
    }
    if read_regular_file(register, max_bytes=16_000_000) != raw:
        raise ValueError("Register changed during repeat review")
    evidence.assert_unchanged()
    access.assert_unchanged()
    publish(root, output, product, command)
    return {
        "datasets": len(targets),
        "samples": sum(map(len, targets.values())),
        "pairs": len(product["pairs"]),
        "chronology_refusals": len(refusals),
    }


def main(argv: list[str] | None = None) -> int:
    """Run source-qualified accounting and publish an internal evidence bundle."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repository", "register", "authority", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--capture-sha256", required=True)
    args = parser.parse_args(argv)
    result = deliver(
        args.repository,
        args.register,
        args.register_sha256,
        args.authority,
        args.capture_sha256,
        args.output,
        [
            "python",
            "-m",
            "bijux_pollenomics_dev.source_completion.repeat_datasets.delivery",
            *(sys.argv[1:] if argv is None else argv),
        ],
    )
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
