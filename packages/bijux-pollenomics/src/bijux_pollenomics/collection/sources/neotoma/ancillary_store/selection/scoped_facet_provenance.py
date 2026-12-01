"""Controlled-development source provenance without publication payload output."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from types import MappingProxyType
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection import (
    read_neotoma_ancillary_facets,
)
from bijux_pollenomics.collection.sources.neotoma.capture.resources.models import (
    DEVELOPMENT_ROLES,
)
from bijux_pollenomics.core.filesystem import read_regular_file


_SCHEMA = "neotoma-facet-provenance-selection.v1"
_PROFILE = "neotoma-scoped-facet-declarations.v1"
_FIELDS = frozenset(
    {
        "dataset_id",
        "site_id",
        "observation_id",
        "capsule_sha256",
        "capture_sha256",
        "receipt_sha256",
        "body_sha256",
    }
)
_DECLARATIONS = frozenset(
    {
        "schema_version",
        "capture_utc_start",
        "capture_utc_end",
        "request_utc_start",
        "request_utc_end",
        "request_url",
        "original_parent_scope",
        "original_scope_role",
        "current_scope_role",
        "scientific_admission",
    }
)


@dataclass(frozen=True)
class ScopedFacetProvenance:
    """Source identity and declared scope for local development, without source bodies."""

    dataset_id: int
    site_id: int
    observation_id: str
    capsule_sha256: str
    capture_sha256: str
    receipt_sha256: str
    body_sha256: str
    selection_sha256: str
    population_sha256: str
    capture_terminal_status: str
    derived_source_qualification: str
    source_declarations: Mapping[str, str]


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Facet selection contains duplicate JSON fields")
        result[key] = value
    return result


def _sha(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _selected(raw: bytes) -> list[dict[str, Any]]:
    try:
        value = json.loads(raw, object_pairs_hook=_object)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Facet selection is not valid JSON") from error
    if (
        not isinstance(value, dict)
        or set(value) != {"schema_version", "entries"}
        or value["schema_version"] != _SCHEMA
        or not isinstance(value["entries"], list)
        or not 0 < len(value["entries"]) <= 128
    ):
        raise ValueError("Facet selection schema or population differs")
    entries = value["entries"]
    for row in entries:
        if (
            not isinstance(row, dict)
            or set(row) != _FIELDS
            or any(
                type(row[key]) is not int or not 0 < row[key] <= 2**53 - 1
                for key in ("dataset_id", "site_id")
            )
            or any(
                not _sha(row[key])
                for key in (
                    "capsule_sha256",
                    "capture_sha256",
                    "receipt_sha256",
                    "body_sha256",
                )
            )
            or not isinstance(row["observation_id"], str)
            or not re.fullmatch(
                re.escape(row["capture_sha256"]) + r":/facets/(0|[1-9][0-9]*)",
                row["observation_id"],
            )
        ):
            raise ValueError("Facet selection identity is malformed")
    if len({row["dataset_id"] for row in entries}) != len(entries) or len(
        {row["observation_id"] for row in entries}
    ) != len(entries):
        raise ValueError("Facet selection contains duplicate identities")
    return entries


def _population(raw: bytes) -> dict[int, int]:
    try:
        value = json.loads(raw, object_pairs_hook=_object)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Facet population is not valid JSON") from error
    if (
        not isinstance(value, dict)
        or set(value) != {"schema_version", "entries"}
        or value["schema_version"] != "neotoma-facet-population.v1"
        or not isinstance(value["entries"], list)
        or not 0 < len(value["entries"]) <= 20000
    ):
        raise ValueError("Facet population schema or size differs")
    result: dict[int, int] = {}
    for row in value["entries"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"dataset_id", "site_id"}
            or any(
                type(row[key]) is not int or not 0 < row[key] <= 2**53 - 1
                for key in ("dataset_id", "site_id")
            )
            or row["dataset_id"] in result
        ):
            raise ValueError("Facet population identity is malformed or repeated")
        result[row["dataset_id"]] = row["site_id"]
    return result


def project_scoped_facet_provenance(
    directory: Path,
    *,
    selection_path: Path,
    expected_selection_sha256: str,
    population_path: Path,
    expected_population_sha256: str,
    expected_manifest_sha256: str,
    expected_context_sha256: str,
    expected_native_archive_sha256: str,
    context_directory: Path,
    native_archive_directory: Path,
    capsule_sources: Mapping[str, Path],
) -> tuple[ScopedFacetProvenance, ...]:
    """Reconcile separately pinned identity inputs with the typed source owner.

    Return only source declarations for controlled local development. The caller's
    population is not evidence of an Atlas output or source admission. This is not
    authorization to publish, a rights decision, or an atomic source snapshot.
    """
    if not _sha(expected_selection_sha256) or not _sha(expected_population_sha256):
        raise ValueError("Facet selection or population digest is invalid")
    raw = read_regular_file(selection_path, max_bytes=1024 * 1024)
    if sha256(raw).hexdigest() != expected_selection_sha256:
        raise ValueError("Facet selection identity differs")
    selected = _selected(raw)
    population_raw = read_regular_file(population_path, max_bytes=1024 * 1024)
    if sha256(population_raw).hexdigest() != expected_population_sha256:
        raise ValueError("Facet population identity differs")
    owners = _population(population_raw)
    if any(owners.get(row["dataset_id"]) != row["site_id"] for row in selected):
        raise ValueError("Facet selection and pinned population identity differ")
    if any(row["capsule_sha256"] not in capsule_sources for row in selected):
        raise ValueError("Facet selection capsule source is missing")
    results = read_neotoma_ancillary_facets(
        directory,
        requests=tuple(
            (row["observation_id"], row["dataset_id"], "publications")
            for row in selected
        ),
        expected_manifest_sha256=expected_manifest_sha256,
        expected_context_sha256=expected_context_sha256,
        expected_native_archive_sha256=expected_native_archive_sha256,
        context_directory=context_directory,
        native_archive_directory=native_archive_directory,
        capsule_sources=dict(capsule_sources),
        source_declarations_profile=_PROFILE,
    )
    if len(results) != len(selected):
        raise ValueError("Facet selected result population differs")
    output = []
    for row, result in zip(selected, results, strict=True):
        identity = result.get("source_identity")
        declarations = result.get("source_declarations")
        if (
            not isinstance(identity, dict)
            or type(identity.get("dataset_id")) is not int
            or type(identity.get("site_id")) is not int
            or identity["dataset_id"] != row["dataset_id"]
            or identity["site_id"] != row["site_id"]
            or result.get("observation_id") != row["observation_id"]
            or result.get("capsule_manifest_sha256") != row["capsule_sha256"]
            or result.get("source_capture_manifest_sha256") != row["capture_sha256"]
            or result.get("receipt_sha256") != row["receipt_sha256"]
            or result.get("body_sha256") != row["body_sha256"]
        ):
            raise ValueError("Facet selected source identity differs")
        if (
            not isinstance(declarations, dict)
            or set(declarations) != _DECLARATIONS
            or any(not isinstance(v, str) for v in declarations.values())
            or declarations.get("schema_version") != _PROFILE
            or declarations.get("scientific_admission") != "not_asserted"
            or declarations.get("current_scope_role") not in DEVELOPMENT_ROLES
            or declarations.get("original_scope_role")
            != declarations.get("current_scope_role")
            or declarations.get("original_parent_scope")
            != "authenticated_original_parent_scope"
            or result.get("capture_parent_scope_verification")
            != "authenticated_original_parent_scope"
            or result.get("source_assessment_replayed_for_selected_entity") is not True
            or result.get("terminal_status") != "received_complete_unqualified_facet"
            or result.get("http_status") != 200
            or result.get("body_complete") is not True
            or result.get("scientific_admission") != "not_asserted"
            or not isinstance(result.get("source_qualification"), dict)
            or result["source_qualification"].get("qualification_status")
            != "qualified_source_schema"
            or result["source_qualification"].get("scientific_admission")
            != "not_asserted"
        ):
            raise ValueError("Facet selected source qualification differs")
        output.append(
            ScopedFacetProvenance(
                dataset_id=row["dataset_id"],
                site_id=row["site_id"],
                observation_id=row["observation_id"],
                capsule_sha256=row["capsule_sha256"],
                capture_sha256=row["capture_sha256"],
                receipt_sha256=row["receipt_sha256"],
                body_sha256=row["body_sha256"],
                selection_sha256=expected_selection_sha256,
                population_sha256=expected_population_sha256,
                capture_terminal_status="received_complete_unqualified_facet",
                derived_source_qualification="qualified_source_schema",
                source_declarations=MappingProxyType(dict(declarations)),
            )
        )
    if (
        read_regular_file(selection_path, max_bytes=1024 * 1024) != raw
        or read_regular_file(population_path, max_bytes=1024 * 1024) != population_raw
    ):
        raise ValueError(
            "Facet selection or projected identities changed during operation"
        )
    return tuple(output)
