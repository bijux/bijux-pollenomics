"""Validate the actual static atlas assets inside each governed release scope."""

from __future__ import annotations

from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re

from .records import (
    EvidenceFiles,
    EvidenceOutcome,
    _count,
    _fields,
    _invalid,
    _missing,
    _unique_members,
)

_MAP_SCOPES = (
    ("world", "world", "world", None),
    ("regions/europe-plus", "europe-plus", "europe_plus", "world"),
    ("regions/nordic", "nordic", "nordic", "europe_plus"),
)
_BOOTSTRAP = re.compile(
    r'<script id="atlas-static-bootstrap" type="application/json">(.*?)</script>',
    re.DOTALL,
)


def assess_maps(evidence: EvidenceFiles) -> EvidenceOutcome:
    """Bind the reviewed map documents, scope manifests, and served asset bytes."""
    try:
        versions: set[str] = set()
        for directory, slug, scope, parent in _MAP_SCOPES:
            try:
                versions.add(_validate_scope(evidence, directory, slug, scope, parent))
            except ValueError as exc:
                raise ValueError(f"The {slug} map failed validation ({exc}).") from exc
        try:
            release = evidence.document(
                "published_reports_summary.json", "published-reports-summary.v1"
            )
        except FileNotFoundError:
            # An in-progress assembly writes the global summary after these scope checks.
            release = None
        if len(versions) != 1 or (
            release is not None and release.get("version") not in versions
        ):
            raise ValueError("The map scopes do not bind to one published release")
    except FileNotFoundError as exc:
        return _missing(exc)
    except OSError:
        return EvidenceOutcome("invalid", "A declared map artifact could not be read.")
    except (UnicodeError, ValueError) as exc:
        return _invalid(exc)
    return EvidenceOutcome(
        "supported",
        "Each published map matches its scope, build, and validated assets.",
    )


def _validate_scope(
    evidence: EvidenceFiles, directory: str, slug: str, scope: str, parent: str | None
) -> str:
    from bijux_pollenomics.reporting.map_document.static_assets import (
        StaticAtlasAssets,
        validate_atlas_release_id,
        validate_static_atlas_assets,
        validate_static_atlas_document,
    )
    from bijux_pollenomics.reporting.map_document.static_assets.asset_inventory import (
        normalize_asset_inventory,
    )

    bundle = evidence.document(
        f"{directory}/{slug}_bundle.json", "geographic-evidence-surface-manifest.v1"
    )
    summary = evidence.document(
        f"{directory}/{slug}_summary.json", "geographic-evidence-surface-summary.v1"
    )
    version = bundle.get("version")
    if not isinstance(version, str):
        raise ValueError(f"{slug} atlas version is malformed")
    validate_atlas_release_id(version)
    for record in (bundle, summary):
        if tuple(
            record.get(key)
            for key in ("slug", "scope_key", "parent_scope_key", "version")
        ) != (slug, scope, parent, version):
            raise ValueError(
                f"{slug} atlas bundle and summary disagree on scope or release"
            )
    artifacts = _fields(bundle.get("artifacts"))
    map_html, assets_json = f"{slug}_map.html", f"{slug}_map_assets.json"
    if (
        artifacts.get("map_html") != map_html
        or artifacts.get("map_static_assets_manifest") != assets_json
    ):
        raise ValueError(f"{slug} atlas bundle names different map artifacts")
    document = evidence.read(f"{directory}/{map_html}").decode("utf-8")
    validate_static_atlas_document(document)
    members = _BOOTSTRAP.findall(document)
    embedded = (
        _fields(json.loads(members[0], object_pairs_hook=_unique_members))
        if len(members) == 1
        else {}
    )
    runtime = _fields(embedded.pop("runtime", None))
    has_sequence_context = "sequence_context_nodes" in embedded
    sequence_context = embedded.pop("sequence_context_nodes", None)
    manifest_name = f"{directory}/{assets_json}"
    manifest = _fields(
        json.loads(evidence.read(manifest_name), object_pairs_hook=_unique_members)
    )
    if (
        manifest != embedded
        or manifest.get("scope_slug") != slug
        or manifest.get("version") != version
        or re.fullmatch(r"atlas-[a-f0-9]{64}", str(manifest.get("build_id"))) is None
    ):
        raise ValueError(
            f"{slug} atlas document and manifest disagree on scope or build"
        )
    inventory = normalize_asset_inventory(manifest.get("assets"))
    if not inventory or not any(
        row.get("domain") == "nodes" and _count(row.get("record_count")) > 0
        for row in inventory
    ):
        raise ValueError(f"{slug} atlas provides no retained node evidence")
    assets = tuple(
        _scoped_asset(evidence, directory, row.get("path")) for row in inventory
    )
    context = validate_static_atlas_assets(
        StaticAtlasAssets(evidence.root / manifest_name, manifest, assets)
    )
    if has_sequence_context and sequence_context != context:
        raise ValueError(
            f"{slug} atlas sequence context differs from the validated assets"
        )
    _validate_runtime(evidence, directory, runtime)
    return version


def _scoped_asset(evidence: EvidenceFiles, directory: str, name: object) -> Path:
    if not isinstance(name, str) or not name or Path(name).name != name or name == "..":
        raise ValueError("An atlas asset name escapes its scope")
    path = evidence.root / directory / name
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError(f"{directory}/{name}")
    return path


def _validate_runtime(
    evidence: EvidenceFiles, directory: str, runtime: dict[str, object]
) -> None:
    controllers = _fields(runtime.get("optional_controllers", {}))
    for descriptor in (runtime, *(_fields(value) for value in controllers.values())):
        path = _scoped_asset(evidence, directory, descriptor.get("path"))
        content = evidence.read(f"{directory}/{path.name}")
        integrity = "sha256-" + b64encode(sha256(content).digest()).decode("ascii")
        if (
            not content
            or _count(descriptor.get("byte_count")) != len(content)
            or descriptor.get("integrity") != integrity
        ):
            raise ValueError(
                f"{directory}/{path.name} does not match its runtime binding"
            )
