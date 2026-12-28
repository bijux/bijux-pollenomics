"""Publish a private, source-qualified Swedish occurrence audit."""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import inspect
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.source_completion.swedish_register import model
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership import (
    check,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.check import (
    expected_occurrences,
    verify_register,
)

from . import (
    aliases,
    authorized_frame,
    country_boundary,
    policy_time,
    public_scopes,
    query_scope,
    reader,
    source_frame,
    source_transaction,
)


def _sha(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def _runtime_sources(root: Path) -> dict[str, bytes]:
    """Bind selected executing producer and source-qualification files to checkout."""
    prefix = Path(
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_register"
    )
    modules = [(Path(model.__file__), prefix / "model.py")]
    for module in (
        check,
        aliases,
        authorized_frame,
        country_boundary,
        policy_time,
        public_scopes,
        query_scope,
        source_frame,
        source_transaction,
        reader,
    ):
        filename = module.__file__
        if filename is None:
            raise ValueError("Source owner has no file")
        modules.append(
            (
                Path(filename),
                prefix / "occurrence_ownership" / Path(filename).name,
            )
        )
    modules.append((Path(__file__), prefix / "occurrence_ownership/audit.py"))
    if (
        expected_occurrences is not check.expected_occurrences
        or verify_register is not check.verify_register
        or inspect.getmodule(expected_occurrences) is not check
        or inspect.getmodule(verify_register) is not check
    ):
        raise ValueError("Imported checker callable owner differs")
    result = {}
    for loaded, relative in modules:
        expected = root / relative
        if loaded.resolve(strict=True) != expected.resolve(strict=True):
            raise ValueError("Loaded source owner differs from selected checkout")
        result[str(relative)] = read_regular_file(expected, max_bytes=4 * 1024 * 1024)
    return result


def audit(
    configuration: Path,
    configuration_sha256: str,
    *,
    reviewer_records: Sequence[DecisionRecord] = (),
    verify_reviewer: DecisionVerifier | None = None,
    alias_hypotheses: Mapping[str, tuple[str, str | None]] | None = None,
) -> tuple[dict[str, Any], source_transaction.SourceTransaction]:
    """Capture source decisions afresh and reconcile the actual metadata producer.

    Caller-supplied alias groups are conditional hypotheses, not physical identity
    findings. No supplied reviewer record is not proof that no denial exists.
    """
    records = tuple(deepcopy(reviewer_records))
    transaction = source_transaction.capture_sources(
        configuration,
        configuration_sha256,
        reviewer_records=records,
        verify_reviewer=verify_reviewer,
    )
    frame = source_frame.declare_source_frame(
        transaction.manifest, transaction.manifest_sha256
    )
    projected = authorized_frame._project_authorized_frame(
        transaction.manifest,
        transaction.manifest_sha256,
        transaction.scopes,
        transaction.query,
    )
    surfaces = projected.surfaces
    expected = expected_occurrences(surfaces, set(projected.query_site_ids))
    selected = model.select_source_occurrences(
        surfaces["site"],
        surfaces["collection_unit"],
        surfaces["dataset"],
        surfaces["sample"],
        set(projected.query_site_ids),
    )
    summary = verify_register(expected, selected)
    scopes = []
    for item in transaction.scopes:
        metadata_source = (
            item.metadata.plan.sources[0] if item.metadata is not None else None
        )
        country_source = (
            item.country.plan.sources[0] if item.country is not None else None
        )
        scopes.append(
            {
                "dataset_id": item.dataset_id,
                "metadata_status": item.metadata_status,
                "country_status": item.country_status,
                "metadata_source": asdict(metadata_source) if metadata_source else None,
                "country_source": asdict(country_source) if country_source else None,
                "country_projection": item.country.value.get("boundary_country")
                if item.country is not None
                else None,
                "capture_sha256": item.capture_sha256,
            }
        )
    value = {
        "schema": "swedish-source-occurrence-audit.v1",
        "limits": "Finite declared source frame; metadata-only, scientific eligibility not assessed. Source pins do not authenticate acquisition. Native site identifiers are not independent physical sites.",
        "source_manifest": transaction.manifest.decode("utf-8"),
        "source_manifest_sha256": transaction.manifest_sha256,
        "source_scopes": scopes,
        "input_sha256": sorted(set(transaction.input_sha256.values())),
        "boundary_authority_id": transaction.boundary.authority_id,
        "reviewer_context": "supplied_records_assessed"
        if records
        else "no_reviewer_records_supplied",
        "surfaces": surfaces,
        "withheld": list(projected.withheld),
        "query_occurrences": list(projected.query_occurrences),
        "query_source": asdict(transaction.query.plan.sources[0]),
        "unresolved_query_site_ids": sorted(projected.unresolved_query_site_ids),
        "source_occurrences": expected,
        "selected_occurrences": selected,
        "summary": summary,
        "alias_hypotheses": aliases.alias_report(frame, alias_hypotheses),
    }
    reader.validate_payload(value)
    transaction.assert_unchanged()
    return value, transaction


def publish(
    repository: Path,
    configuration: Path,
    configuration_sha256: str,
    output: Path,
    *,
    reviewer_records: Sequence[DecisionRecord] = (),
    verify_reviewer: DecisionVerifier | None = None,
    alias_hypotheses: Mapping[str, tuple[str, str | None]] | None = None,
) -> str:
    """Publish a private audit from fresh, pinned path-based source assessments."""
    root = repository.resolve(strict=True)
    destination = require_absent_artifact_output(root, output)
    parent = destination.parent.stat(follow_symlinks=False)
    owners = _runtime_sources(root)
    value, transaction = audit(
        configuration,
        configuration_sha256,
        reviewer_records=reviewer_records,
        verify_reviewer=verify_reviewer,
        alias_hypotheses=alias_hypotheses,
    )
    revision = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    value["repository_head"] = revision
    value["executing_source_sha256"] = {path: _sha(raw) for path, raw in owners.items()}
    payload = (
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()
    manifest = (
        json.dumps(
            {
                "schema": "swedish-source-occurrence-manifest.v1",
                "occurrences_sha256": _sha(payload),
                "source_configuration_sha256": configuration_sha256,
                "repository_head": revision,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()
    with OwnedTreeWriter(
        destination,
        max_bytes=len(payload) + len(manifest),
        max_files=2,
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        writer.write_bytes("occurrences.json", payload)
        writer.write_bytes("manifest.json", manifest)
        transaction.assert_unchanged()
        if _runtime_sources(root) != owners:
            raise ValueError("Runtime source owners changed during publication")
        writer.validate_publication_attachment(destination)
    return _sha(manifest)


def main() -> None:
    """Capture the configured source frame and publish an internal audit."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--configuration", type=Path, required=True)
    parser.add_argument("--configuration-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(
        publish(
            args.repository, args.configuration, args.configuration_sha256, args.output
        )
    )


if __name__ == "__main__":
    main()
