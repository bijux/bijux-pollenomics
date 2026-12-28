"""Read a private occurrence audit and reconcile its retained source projection."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import re
import stat
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_dev.source_completion.swedish_register import model
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    decode_neotoma_source,
    native_json_text,
)

from .aliases import alias_report
from .check import expected_occurrences, verify_register
from .source_frame import declare_source_frame


def validate_payload(value: dict[str, Any]) -> dict[str, Any]:
    """Recompute dispositions and selection from retained, source-scoped fields.

    This verifies consistency, not the authenticity of a caller's source pins.
    """
    if value.get("schema") != "swedish-source-occurrence-audit.v1":
        raise ValueError("Unknown occurrence audit schema")
    manifest_text = value.get("source_manifest")
    manifest_sha = value.get("source_manifest_sha256")
    if not isinstance(manifest_text, str) or not isinstance(manifest_sha, str):
        raise ValueError("Source manifest is absent")
    frame = declare_source_frame(manifest_text.encode(), manifest_sha)
    surfaces = value.get("surfaces")
    rows = value.get("query_occurrences")
    withheld = value.get("withheld")
    if (
        not isinstance(surfaces, dict)
        or set(surfaces) != {"site", "collection_unit", "dataset", "sample"}
        or any(not isinstance(rows_, list) for rows_ in surfaces.values())
    ):
        raise ValueError("Source surfaces are malformed")
    if not isinstance(rows, list) or not isinstance(withheld, list):
        raise ValueError("Source disposition roster is malformed")
    query_ids: set[int] = set()
    for index, row in enumerate(rows):
        if (
            not isinstance(row, dict)
            or type(row.get("source_index")) is not int
            or row["source_index"] != index
            or type(row.get("source_site_id")) is not int
            or row["source_site_id"] <= 0
        ):
            raise ValueError("Query occurrences are malformed")
        projection = {"source_index": index, "source_site_id": row["source_site_id"]}
        if (
            row.get("occurrence_sha256")
            != sha256(native_json_text(projection).encode()).hexdigest()
        ):
            raise ValueError("Query occurrence differs from its scoped projection")
        query_ids.add(row["source_site_id"])
    native_sites = {row["source_site_id"] for row in surfaces["site"]}
    scoped_query = query_ids & native_sites
    if value.get("unresolved_query_site_ids") != sorted(query_ids - native_sites):
        raise ValueError("Unresolved query owners differ")
    permitted = {row["dataset_id"] for row in surfaces["dataset"]}
    withheld_ids: set[str] = set()
    for row in withheld:
        if (
            not isinstance(row, dict)
            or type(row.get("dataset_id")) is not int
            or row["dataset_id"] <= 0
            or row.get("metadata_status") not in {"unavailable", "refused"}
            or row.get("country_status")
            not in {"unavailable", "refused", "permitted_for_private_derivation"}
            or row.get("owner") is not None
            or row.get("country") is not None
            or row.get("sample_support") != "unknown"
        ):
            raise ValueError("Withheld dataset disposition is malformed")
        withheld_ids.add(f"neotoma:dataset:{row['dataset_id']}")
    declared = {f"neotoma:dataset:{item.dataset_id}" for item in frame.occurrences}
    if (
        len(withheld_ids) != len(withheld)
        or permitted & withheld_ids
        or permitted | withheld_ids != declared
    ):
        raise ValueError(
            "Declared datasets do not partition into permitted and withheld"
        )
    scopes = value.get("source_scopes")
    inputs = value.get("input_sha256")
    if (
        not isinstance(inputs, list)
        or any(
            not isinstance(item, str) or re.fullmatch(r"[0-9a-f]{64}", item) is None
            for item in inputs
        )
        or inputs != sorted(set(inputs))
    ):
        raise ValueError("Source input identities are malformed")
    if not isinstance(scopes, list) or len(scopes) != len(frame.occurrences):
        raise ValueError("Source-use disposition roster differs")
    sites_by_id = {row["site_id"]: row for row in surfaces["site"]}
    datasets_by_id = {row["dataset_id"]: row for row in surfaces["dataset"]}
    site_evidence: dict[str, set[str]] = {}
    fields = {
        "final_country_code": "country_code",
        "decision_status": "country_decision_status",
        "decision_method": "country_decision_method",
        "ambiguity_reason": "country_ambiguity_reason",
        "refusal_reason": "country_refusal_reason",
        "boundary_artifact_digest": "boundary_artifact_digest",
        "boundary_authority_id": "boundary_authority_id",
        "source_vs_derived_comparison": "source_vs_derived_comparison",
        "boundary_version": "boundary_version",
    }
    for item, scope in zip(frame.occurrences, scopes, strict=True):
        if not isinstance(scope, dict) or scope.get("dataset_id") != item.dataset_id:
            raise ValueError("Source-use dataset identity differs")
        native_key = f"neotoma:dataset:{item.dataset_id}"
        metadata_status = scope.get("metadata_status")
        country_status = scope.get("country_status")
        if metadata_status not in {
            "permitted",
            "refused",
            "unavailable",
        } or country_status not in {
            "permitted_for_private_derivation",
            "refused",
            "unavailable",
        }:
            raise ValueError("Source-use disposition is unknown")
        if (metadata_status == "permitted") != (native_key in permitted):
            raise ValueError("Source-use metadata differs from retained owners")
        if (
            country_status != "permitted_for_private_derivation"
            and scope.get("country_projection") is not None
        ):
            raise ValueError("Refused country scope retains a projection")
        if metadata_status == "permitted":
            site = sites_by_id[datasets_by_id[native_key]["site_id"]]
            mixed = site.get("country_decision_status") == "mixed_country_evidence"
            if country_status != "permitted_for_private_derivation":
                candidate: dict[str, Any] = {key: None for key in fields.values()}
                candidate.update(
                    country_code="UNASSIGNED",
                    country_decision_status="country_authority_unavailable",
                )
                if not mixed and (
                    site.get("country_code") != "UNASSIGNED"
                    or site.get("country_decision_status")
                    != "country_authority_unavailable"
                ):
                    raise ValueError("Country disposition lacks its dataset authority")
            elif scope.get("country_source") != scope.get("metadata_source"):
                raise ValueError("Country and metadata source editions differ")
            else:
                country_projection = scope.get("country_projection")
                if not isinstance(country_projection, dict) or country_projection.get(
                    "boundary_authority_id"
                ) != value.get("boundary_authority_id"):
                    raise ValueError("Country disposition lacks its boundary authority")
                candidate = {
                    target: country_projection.get(source)
                    for source, target in fields.items()
                }
                if not mixed and any(
                    candidate.get(target) != site.get(target)
                    for target in fields.values()
                ):
                    raise ValueError(
                        "Country disposition differs from source projection"
                    )
            site_evidence.setdefault(site["site_id"], set()).add(
                native_json_text(candidate)
            )
        for field, active in (
            ("metadata_source", metadata_status == "permitted"),
            ("country_source", country_status == "permitted_for_private_derivation"),
        ):
            source = scope.get(field)
            if active:
                if (
                    not isinstance(source, dict)
                    or source.get("native_key") != native_key
                    or source.get("source_revision_sha256")
                    != scope.get("capture_sha256")
                    or source.get("source_revision_sha256") not in inputs
                    or source.get("evidence_sha256") not in inputs
                ):
                    raise ValueError("Source-use evidence identity differs")
            elif source is not None:
                raise ValueError("Refused source-use retains an authority")
        if metadata_status != "permitted":
            match = next(
                row for row in withheld if row["dataset_id"] == item.dataset_id
            )
            if (
                match["metadata_status"] != metadata_status
                or match["country_status"] != country_status
            ):
                raise ValueError("Withheld source-use disposition differs")
    for site_id, evidence in site_evidence.items():
        site = sites_by_id[site_id]
        if site.get("country_decision_status") == "mixed_country_evidence":
            if (
                len(evidence) < 2
                or site.get("country_code") != "UNASSIGNED"
                or any(
                    site.get(key) is not None
                    for key in fields.values()
                    if key not in {"country_code", "country_decision_status"}
                )
            ):
                raise ValueError(
                    "Mixed country evidence is not conservatively represented"
                )
        elif len(evidence) != 1:
            raise ValueError("Conflicting country evidence was not withheld")
    query_source = value.get("query_source")
    if (
        not isinstance(query_source, dict)
        or query_source.get("native_key") != "neotoma:query:sweden-pollen:gpid:5392"
        or query_source.get("source_revision_sha256") not in inputs
        or query_source.get("evidence_sha256") not in inputs
    ):
        raise ValueError("Query source identity differs")
    expected = expected_occurrences(surfaces, scoped_query)
    selected = model.select_source_occurrences(
        surfaces["site"],
        surfaces["collection_unit"],
        surfaces["dataset"],
        surfaces["sample"],
        scoped_query,
    )
    if (
        value.get("source_occurrences") != expected
        or value.get("selected_occurrences") != selected
    ):
        raise ValueError("Published occurrences differ from source projection")
    summary = verify_register(expected, selected)
    if value.get("summary") != summary:
        raise ValueError("Occurrence summary differs")
    aliases = value.get("alias_hypotheses")
    if not isinstance(aliases, dict) or not isinstance(
        aliases.get("occurrences"), list
    ):
        raise ValueError("Conditional alias roster is missing")
    hypotheses: dict[str, tuple[str, str | None]] = {}
    for row in aliases["occurrences"]:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("source_occurrence"), str)
            or row["source_occurrence"] in hypotheses
        ):
            raise ValueError("Conditional alias occurrence is malformed")
        status = row.get("hypothesis_status")
        group = row.get("conditional_group")
        if not isinstance(status, str) or (
            group is not None and not isinstance(group, str)
        ):
            raise ValueError("Conditional alias hypothesis is malformed")
        hypotheses[row["source_occurrence"]] = (status, group)
    if aliases != alias_report(frame, hypotheses):
        raise ValueError("Conditional alias report differs from source occurrences")
    return summary


def read_audit(directory: Path, trusted_manifest_sha256: str) -> dict[str, Any]:
    """Verify private peers and reconcile their contents against the retained roster."""
    root = directory.resolve(strict=True)
    if (
        directory.is_symlink()
        or not root.is_dir()
        or stat.S_IMODE(root.stat().st_mode) != 0o700
    ):
        raise ValueError("Occurrence audit directory is not private")
    if {item.name for item in root.iterdir()} != {"manifest.json", "occurrences.json"}:
        raise ValueError("Occurrence audit peer set differs")
    for name in ("manifest.json", "occurrences.json"):
        path = root / name
        if (
            path.is_symlink()
            or stat.S_IMODE(path.stat(follow_symlinks=False).st_mode) != 0o600
        ):
            raise ValueError("Occurrence audit peer is not private")
    manifest_raw = read_regular_file(root / "manifest.json", max_bytes=1024 * 1024)
    if sha256(manifest_raw).hexdigest() != trusted_manifest_sha256:
        raise ValueError("Occurrence audit manifest differs from trusted identity")
    manifest = decode_neotoma_source(manifest_raw)
    data = read_regular_file(root / "occurrences.json", max_bytes=128 * 1024 * 1024)
    if (
        manifest.get("schema") != "swedish-source-occurrence-manifest.v1"
        or manifest.get("occurrences_sha256") != sha256(data).hexdigest()
    ):
        raise ValueError("Occurrence audit peer identity differs")
    value = decode_neotoma_source(data)
    if manifest.get("repository_head") != value.get("repository_head") or manifest.get(
        "source_configuration_sha256"
    ) not in value.get("input_sha256", []):
        raise ValueError("Occurrence audit manifest context differs")
    validate_payload(value)
    return value
