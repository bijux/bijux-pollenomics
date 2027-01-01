"""Re-audit every governed source capability against present evidence bytes."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from typing import Any

CONTRACT = Path("data/source_family_contracts.json")
STAGES = Path("data/source_family_evidence_stage_matrix.json")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate capability evidence field: {key}")
        result[key] = value
    return result


def _reject_nonfinite(value: str) -> None:
    raise ValueError(f"Nonfinite capability evidence value: {value}")


def _load_json(raw: bytes) -> Any:
    return json.loads(
        raw, object_pairs_hook=_unique_object, parse_constant=_reject_nonfinite
    )


def _digest(path: Path) -> dict[str, int | str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": digest.hexdigest()}


def _read(root: Path, relative: Path) -> tuple[dict[str, Any], dict[str, int | str]]:
    path = root / relative
    raw = path.read_bytes()
    value = _load_json(raw)
    if not isinstance(value, dict):
        raise ValueError(f"Expected object: {relative}")
    return value, {
        "path": relative.as_posix(),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def _safe_path(root: Path, relative: str) -> Path:
    path = Path(relative)
    if (
        not path.parts
        or path.is_absolute()
        or ".." in path.parts
        or path.parts[0] not in {"data", "docs"}
        or not (root / path).resolve().is_relative_to(root.resolve())
    ):
        raise ValueError(f"Unsafe capability evidence path: {relative}")
    return root / path


def compare_retained_evidence(
    root: Path, reference: dict[str, Any]
) -> dict[str, list[str]]:
    """Compare present bytes and expected absence against a retained review manifest."""
    if reference.get("schema_version") != "source-capability-evidence-review.v1":
        raise ValueError("Unsupported retained capability review schema")
    present = reference["evidence_paths"]
    missing = reference["missing_evidence_paths"]
    inputs = reference["inputs"]
    if (
        len(present) != reference["evidence_path_count"]
        or len(missing) != reference["missing_evidence_path_count"]
        or {entry["path"] for entry in inputs}
        != {CONTRACT.as_posix(), STAGES.as_posix()}
        or len(inputs) != 2
    ):
        raise ValueError("Invalid retained capability evidence roster")
    expected = {}
    for entry in (*inputs, *present):
        path = entry["path"]
        size = entry["bytes"]
        digest = entry["sha256"]
        if (
            path in expected
            or type(size) is not int
            or size < 0
            or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
        ):
            raise ValueError(f"Invalid retained capability evidence identity: {path}")
        expected[path] = {"bytes": size, "sha256": digest}
    if len(set(missing)) != len(missing) or set(missing) & expected.keys():
        raise ValueError("Invalid retained capability evidence absence roster")
    findings: dict[str, list[str]] = {
        "matched": [],
        "changed": [],
        "missing": [],
        "matched_absence": [],
        "unexpected_presence": [],
    }
    for name, identity in sorted(expected.items()):
        path = _safe_path(root, name)
        status = (
            "missing"
            if not path.is_file()
            else "matched"
            if _digest(path) == identity
            else "changed"
        )
        findings[status].append(name)
    for name in sorted(missing):
        status = (
            "unexpected_presence"
            if _safe_path(root, name).is_file()
            else "matched_absence"
        )
        findings[status].append(name)
    return findings


def derive(
    root: Path,
    contract: dict[str, Any],
    stage: dict[str, Any],
) -> dict[str, Any]:
    """Require every source/dimension and retain absent evidence as absent."""
    capability = contract["capability_contract"]
    audit = stage["capability_materialization_audit"]
    if (
        capability["schema_version"] != "source-capability-contract.v1"
        or audit["schema_version"] != "source-capability-materialization-audit.v1"
    ):
        raise ValueError("Capability contract or audit schema changed")
    sources = capability["sources"]
    dimensions = capability["dimensions"]
    rows = audit["rows"]
    if (
        any(
            type(capability[field]) is not int
            for field in ("source_count", "dimension_count")
        )
        or any(
            type(audit[field]) is not int
            for field in ("source_count", "dimension_count", "row_count")
        )
        or len(sources) != capability["source_count"]
        or len(dimensions) != capability["dimension_count"]
        or len(rows) != audit["row_count"]
        or len(sources) != audit["source_count"]
        or len(dimensions) != audit["dimension_count"]
    ):
        raise ValueError("Capability source/dimension denominator changed")
    source_keys = [source["source_key"] for source in sources]
    if len(source_keys) != len(set(source_keys)) or len(dimensions) != len(
        set(dimensions)
    ):
        raise ValueError("Capability source or dimension duplicated")
    expected = {
        (source, dimension) for source in source_keys for dimension in dimensions
    }
    actual = [(row["source_key"], row["dimension"]) for row in rows]
    if len(actual) != len(expected) or set(actual) != expected:
        raise ValueError("Capability audit cube is incomplete or duplicated")
    contract_by_source = {source["source_key"]: source for source in sources}
    stage_rows = stage["rows"]
    stage_metrics = {row["source_key"]: row["coverage_metrics"] for row in stage_rows}
    if (
        len(stage_metrics) != len(stage_rows)
        or not set(source_keys) <= stage_metrics.keys()
    ):
        raise ValueError("Capability source-stage roster is incomplete or duplicated")
    path_digests: dict[str, dict[str, int | str]] = {}
    missing_paths: set[str] = set()
    materialization_counts: Counter[str] = Counter()
    support_counts: Counter[str] = Counter()
    findings = []
    for row in sorted(rows, key=lambda item: (item["source_key"], item["dimension"])):
        source = contract_by_source[row["source_key"]]
        dimension = row["dimension"]
        support = source["support_by_dimension"][dimension]
        declared_paths = source["evidence_paths_by_dimension"][dimension]
        if row["support"] != support or row["evidence_paths"] != declared_paths:
            raise ValueError(
                f"Capability support/evidence differs: {row['source_key']}:{dimension}"
            )
        if len(declared_paths) != len(set(declared_paths)):
            raise ValueError("Duplicate capability evidence path")
        present = [name for name in declared_paths if _safe_path(root, name).is_file()]
        missing = [name for name in declared_paths if name not in present]
        missing_paths.update(missing)
        if (
            present != row["present_evidence_paths"]
            or missing != row["missing_evidence_paths"]
            or type(row["evidence_file_count"]) is not int
            or row["evidence_file_count"] != len(present)
            or type(row["required_evidence_count"]) is not int
            or row["required_evidence_count"] != len(declared_paths)
        ):
            raise ValueError(
                f"Capability materialization differs: {row['source_key']}:{dimension}"
            )
        materialization = (
            "not_applicable"
            if support == "unsupported"
            else "complete"
            if present and not missing
            else "partial"
            if present
            else "missing"
        )
        if row["materialization"] != materialization:
            raise ValueError(
                f"Capability materialization status differs: {row['source_key']}:{dimension}"
            )
        if row["human_review_required"] is not (support != "unsupported"):
            raise ValueError(
                f"Capability review requirement differs: {row['source_key']}:{dimension}"
            )
        if support == "unsupported" and declared_paths:
            raise ValueError("Unsupported capability has evidence paths")
        if any(
            value is not None
            and (not isinstance(value, int) or isinstance(value, bool) or value < 0)
            for value in row["coverage_metrics"].values()
        ):
            raise ValueError("Capability coverage metric invalid")
        metrics = row["coverage_metrics"]
        producer_metrics = stage_metrics[row["source_key"]]
        if any(
            type(metrics[key]) is not type(producer_metrics[key])
            or metrics[key] != producer_metrics[key]
            for key in metrics.keys() & producer_metrics.keys()
        ):
            raise ValueError(
                f"Capability coverage differs from source-stage metric: "
                f"{row['source_key']}:{dimension}"
            )
        for name in present:
            if name not in path_digests:
                path_digests[name] = _digest(_safe_path(root, name))
        support_counts[support] += 1
        materialization_counts[materialization] += 1
        reasons = list(row["reason_codes"])
        if dimension == "taxon_identity":
            if support == "unsupported":
                if "not_provided_by_source" not in reasons:
                    reasons.append("not_provided_by_source")
            elif "not_provided_by_source" in reasons:
                raise ValueError("Taxon absence contradicts declared source capability")
        findings.append(
            {
                "source_key": row["source_key"],
                "dimension": dimension,
                "support": support,
                "materialization": materialization,
                "present_evidence_paths": present,
                "missing_evidence_paths": missing,
                "coverage_metrics": row["coverage_metrics"],
                "coverage_metric_reconciliation": {
                    key: "matches_source_stage"
                    if key in producer_metrics
                    else "no_source_stage_metric"
                    for key in sorted(metrics)
                },
                "reason_codes": reasons,
                "human_review_required": row["human_review_required"],
            }
        )
    return {
        "schema_version": "source-capability-evidence-review.v1",
        "requirement_id": "SRC-001",
        "source_count": len(sources),
        "dimension_count": len(dimensions),
        "audit_row_count": len(findings),
        "support_counts": dict(sorted(support_counts.items())),
        "materialization_counts": dict(sorted(materialization_counts.items())),
        "evidence_path_count": len(path_digests),
        "missing_evidence_path_count": len(missing_paths),
        "missing_evidence_paths": sorted(missing_paths),
        "human_review_required_row_count": sum(
            bool(row["human_review_required"]) for row in findings
        ),
        "evidence_paths": [
            {"path": name, **identity}
            for name, identity in sorted(path_digests.items())
        ],
        "rows": findings,
        "scientific_admission": "unchanged_source_specific_review_required",
    }


def build(root: Path, output: Path) -> dict[str, Any]:
    """Re-audit every governed source capability against present evidence bytes."""
    contract, contract_identity = _read(root, CONTRACT)
    stage, stage_identity = _read(root, STAGES)
    report = derive(root, contract, stage)
    report["inputs"] = [contract_identity, stage_identity]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def main() -> None:
    """Run the CLI to re-audit every governed source capability against present evidence bytes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify-retained", type=Path)
    args = parser.parse_args()
    if args.verify_retained is not None:
        reference = _load_json(args.verify_retained.read_bytes())
        findings = compare_retained_evidence(args.repository.resolve(), reference)
        print(json.dumps(findings, indent=2, sort_keys=True))
        if any(findings[key] for key in ("changed", "missing", "unexpected_presence")):
            raise SystemExit(1)
        return
    report = build(args.repository.resolve(), args.output.resolve())
    print(
        json.dumps(
            {
                "sources": report["source_count"],
                "rows": report["audit_row_count"],
                "evidence_paths": report["evidence_path_count"],
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
