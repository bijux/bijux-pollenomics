"""Publish a private laboratory-evidence and source-model sensitivity review."""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from ...pollen_count_balance.products import csv_bytes
from ...pollen_reconstruction.observed_profiles import (
    chronology_access,
    endpoints,
    historical_policy,
)
from ...swedish_recent_ages.delivery import publish_bundle
from ...swedish_source_use.purposes import LABORATORY_EVIDENCE
from . import controls, inventory, sensitivity

_MAX_INPUT = 128 * 1024 * 1024


def _json(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()


def _validate_source_owners(root: Path) -> None:
    """Bind the executing scientific owners to the selected checkout."""
    prefix = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion"
    )
    modules = (
        (
            chronology_access,
            "pollen_reconstruction/observed_profiles/chronology_access.py",
        ),
        (endpoints, "pollen_reconstruction/observed_profiles/endpoints.py"),
        (
            historical_policy,
            "pollen_reconstruction/observed_profiles/historical_policy.py",
        ),
        (controls, "neotoma/cereal_laboratory/controls.py"),
        (inventory, "neotoma/cereal_laboratory/inventory.py"),
        (sensitivity, "neotoma/cereal_laboratory/sensitivity.py"),
    )
    if any(
        Path(str(module.__file__)).resolve() != (prefix / name).resolve()
        for module, name in modules
    ):
        raise ValueError(
            "Imported laboratory source owner differs from selected checkout"
        )
    if (
        Path(__file__).resolve()
        != (prefix / "neotoma/cereal_laboratory/publication.py").resolve()
    ):
        raise ValueError("Imported laboratory publisher differs from selected checkout")
    if inventory.classify_occurrences is not historical_policy.classify_occurrences:
        raise ValueError("Historical lookup callable differs from its source owner")


def _source_unchanged(
    counts: dict[str, Any],
    raw: Path,
    relational: Path,
    register: Path,
    screen: Path,
    lookup: Path,
    lookup_bytes: bytes,
) -> None:
    evidence = read_neotoma_evidence(raw, relational)
    if (
        evidence.input_records() != counts["source_inputs"]
        or evidence.manifest()["source_snapshot_id"] != counts["source_snapshot_id"]
    ):
        raise ValueError("Native source changed during laboratory review")
    evidence.assert_unchanged()
    for path, expected in (
        (register, counts["register_sha256"]),
        (screen, counts["retained_screen_sha256"]),
    ):
        if (
            sha256(read_regular_file(path, max_bytes=_MAX_INPUT)).hexdigest()
            != expected
        ):
            raise ValueError(
                "Registered source or screen changed during laboratory review"
            )
    if read_regular_file(lookup, max_bytes=_MAX_INPUT) != lookup_bytes:
        raise ValueError("Historical lookup changed during laboratory review")
    for name, expected in counts["source_use"]["authority_input_sha256"].items():
        path = Path(name)
        if (
            path.is_symlink()
            or sha256(read_regular_file(path, max_bytes=_MAX_INPUT)).hexdigest()
            != expected
        ):
            raise ValueError("Source-use authority changed during laboratory review")


def _synthetic_control() -> dict[str, Any]:
    owner = {
        "source_scope": "synthetic_control",
        "dataset_id": "synthetic-dataset",
        "site_id": "synthetic-site",
        "collection_unit_id": "synthetic-unit",
        "chronology_id": "synthetic-chronology",
    }
    first = {
        **owner,
        "sample_id": "before",
        "analyst": "analyst-a",
        "documented_vocabulary": "broad_cereal_and_separate_rye",
        "coarse_cereal": 1,
        "separate_rye": 1,
    }
    second = {
        **owner,
        "sample_id": "after",
        "analyst": "analyst-b",
        "documented_vocabulary": "broad_cereal_only",
        "coarse_cereal": 1,
        "separate_rye": None,
    }
    return controls.synthetic_protocol_transition(first, second)


def _table(rows: list[dict[str, Any]], empty_fields: tuple[str, ...]) -> bytes:
    if rows:
        return csv_bytes(rows)
    return (",".join(sorted(empty_fields)) + "\n").encode()


def deliver(
    repository: Path,
    output: Path,
    raw: Path,
    relational: Path,
    register: Path,
    register_sha256: str,
    screen: Path,
    authority: Path,
    receipt_sha256: str,
    lookup: Path,
    lookup_sha256: str,
) -> dict[str, Any]:
    """Reassess source permissions and publish a confined non-overwriting bundle."""
    root = repository.resolve(strict=True)
    revision = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
        text=True,
    ):
        raise ValueError("Selected checkout has uncommitted tracked changes")
    _validate_source_owners(root)
    counts, ages = chronology_access.collect_profile_inputs(
        raw,
        relational,
        register,
        register_sha256,
        screen,
        policy=authority / "neotoma-policy.html",
        capture_receipt=authority / "current-public-dataset-comparison.json",
        trusted_capture_sha256=receipt_sha256,
        public_responses=authority / "public-downloads",
        historical_records=authority,
        purpose=LABORATORY_EVIDENCE,
    )
    targets, lookup_bytes = historical_policy.read_policy(
        lookup, lookup_sha256, counts["source_snapshot_id"]
    )
    source_inventory = inventory.build_inventory(counts, targets)
    observed = endpoints.review_endpoints(
        counts,
        historical_policy.classify_occurrences(counts, targets),
        ages["ages"],
        ages["refusals"],
    )
    decisions = sensitivity.endpoint_sensitivity(source_inventory, observed)
    synthetic = _synthetic_control()
    peers = {
        "dataset-evidence.csv": _table(
            source_inventory["datasets"], ("dataset_id", "metadata_use_status")
        ),
        "sample-evidence.csv": _table(
            source_inventory["samples"], ("sample_id", "dataset_id", "analyst_status")
        ),
        "single-grain-source-leads.csv": _table(
            source_inventory["single_grain_source_leads"],
            ("sample_id", "observation_id", "dataset_id"),
        ),
        "endpoint-identification-sensitivity.csv": _table(
            decisions["witnesses"],
            (
                "site_id",
                "dataset_id",
                "chronology_id",
                "sample_id",
                "observation_id",
                "window",
            ),
        ),
        "single-grain-endpoint-dispositions.csv": _table(
            decisions["lead_dispositions"],
            ("dataset_id", "sample_id", "observation_id", "endpoint_disposition"),
        ),
        "synthetic-protocol-control.json": _json(synthetic),
    }
    note = (
        "# Private cereal laboratory evidence review\n\n"
        f"The registered source frame contains {counts['counts']['datasets']} datasets, {counts['counts']['samples']} samples and {counts['counts']['observations']} observation rows. "
        f"Count-use refusals: {len(counts['source_use']['blocked'])}; chronology-use refusals: {len(ages['refusals'])}.\n\n"
        f"{len(source_inventory['single_grain_source_leads'])} historical-lookup source rows report one grain; these are rows, not independent samples or validated cereal identifications. "
        f"The conditional source-model review identifies {len(decisions['witnesses'])} endpoint cases where one such record is the sole reported direct positive source row. Withholding a disputed identification removes that record from the stated source witness; it does not establish ecological absence, misidentification or cultivation.\n\n"
        "Source analyst labels are not laboratory or batch identities. Unreviewed dataset notes remain source text. Identification criteria, reference material, lab/batch, blanks, images, slides, repeat readings and preservation remain unestablished in the assessed projection except explicitly identified source-reported preparation. No confusion rate is estimated.\n\n"
        "The synthetic control keeps the coarse cereal count unchanged when the recorded vocabulary and analyst change; an unreported rye channel stays unknown. This is a model control, not evidence of a historical protocol change. Source chronology windows remain conditional and no model is selected.\n\n"
        "This bundle is private. Consult the per-source authorities and attribution requirements in the manifest before downstream use; public release and sharing require their own review.\n"
    ).encode()
    peers["README.md"] = note
    manifest = {
        "schema_version": "swedish-cereal-laboratory-review.v1",
        "source_revision": revision,
        "source_snapshot_id": counts["source_snapshot_id"],
        "source_inputs": counts["source_inputs"],
        "register_sha256": counts["register_sha256"],
        "screen_sha256": counts["retained_screen_sha256"],
        "historical_lookup_sha256": sha256(lookup_bytes).hexdigest(),
        "count_source_use": counts["source_use"],
        "chronology_source_use": {
            key: value for key, value in ages.items() if key != "ages"
        },
        "counts": counts["counts"],
        "source_profile_counts": observed["counts"],
        "model_profile_refusals": observed["model_profile_refusals"],
        "analyst_status_counts": dict(
            sorted(
                Counter(
                    row["analyst_status"] for row in source_inventory["samples"]
                ).items()
            )
        ),
        "single_grain_source_rows": len(source_inventory["single_grain_source_leads"]),
        "single_grain_samples": len(
            {row["sample_id"] for row in source_inventory["single_grain_source_leads"]}
        ),
        "single_record_endpoint_cases": len(decisions["witnesses"]),
        "single_grain_endpoint_dispositions": dict(
            sorted(
                Counter(
                    row["endpoint_disposition"]
                    for row in decisions["lead_dispositions"]
                ).items()
            )
        ),
        "scope": "private_source_qualified_conditional_no_scientific_or_public_release_admission",
        "outputs_sha256": {
            name: sha256(body).hexdigest() for name, body in peers.items()
        },
    }
    peers["manifest.json"] = _json(manifest)
    _source_unchanged(counts, raw, relational, register, screen, lookup, lookup_bytes)
    if subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip() != revision or subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
        text=True,
    ):
        raise ValueError("Selected producer changed during laboratory review")
    publish_bundle(root, output, peers)
    return manifest


def main() -> None:
    """Run the private source-qualified laboratory review."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "output",
        "raw",
        "relational",
        "register",
        "screen",
        "authority",
        "lookup",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("register-sha256", "receipt-sha256", "lookup-sha256"):
        parser.add_argument(f"--{name}", required=True)
    args = parser.parse_args()
    deliver(
        args.repository,
        args.output,
        args.raw,
        args.relational,
        args.register,
        args.register_sha256,
        args.screen,
        args.authority,
        args.receipt_sha256,
        args.lookup,
        args.lookup_sha256,
    )


if __name__ == "__main__":
    main()
