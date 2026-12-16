"""Report cross-project native-ID candidates from a pinned master snapshot."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from typing import Any, NoReturn

from bijux_pollenomics.core.filesystem import read_regular_file

from .models import ADNA_SOURCE_NATIVE_IDENTITY_KINDS


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate sample-master JSON member")
        result[key] = value
    return result


def _nonfinite(value: str) -> NoReturn:
    raise ValueError(f"Nonfinite sample-master JSON value: {value}")


def _digest(value: str) -> str:
    if re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("Expected SHA-256 must be lowercase hexadecimal")
    return value


def _observation_key(row: dict[str, Any]) -> tuple[str, str]:
    return row["project_accession"], row["repo_stable_sample_id"]


def _native_kind(row: dict[str, Any]) -> tuple[str, str | None]:
    if "source_native_identity_kind" not in row:
        return "missing", None
    value = row["source_native_identity_kind"]
    if value is None:
        return "null", None
    if not isinstance(value, str):
        raise ValueError("Native identity kind must be text, null or missing")
    if value not in ADNA_SOURCE_NATIVE_IDENTITY_KINDS:
        return "unrecognized", value
    return "reported", value


def _lineage_field(row: dict[str, Any], field: str) -> dict[str, str | None]:
    if field not in row:
        return {"status": "missing", "value": None}
    value = row[field]
    if value is None:
        return {"status": "null", "value": None}
    if not isinstance(value, str):
        raise ValueError("Sample lineage must be text, null or missing")
    return {"status": "reported", "value": value}


def build_cross_project_owner_candidates(
    data_root: Path, *, roster_sha256: str, master_bundle_sha256: str
) -> dict[str, Any]:
    """Inspect the declared master roster; matching IDs are candidates only."""
    root = Path(data_root) / "adna/governance/source_library"
    roster_bytes = read_regular_file(
        root / "project_sample_master_completeness.csv", max_bytes=4 * 1024 * 1024
    )
    if sha256(roster_bytes).hexdigest() != _digest(roster_sha256):
        raise ValueError("Project roster differs from its pin")
    reader = csv.DictReader(
        io.StringIO(roster_bytes.decode("utf-8"), newline=""), strict=True
    )
    if (
        not reader.fieldnames
        or len(reader.fieldnames) != len(set(reader.fieldnames))
        or not {"project_accession", "recovered_sample_count"}.issubset(
            reader.fieldnames
        )
    ):
        raise ValueError("Project roster columns differ")
    roster: dict[str, dict[str, str]] = {}
    for row in reader:
        project = row.get("project_accession")
        if (
            not isinstance(project, str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", project) is None
            or project in roster
        ):
            raise ValueError("Project roster identity is invalid or duplicated")
        if (
            None in row
            or not isinstance(row.get("recovered_sample_count"), str)
            or not row["recovered_sample_count"].isdigit()
        ):
            raise ValueError("Project roster count is invalid")
        roster[project] = row
    if not roster or len(roster) > 512:
        raise ValueError("Project roster is empty or exceeds its budget")
    raw_masters: dict[str, bytes] = {}
    hashes: dict[str, str] = {}
    total_bytes = 0
    for project in sorted(roster):
        raw = read_regular_file(
            root / "projects" / project / "sample_master.json",
            max_bytes=16 * 1024 * 1024,
        )
        total_bytes += len(raw)
        if total_bytes > 128 * 1024 * 1024:
            raise ValueError("Project master bundle exceeds its byte budget")
        raw_masters[project] = raw
        hashes[project] = sha256(raw).hexdigest()
    inventory = "".join(
        f"{project}\t{hashes[project]}\n" for project in sorted(roster)
    ).encode("utf-8")
    if sha256(inventory).hexdigest() != _digest(master_bundle_sha256):
        raise ValueError("Project masters differ from their bundle pin")
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    identities: set[tuple[str, str]] = set()
    count_mismatches: list[dict[str, Any]] = []
    row_reconciliation: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    row_count = 0
    for project, raw in raw_masters.items():
        document = json.loads(
            raw,
            object_pairs_hook=_unique,
            parse_constant=_nonfinite,
        )
        if (
            not isinstance(document, dict)
            or document.get("schema_version") != "animal-project-sample-master.v1"
            or document.get("project_accession") != project
            or not isinstance(document.get("rows"), list)
        ):
            raise ValueError("Project master identity or rows differ")
        recovered = document.get("recovered_sample_count")
        if type(recovered) is not int or recovered < 0:
            raise ValueError("Project master recovered count is invalid")
        declared = int(roster[project]["recovered_sample_count"])
        if declared != recovered:
            count_mismatches.append(
                {
                    "project_accession": project,
                    "roster_recovered": declared,
                    "master_recovered": recovered,
                    "master_rows": len(document["rows"]),
                }
            )
        known_recovered = 0
        experiments = 0
        unknown_kinds = 0
        for row in document["rows"]:
            if not isinstance(row, dict) or row.get("project_accession") != project:
                raise ValueError("Sample row project differs")
            kind_status, kind = _native_kind(row)
            if kind_status != "reported":
                unknown_kinds += 1
            elif kind == "sequencing_experiment_accession":
                experiments += 1
            else:
                known_recovered += 1
            kind_fields = {
                "source_native_identity_kind": kind,
                "source_native_identity_kind_status": kind_status,
            }
            stable = row.get("repo_stable_sample_id")
            native = row.get("archive_native_sample_id")
            if (
                not isinstance(stable, str)
                or not stable
                or (project, stable) in identities
            ):
                raise ValueError("Sample row identity is invalid or duplicated")
            identities.add((project, stable))
            row_count += 1
            if native is None:
                present = "archive_native_sample_id" in row
                unresolved.append(
                    {
                        "project_accession": project,
                        "repo_stable_sample_id": stable,
                        "source_field_present": present,
                        "archive_native_sample_id": None,
                        **kind_fields,
                        "source_lineage": {
                            "path": _lineage_field(row, "sample_lineage_path"),
                            "locator": _lineage_field(row, "sample_lineage_locator"),
                        },
                        "reason": "native_id_null"
                        if present
                        else "native_id_missing_field",
                    }
                )
                continue
            if not isinstance(native, str):
                raise ValueError("Native sample identity must be text, null or missing")
            literal_native = native
            native = native.strip()
            if (
                not native
                or native.casefold() in {"-", "n/a", "na", "not available"}
                or "||" in native
            ):
                unresolved.append(
                    {
                        "project_accession": project,
                        "repo_stable_sample_id": stable,
                        "source_field_present": True,
                        "archive_native_sample_id": literal_native,
                        **kind_fields,
                        "source_lineage": {
                            "path": _lineage_field(row, "sample_lineage_path"),
                            "locator": _lineage_field(row, "sample_lineage_locator"),
                        },
                        "reason": "multiple_native_values"
                        if "||" in native
                        else "native_id_unavailable",
                    }
                )
                continue
            fields = (
                "preferred_sample_label",
                "sample_lineage_path",
                "sample_lineage_locator",
                "sample_identity_resolution",
                "sample_evidence_status",
            )
            if any(not isinstance(row.get(field), str) for field in fields):
                raise ValueError("Sample row source fields differ")
            groups[literal_native].append(
                {
                    "project_accession": project,
                    "repo_stable_sample_id": stable,
                    **kind_fields,
                    **{field: row[field] for field in fields},
                }
            )
        row_reconciliation.append(
            {
                "project_accession": project,
                "rule": "non_experiment_identity_kind",
                "scope": "conditional_on_current_producer_rule_not_historical_custody",
                "roster_recovered": declared,
                "master_recovered": recovered,
                "master_rows": len(document["rows"]),
                "known_recovered_rows": known_recovered,
                "experiment_rows": experiments,
                "unknown_kind_rows": unknown_kinds,
                "row_count_status": "inconclusive"
                if unknown_kinds
                else "complete_kind_roster",
                "master_comparison": (
                    "inconclusive"
                    if unknown_kinds
                    else "matches"
                    if recovered == known_recovered
                    else "differs"
                ),
                "roster_comparison": (
                    "inconclusive"
                    if unknown_kinds
                    else "matches"
                    if declared == known_recovered
                    else "differs"
                ),
            }
        )
    candidates: list[dict[str, Any]] = []
    for native_id in sorted(groups):
        observations = groups[native_id]
        if len({item["project_accession"] for item in observations}) > 1:
            candidates.append(
                {
                    "archive_native_sample_id": native_id,
                    "relationship": "candidate",
                    "observations": sorted(observations, key=_observation_key),
                }
            )
    return {
        "roster_sha256": roster_sha256,
        "master_bundle_sha256": master_bundle_sha256,
        "master_sha256": hashes,
        "project_count": len(roster),
        "master_row_count": row_count,
        "recovered_count_mismatches": count_mismatches,
        "conditional_row_reconciliation": row_reconciliation,
        "candidate_group_count": len(candidates),
        "candidate_observation_count": sum(
            len(group["observations"]) for group in candidates
        ),
        "single_project_observation_count": sum(
            len(rows)
            for rows in groups.values()
            if len({row["project_accession"] for row in rows}) == 1
        ),
        "unresolved_native_identity_count": len(unresolved),
        "unresolved_native_identities": sorted(unresolved, key=_observation_key),
        "candidates": candidates,
        "limitations": "Exact shared source IDs are candidate links only, not confirmed specimen identity or independence. Master and roster counts come from separately saved artifacts. Row reconciliation applies the current non-experiment rule conditionally; historic producer identity and unknown row kinds remain unresolved. This output does not infer a distinct-specimen denominator or establish source rights.",
    }


def main() -> None:
    """Print the pinned candidate account for independent review."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path)
    parser.add_argument("--roster-sha256", required=True)
    parser.add_argument("--master-bundle-sha256", required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            build_cross_project_owner_candidates(
                args.data_root,
                roster_sha256=args.roster_sha256,
                master_bundle_sha256=args.master_bundle_sha256,
            ),
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
