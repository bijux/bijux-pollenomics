"""Compare source-bound local affine inverses on a frozen conditional case."""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from fractions import Fraction
import hashlib
import inspect
import json
import math
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.collection.sources.neotoma import native_elements
from bijux_pollenomics.collection.sources.neotoma import (
    source_evidence as evidence_owner,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    NeotomaEvidence,
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import OwnedTreeWriter, read_regular_file
from bijux_pollenomics.evidence.source_use import materialization as use_materialization
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import (
    endpoints,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use import (
    neotoma_chronology,
    neotoma_public,
)
from bijux_pollenomics_lra.reconstruction import analytical, composition

from . import consumer, contract, r_reference, reference, source

OWNERS = {
    "source_count_authority": (
        neotoma_public,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_source_use/neotoma_public.py",
    ),
    "source_chronology_authority": (
        neotoma_chronology,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_source_use/neotoma_chronology.py",
    ),
    "joint_use_materialization": (
        use_materialization,
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/source_use/materialization.py",
    ),
    "native_pollen_vocabulary": (
        native_elements,
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/native_elements.py",
    ),
    "source_window_policy": (
        endpoints,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/observed_profiles/endpoints.py",
    ),
    "source_evidence": (
        evidence_owner,
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/source_evidence.py",
    ),
    "contract": (
        contract,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/contract.py",
    ),
    "reference": (
        reference,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/reference.py",
    ),
    "source": (
        source,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/source.py",
    ),
    "r_reference": (
        r_reference,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/r_reference.py",
    ),
    "consumer": (
        consumer,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/consumer.py",
    ),
    "analytical": (
        analytical,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/analytical.py",
    ),
    "conditioning": (
        composition,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/composition.py",
    ),
}


def _owner_pins(root: Path) -> dict[str, str]:
    if (
        vars(source)["materialize_public_observations"]
        is not neotoma_public.materialize_public_observations
        or vars(source)["materialize_public_chronology"]
        is not neotoma_chronology.materialize_public_chronology
        or vars(source)["materialize_internal"]
        is not use_materialization.materialize_internal
        or vars(source)["is_native_pollen"] is not native_elements.is_native_pollen
        or vars(source)["source_window"] is not endpoints.source_window
        or vars(consumer)["analytical"] is not analytical
        or vars(consumer)["composition"] is not composition
        or vars(consumer)["validate_axes"] is not contract.validate_axes
        or vars(r_reference)["validate_axes"] is not contract.validate_axes
    ):
        raise ValueError("Loaded comparison dependency owner differs")
    if any(
        inspect.getmodule(function) is not module
        for function, module in (
            (source.capture_case, source),
            (contract.read_contract, contract),
            (consumer.execute, consumer),
            (reference.solve, reference),
            (r_reference.execute, r_reference),
            (read_neotoma_evidence, evidence_owner),
        )
    ):
        raise ValueError("Loaded comparison callable owner differs")
    own = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/comparison.py"
    )
    if own.is_symlink() or Path(__file__).resolve() != own.resolve():
        raise ValueError("Loaded comparison owner differs from the requested checkout")
    pins = {
        "comparison": hashlib.sha256(
            read_regular_file(own, max_bytes=4 * 1024 * 1024)
        ).hexdigest()
    }
    for name, (module, relative) in OWNERS.items():
        expected = root / relative
        origin = module.__file__
        if (
            origin is None
            or expected.is_symlink()
            or not expected.is_file()
            or Path(origin).resolve() != expected.resolve()
        ):
            raise ValueError(
                "Loaded comparison owner differs from the requested checkout"
            )
        pins[name] = hashlib.sha256(
            read_regular_file(expected, max_bytes=4 * 1024 * 1024)
        ).hexdigest()
    return pins


def _validated_evidence(
    root: Path, raw_root: Path, normalized_root: Path
) -> NeotomaEvidence:
    """Use the selected checkout's canonical reader before accepting evidence."""
    expected = root / OWNERS["source_evidence"][1]
    if (
        read_neotoma_evidence is not evidence_owner.read_neotoma_evidence
        or inspect.getmodule(read_neotoma_evidence) is not evidence_owner
        or evidence_owner.__file__ is None
        or Path(evidence_owner.__file__).resolve() != expected.resolve()
    ):
        raise ValueError("Canonical source reader differs from the selected checkout")
    read_regular_file(expected, max_bytes=4 * 1024 * 1024)
    return read_neotoma_evidence(raw_root, normalized_root)


def _repository_head(root: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _authority_inputs(policy: Path, receipt: Path, responses: Path) -> dict[str, bytes]:
    paths = {"policy": policy, "capture_receipt": receipt}
    paths.update(
        {
            f"dataset_{identity}": responses / f"{identity}.json"
            for identity in source.DATASETS
        }
    )
    return {
        name: read_regular_file(path, max_bytes=128 * 1024 * 1024)
        for name, path in paths.items()
    }


def compare_case(data: dict[str, Any], ratio: str) -> dict[str, object]:
    """Compare signed, conditioned and residual vectors on one declared input."""
    counts = data["target"]["raw_local_panel_counts"]
    local = data["response"]["local_response"]
    background = data["response"]["unit_background"]
    contract.validate_axes(data["target"]["taxa"], counts, local, background)
    # Neither output is sent to the other implementation; both see only inputs.
    actual = consumer.execute(data, ratio)
    independent = reference.solve(counts, local, background, ratio)
    if actual["feasible"] != independent["feasible"]:
        raise ValueError("Independent feasibility decisions differ")
    errors = {}
    reference_vectors = {}
    for name in (
        "signed",
        "projected",
        "forward",
        "projected_forward",
        "residual",
        "projected_residual",
    ):
        actual_values = actual[name]
        exact_values = independent[name]
        if (
            not isinstance(actual_values, list)
            or not isinstance(exact_values, list)
            or len(actual_values) != 2
            or len(exact_values) != 2
        ):
            raise ValueError("Comparison output axis differs")
        differences = []
        for value, exact in zip(actual_values, exact_values, strict=True):
            if (
                not isinstance(exact, Fraction)
                or type(value) not in (int, float)
                or not math.isfinite(value)
            ):
                raise ValueError("Comparison output is not a finite scalar")
            difference = abs(value - float(exact))
            if difference > 1e-12 + 1e-12 * abs(float(exact)):
                raise ValueError(
                    "Local operator output differs from rational reference"
                )
            differences.append(difference)
        errors[name] = max(differences)
        reference_vectors[name] = [str(value) for value in exact_values]
    return {
        "ratio": ratio,
        "maintained": actual,
        "reference_exact": reference_vectors,
        "maximum_absolute_error": errors,
    }


def build(
    repository: Path,
    *,
    raw_root: Path | None = None,
    normalized_root: Path | None = None,
    policy: Path | None = None,
    capture_receipt: Path | None = None,
    trusted_capture_sha256: str | None = None,
    public_responses: Path | None = None,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> dict[str, Any]:
    """Build the conditional comparison only after source-use authorization."""
    if (
        raw_root is None
        or normalized_root is None
        or policy is None
        or capture_receipt is None
        or trusted_capture_sha256 is None
        or public_responses is None
    ):
        raise SourceUseRefusal(
            "Local comparison requires source-qualified count and chronology authority"
        )
    evidence = _validated_evidence(
        repository.resolve(strict=True), raw_root, normalized_root
    )
    return _build(
        repository,
        evidence,
        policy=policy,
        capture_receipt=capture_receipt,
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses=public_responses,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )


def _build(
    repository: Path,
    evidence: NeotomaEvidence,
    *,
    policy: Path,
    capture_receipt: Path,
    trusted_capture_sha256: str,
    public_responses: Path,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> dict[str, Any]:
    """Compare using source evidence already validated in the current call."""
    root = repository.resolve()
    revision = _repository_head(root)
    before = _owner_pins(root)
    inputs = _authority_inputs(policy, capture_receipt, public_responses)
    authority = source.capture_case(
        evidence,
        policy=policy,
        capture_receipt=capture_receipt,
        trusted_capture_sha256=trusted_capture_sha256,
        public_responses=public_responses,
        reviewer_records=reviewer_records,
        reviewer_context=reviewer_context,
        verify_reviewer=verify_reviewer,
    )
    data = contract.read_contract(root)
    cases = {}
    for row in data["cases"]:
        case = compare_case(data, row["ratio"])
        r_result = r_reference.execute(root, data, row["ratio"])
        if r_result["status"] == "evaluated":
            maintained = case["maintained"]
            if (
                not isinstance(maintained, dict)
                or r_result["feasible"] != maintained["feasible"]
            ):
                raise ValueError("R and maintained feasibility decisions differ")
            errors = {}
            for name, r_values in r_result["values"].items():
                actual_values = maintained[name]
                if len(actual_values) != len(r_values):
                    raise ValueError("R comparison axis differs")
                differences = [
                    abs(float(actual) - r_value)
                    for actual, r_value in zip(actual_values, r_values, strict=True)
                ]
                if any(
                    difference > 1e-12 + 1e-12 * abs(r_value)
                    for difference, r_value in zip(differences, r_values, strict=True)
                ):
                    raise ValueError("R and maintained local outputs differ")
                errors[name] = max(differences)
            r_result["maximum_absolute_error"] = errors
        case["r_upstream_replay"] = r_result
        cases[row["name"]] = case
    if (
        _repository_head(root) != revision
        or _owner_pins(root) != before
        or contract.read_contract(root) != data
        or _authority_inputs(policy, capture_receipt, public_responses) != inputs
    ):
        raise ValueError("Comparison source changed during execution")
    evidence.assert_unchanged()
    return {
        "schema": "swedish-conditional-local-operator-comparison.v1",
        "repository_head": revision,
        "repository_head_scope": "Git HEAD only; not a clean-checkout or execution attestation.",
        "protocol_sha256": contract.PROTOCOL_SHA256,
        "source": data["source"],
        "target": data["target"],
        "response": data["response"],
        "comparison_contract": data["comparison"],
        "owner_sha256": before,
        "cases": cases,
        "source_rosters": authority.value,
        "source_authority": {
            "plan": asdict(authority.plan),
            "authorities": [asdict(item) for item in authority.authorities],
            "scope": "Private count and chronology derivative; attribution required, no public release or scientific admission.",
            "reviewer_decisions_supplied": len(reviewer_records),
            "reviewer_verifier_supplied": verify_reviewer is not None,
            "input_sha256": {
                name: hashlib.sha256(raw).hexdigest() for name, raw in inputs.items()
            },
        },
        "disqover_assessment": "The retained upstream R lov equation is compared on fixed effective weights and source-authorized inputs when Rscript is available. This is shared source ancestry, not a full LOVEr or LOVEoptim workflow; matched GPM versus LSM transport is not established.",
        "limitations": [
            "Prior source outcomes were already exposed; no independent human or field blinding is claimed",
            "The exact solver independently implements an affine equation already published in the source account; both paths share response factors and conditioning policy, so this is not independent transport or vegetation evidence",
            "The three source editions have current-public correspondence and a scoped internal licence; this does not authenticate historical acquisition or permit public release",
            "The frozen 23013 point-only roster contains two points refused by the current negative-bound policy; the comparable roster is a separate unevaluated scenario",
            "Projected cover is an algorithmic clip-and-renormalize result, not proof of a feasible signed solution",
            "Betula and Poaceae are a conditional incomplete panel, not an open-land or cereal reconstruction",
            "Source chronology bounds, basin geometry, terrestrial mask and regional representativeness remain unqualified",
        ],
    }


def main() -> None:
    """Write a reproducible comparison into a new repository path."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    for name in (
        "output",
        "raw-root",
        "normalized-root",
        "policy",
        "capture-receipt",
        "public-responses",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--trusted-capture-sha256", required=True)
    args = parser.parse_args()
    root = args.repository.resolve(strict=True)
    output = require_absent_artifact_output(root, args.output)
    parent = output.parent.stat(follow_symlinks=False)
    evidence = _validated_evidence(root, args.raw_root, args.normalized_root)
    data = _build(
        root,
        evidence,
        policy=args.policy,
        capture_receipt=args.capture_receipt,
        trusted_capture_sha256=args.trusted_capture_sha256,
        public_responses=args.public_responses,
    )
    raw = (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with OwnedTreeWriter(
        output,
        max_bytes=len(raw),
        max_files=1,
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        writer.write_bytes("comparison.json", raw)
        if (
            _repository_head(root) != data["repository_head"]
            or _owner_pins(root) != data["owner_sha256"]
            or {
                name: hashlib.sha256(value).hexdigest()
                for name, value in _authority_inputs(
                    args.policy, args.capture_receipt, args.public_responses
                ).items()
            }
            != data["source_authority"]["input_sha256"]
        ):
            raise ValueError("Comparison source changed during publication")
        evidence.assert_unchanged()
        writer.validate_publication_attachment(output)


if __name__ == "__main__":
    main()
