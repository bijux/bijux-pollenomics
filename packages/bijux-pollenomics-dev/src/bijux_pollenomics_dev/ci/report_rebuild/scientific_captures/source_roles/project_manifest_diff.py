"""Bind one project-manifest identity guard to its original source capture."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

PROJECT_MANIFEST_DIFF_SOURCE = (
    "packages/bijux-pollenomics/src/bijux_pollenomics/adna/governance/reviews.py"
)
_ORIGINAL_IDENTITY = {
    "bytes": 15007,
    "sha256": "d33b9987ae8bf95dee7162df2992163e9f2ad0b9df5bd9b79815c03944b16664",
}
_CAPTURE_CONTEXTS = {
    "data/method-certification/author-optimizer-diagnostic-source-capture": (
        "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93",
        ("executions/optimizer-diagnostics/first-party-inputs/",),
    ),
}
_PROJECT_DIFF_SPANS = (
    (
        b'    """Build a precise added/removed/changed diff for one species project manifest."""\n',
        b'    """Compare one species; each side must have exactly one row per accession.\n\n    Even identical repeats are refused: the diff accounts for a project once,\n    and does not silently collapse or choose among caller-supplied evidence.\n    Known project references with different spellings are refused when they\n    resolve to the same family and accession; opaque tokens remain exact.\n    """\n',
    ),
    (
        b"    previous_rows = {row.project_accession: row for row in previous.projects}\n    current_rows = {row.project_accession: row for row in current.projects}\n",
        b'    def indexed(\n        manifest: AdnaSpeciesProjectManifest, side: str\n    ) -> tuple[dict[str, AdnaSpeciesProjectRow], dict[tuple[str, str], str]]:\n        from ..sources.accessions import resolve_accession_reference\n\n        rows: dict[str, AdnaSpeciesProjectRow] = {}\n        identities: dict[tuple[str, str], str] = {}\n        for row in manifest.projects:\n            token = row.project_accession\n            if token in rows:\n                raise ValueError(f"Duplicate project accession in {side} manifest")\n            rows[token] = row\n            try:\n                reference = resolve_accession_reference(token)\n            except ValueError:\n                continue\n            if reference.family not in {"ena_project", "bioproject", "sra_project"}:\n                continue\n            identity = (reference.family, reference.accession)\n            if identity in identities and identities[identity] != token:\n                raise ValueError(\n                    f"Ambiguous project accession aliases in {side} manifest"\n                )\n            identities[identity] = token\n        return rows, identities\n\n    previous_rows, previous_identities = indexed(previous, "previous")\n    current_rows, current_identities = indexed(current, "current")\n    if any(\n        previous_identities[key] != current_identities[key]\n        for key in previous_identities.keys() & current_identities.keys()\n    ):\n        raise ValueError("Ambiguous project accession aliases across manifests")\n',
    ),
)


def project_manifest_diff_matches(name: str, captured: bytes, current: bytes) -> bool:
    """Restore only two literal spans to the complete authenticated old module."""
    if (
        name != PROJECT_MANIFEST_DIFF_SOURCE
        or {"bytes": len(captured), "sha256": hashlib.sha256(captured).hexdigest()}
        != _ORIGINAL_IDENTITY
    ):
        return False
    restored = current
    for old, new in _PROJECT_DIFF_SPANS:
        if restored.count(new) != 1:
            return False
        restored = restored.replace(new, old, 1)
    return restored == captured and all(
        restored.count(old) == 1 for old, _ in _PROJECT_DIFF_SPANS
    )


def validated_project_manifest_diff_source(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject:
    """Authenticate original custody and current source separately, without execution."""
    context = _CAPTURE_CONTEXTS.get(source_buffer.prefix)
    if context is None:
        raise ReportRebuildError("Unknown Project manifest diff source context")
    capture_sha, prefixes = context
    name = PROJECT_MANIFEST_DIFF_SOURCE
    aliases = tuple(prefix + name for prefix in prefixes)
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or historical != {"path": name, **_ORIGINAL_IDENTITY}
        or type(historical.get("bytes")) is not int
        or logical not in aliases
        or source_buffer.descriptor.capture_name != "capture.json"
        or source_buffer.descriptor.capture.get("sha256") != capture_sha
        or {
            member
            for member in source_buffer.descriptor.members
            if member.endswith("/" + name)
        }
        != set(aliases)
        or {
            member
            for group in source_buffer.descriptor.groups
            for member, path in group["resolved_paths"]
            if path == name
        }
        != set(aliases)
    ):
        raise ReportRebuildError(
            "Project manifest diff original context binding differs"
        )
    source_buffer.fresh()
    originals = []
    for alias in aliases:
        if (
            alias not in source_buffer.detached
            or source_buffer.descriptor.members.get(alias) != _ORIGINAL_IDENTITY
            or [
                path
                for group in source_buffer.descriptor.groups
                for member, path in group["resolved_paths"]
                if member == alias
            ]
            != [name]
        ):
            raise ReportRebuildError(
                "Project manifest diff original member binding differs"
            )
        originals.append(source_buffer.read_source(alias))
    if any(body != originals[0] for body in originals):
        raise ReportRebuildError("Project manifest diff original aliases differ")
    path = _regular_confined_file(
        repository, name, "current Project manifest diff source"
    )
    before = path.stat()
    if before.st_nlink != 1 or not 0 < before.st_size <= 32768:
        raise ReportRebuildError(
            "Project manifest diff current source is linked or unbounded"
        )
    current = path.read_bytes()
    if not project_manifest_diff_matches(name, originals[0], current):
        raise ReportRebuildError(
            "Project manifest diff source exceeds its exact refusal protocol"
        )
    source_buffer.fresh()
    again = _regular_confined_file(
        repository, name, "current Project manifest diff source"
    )
    after = again.stat()
    fields = (
        "st_dev",
        "st_ino",
        "st_mode",
        "st_nlink",
        "st_size",
        "st_mtime_ns",
        "st_ctime_ns",
    )
    if (
        any(getattr(before, field) != getattr(after, field) for field in fields)
        or again.read_bytes() != current
    ):
        raise ReportRebuildError(
            "Project manifest diff source changed during verification"
        )
    return {
        "path": name,
        "classification": "unique_project_manifest_diff_admission",
        "original_member": logical,
        "original_members": list(aliases),
        "historical": dict(_ORIGINAL_IDENTITY),
        "current": {
            "bytes": len(current),
            "sha256": hashlib.sha256(current).hexdigest(),
        },
        "whole_old_module_reconstructed": True,
        "current_regular_single_link_and_stable": True,
        "historical_execution_epoch_changed": False,
        "current_scientific_or_numerical_equivalence_claimed": False,
        "historical_program_execution_claimed": False,
        "current_project_identity_qualification_required_separately": True,
    }
