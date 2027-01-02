"""Static boundaries for source-qualified collection and publication imports."""

from __future__ import annotations

import ast
from importlib.util import resolve_name
from pathlib import Path

from .collection_reader_calls import (
    _QUALIFIED_SEAD_SOURCE_EDGES,
    _static_acquisition_references,
)

REPO_ROOT = Path(__file__).resolve().parents[6]
RUNTIME_SRC = REPO_ROOT / "packages" / "bijux-pollenomics" / "src" / "bijux_pollenomics"
DATA_DOWNLOADER_SRC = RUNTIME_SRC / "collection"
REPORTING_SRC = RUNTIME_SRC / "reporting"


# Named contracts and bounded source-owned readers used by publication.
# Approval is per symbol: importing an acquisition module or another symbol
# from a mixed reader/client module remains forbidden.
_PUBLICATION_COLLECTION_READS = {
    "contracts.artifacts": frozenset(
        [
            "ATLAS_POINT_ARTIFACTS",
            "BOUNDARY_COLLECTION",
            "LANDCLIM_GRID_GEOJSON",
            "LANDCLIM_SITE_GEOJSON",
            "LANDCLIM_TEMPORAL_GRID_GEOJSON",
            "NEOTOMA_POINT_GEOJSON",
            "RAA_DENSITY_GEOJSON",
            "RAA_LAYER_METADATA",
            "SEAD_ARCHAEOLOGY_DISCOVERY_CSV",
            "SEAD_ARCHAEOLOGY_DISCOVERY_GEOJSON",
            "SEAD_ARCHAEOLOGY_DISCOVERY_JSON",
            "SEAD_ARCHAEOLOGY_DISCOVERY_MARKDOWN",
            "SEAD_POINT_GEOJSON",
            "SEAD_TEMPORAL_EVIDENCE_GEOJSON",
        ]
    ),
    "contracts.cardinality": frozenset(
        ["require_nonnegative_count", "resolve_declared_count"]
    ),
    "contracts.models": frozenset(["ContextPointRecord"]),
    "contracts.occurrence_chronology": frozenset(["ContextOccurrenceSupport"]),
    "exports.context_points": frozenset(["context_points_geojson"]),
    "sources.landclim.site_admission": frozenset(["validate_marquer_site_map_record"]),
    "sources.neotoma.ancillary_store.context_resources": frozenset(
        ["NeotomaContextArchiveBindings", "read_neotoma_context_resource_inventory"]
    ),
    "sources.neotoma.ancillary_store.federation": frozenset(
        ["load_neotoma_ancillary_federation"]
    ),
    "sources.neotoma.ancillary_store.federation.models": frozenset(
        ["FACETS", "MAX_PART_BYTES", "SCHEMA", "SCOPED_SCHEMA"]
    ),
    "sources.neotoma.ancillary_store.reference_tables": frozenset(
        ["read_neotoma_reference_archive_inventory"]
    ),
    "sources.neotoma.ancillary_store.unit_metadata": frozenset(
        ["read_neotoma_unit_metadata_inventory"]
    ),
    "sources.neotoma.capture.linked_resources.ancestry.chain": frozenset(
        ["read_neotoma_taxon_chain_target"]
    ),
    "sources.neotoma.chronology.quality": frozenset(
        ["assess_neotoma_chronology_quality"]
    ),
    "sources.neotoma.client": frozenset(["decode_neotoma_json_object"]),
    "sources.neotoma.country.site_geometry": frozenset(
        ["neotoma_site_representative_point"]
    ),
    "sources.neotoma.relational.identifiers": frozenset(["source_reference_matches"]),
    "sources.neotoma.resource_catalogue": frozenset(
        ["load_neotoma_resource_catalogue"]
    ),
    "sources.neotoma.resource_catalogue.archive.files": frozenset(
        ["MAX_MANIFEST_BYTES", "encoded_json", "validate_manifest"]
    ),
    "sources.neotoma.resource_catalogue.archive.index": frozenset(
        ["build_download_index"]
    ),
    "sources.neotoma.resource_catalogue.source_projection": frozenset(
        ["same_source_json"]
    ),
    "sources.raa.authority": frozenset(
        ["RaaDensityAuthorityDecision", "capture_raa_authority_snapshot"]
    ),
    "sources.raa.authority_inputs": frozenset(["INPUT_PATHS"]),
    "sources.raa.density_membership": frozenset(["semantic_payload_sha256"]),
    "sources.raa.inventory": frozenset(["decode_source_object", "non_negative_count"]),
    "sources.raa.point_grid.contracts": frozenset(["BOUNDARY", "DISPOSITIONS"]),
    "sources.raa.point_grid.projection": frozenset(["GRID"]),
    "sources.sead.catalog.site_inventory.refresh": frozenset(
        ["refresh_sead_repository_rows"]
    ),
    "sources.sead.evidence.chronology_overlay": frozenset(
        [
            "build_historical_chronology_overlay",
            "is_witnessed_marked_relative",
            "validate_marked_relative_transition",
        ]
    ),
    "sources.sead.evidence.source_relative_overlay": frozenset(
        ["validate_relative_source"]
    ),
    "sources.sead.evidence.normalization.site_context": frozenset(
        ["normalize_sead_rows"]
    ),
}


# Re-exported contracts retain a specific reviewed source owner. All other
# admitted symbols must be defined by their named source module.
_PUBLICATION_REEXPORT_ORIGINS = {
    (
        "sources.sead.acquisition.fetch",
        "parse_optional_int",
    ): "sources.sead.catalog.site_inventory.parse_optional_int",
    (
        "sources.sead.catalog.site_inventory",
        "parse_optional_int",
    ): "sources.sead.catalog.site_inventory.values.parse_optional_int",
    (
        "sources.neotoma.ancillary_store.context_resources",
        "NeotomaContextArchiveBindings",
    ): "sources.neotoma.ancillary_store.context_resources.scope.NeotomaContextArchiveBindings",
    (
        "sources.neotoma.ancillary_store.context_resources",
        "read_neotoma_context_resource_inventory",
    ): "sources.neotoma.ancillary_store.context_resources.metadata.read_neotoma_context_resource_inventory",
    (
        "sources.neotoma.ancillary_store.federation",
        "load_neotoma_ancillary_federation",
    ): "sources.neotoma.ancillary_store.federation.validation.load_neotoma_ancillary_federation",
    (
        "sources.neotoma.ancillary_store.reference_tables",
        "read_neotoma_reference_archive_inventory",
    ): "sources.neotoma.ancillary_store.reference_tables.metadata.read_neotoma_reference_archive_inventory",
    (
        "sources.neotoma.ancillary_store.unit_metadata",
        "read_neotoma_unit_metadata_inventory",
    ): "sources.neotoma.ancillary_store.unit_metadata.metadata.read_neotoma_unit_metadata_inventory",
    (
        "sources.neotoma.capture.linked_resources.ancestry.chain",
        "read_neotoma_taxon_chain_target",
    ): "sources.neotoma.capture.linked_resources.ancestry.chain.reader.read_neotoma_taxon_chain_target",
    (
        "sources.neotoma.resource_catalogue",
        "load_neotoma_resource_catalogue",
    ): "sources.neotoma.resource_catalogue.publication.load_neotoma_resource_catalogue",
}


def _publication_origin_failures(
    source: str, owner: str, *, is_package: bool, symbols: frozenset[str] | None = None
) -> list[str]:
    """Require each admitted name to retain its declared static source owner."""
    prefix = "bijux_pollenomics.collection."
    full_module = prefix + owner
    package = full_module if is_package else full_module.rpartition(".")[0]
    expected = _PUBLICATION_COLLECTION_READS[owner] if symbols is None else symbols
    bindings: dict[str, list[str]] = {name: [] for name in expected}
    failures: list[str] = []

    def inspect_scope(nodes: list[ast.stmt]) -> None:
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if node.name in bindings:
                    bindings[node.name].append(full_module + "." + node.name)
            elif isinstance(node, ast.ImportFrom):
                if any(alias.name == "*" for alias in node.names):
                    failures.append(
                        f"line {node.lineno}: wildcard import in source owner"
                    )
                    continue
                try:
                    origin = (
                        resolve_name("." * node.level + (node.module or ""), package)
                        if node.level
                        else (node.module or "")
                    )
                except ImportError:
                    failures.append(f"line {node.lineno}: invalid relative import")
                    continue
                for alias in node.names:
                    name = alias.asname or alias.name
                    if name in bindings:
                        bindings[name].append(origin + "." + alias.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    name = alias.asname or alias.name.split(".")[0]
                    if name in bindings:
                        bindings[name].append(alias.name)
            elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = (
                    node.targets if isinstance(node, ast.Assign) else [node.target]
                )
                if any(not isinstance(target, ast.Name) for target in targets):
                    failures.append(f"line {node.lineno}: unsupported binding target")
                    continue
                for target in targets:
                    for item in ast.walk(target):
                        if isinstance(item, ast.Name) and item.id in bindings:
                            origin = full_module + "." + item.id
                            if not item.id.isupper():
                                origin += " (assignment)"
                            bindings[item.id].append(origin)
            elif not (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            ):
                # Module-level control flow and dynamic binding require an
                # explicit owner review rather than a partial binding analysis.
                failures.append(
                    f"line {node.lineno}: unsupported module-level statement"
                )

    inspect_scope(ast.parse(source).body)
    for name, observed in bindings.items():
        origin = prefix + _PUBLICATION_REEXPORT_ORIGINS.get(
            (owner, name), owner + "." + name
        )
        if observed != [origin]:
            failures.append(f"{owner}.{name}: expected {origin}, found {observed}")
    return failures


def test_local_reader_rejects_named_acquisition_forwarding() -> None:
    owner = "sources.neotoma.ancillary_store.reference_tables.metadata"
    reader = "read_neotoma_reference_archive_inventory"
    source = (
        "from bijux_pollenomics.collection.sources.sead.acquisition.client "
        "import fetch_sead_rows as fetch\n"
        f"def {reader}(*args):\n    return helper(*args)\n"
        "def helper(*args):\n    return fetch(*args)\n"
    )
    assert _static_acquisition_references(source, owner, reader, is_package=False)
    indirect = source.replace(
        "return helper(*args)", "selected = helper\n    return selected(*args)"
    )
    assert _static_acquisition_references(indirect, owner, reader, is_package=False)
    assert not _static_acquisition_references(
        "from urllib.request import urlopen\ndef unrelated(): return urlopen('x')\n"
        f"def {reader}(): return 1\n",
        owner,
        reader,
        is_package=False,
    )
    approved = (
        "from bijux_pollenomics.collection.sources.sead.acquisition.access "
        "import build_sead_site_access_model as read\n"
        "def normalize_sead_rows(): return read({})\n"
    )
    approved_owner = "sources.sead.evidence.normalization.site_context"
    assert not _static_acquisition_references(
        approved, approved_owner, "normalize_sead_rows", is_package=False
    )
    assert _static_acquisition_references(
        approved, owner, "normalize_sead_rows", is_package=False
    )
    wrong_symbol = approved.replace("build_sead_site_access_model", "fetch_sead_rows")
    assert _static_acquisition_references(
        wrong_symbol, approved_owner, "normalize_sead_rows", is_package=False
    )


def test_relative_overlay_validator_does_not_acquire_sources() -> None:
    owner = "sources.sead.evidence.source_relative_overlay"
    symbol = "validate_relative_source"
    path = DATA_DOWNLOADER_SRC.joinpath(*owner.split(".")).with_suffix(".py")
    text = path.read_text(encoding="utf-8")
    assert _PUBLICATION_COLLECTION_READS[owner] == frozenset({symbol})
    assert not _publication_origin_failures(text, owner, is_package=False)
    assert not _static_acquisition_references(text, owner, symbol, is_package=False)
    injected = (
        "from urllib.request import urlopen\n"
        "def validate_relative_source(*args): return urlopen('https://example.invalid')\n"
    )
    assert _static_acquisition_references(injected, owner, symbol, is_package=False)


def test_qualified_collection_readers_keep_source_owned_origins() -> None:
    failures: list[str] = []
    for owner in _PUBLICATION_COLLECTION_READS:
        path = DATA_DOWNLOADER_SRC.joinpath(*owner.split("."))
        is_package = path.is_dir()
        source = (path / "__init__.py") if is_package else path.with_suffix(".py")
        text = source.read_text(encoding="utf-8")
        failures.extend(
            _publication_origin_failures(text, owner, is_package=is_package)
        )
        for symbol in sorted(_PUBLICATION_COLLECTION_READS[owner]):
            failures.extend(
                _static_acquisition_references(
                    text, owner, symbol, is_package=is_package
                )
            )
    source_origins = set(_PUBLICATION_REEXPORT_ORIGINS.values())
    qualified_targets = {
        target.removeprefix("bijux_pollenomics.collection.")
        for targets in _QUALIFIED_SEAD_SOURCE_EDGES.values()
        for target in targets
    }
    source_origins.update(qualified_targets)
    for origin in sorted(source_origins):
        owner, _, symbol = origin.rpartition(".")
        path = DATA_DOWNLOADER_SRC.joinpath(*owner.split("."))
        is_package = path.is_dir()
        source = (path / "__init__.py") if is_package else path.with_suffix(".py")
        text = source.read_text(encoding="utf-8")
        failures.extend(
            _publication_origin_failures(
                text, owner, is_package=is_package, symbols=frozenset({symbol})
            )
        )
        # The three qualified SEAD entry points form an explicit boundary:
        # their bodies and downstream source-authority graph require a separate
        # owner audit, not a claim from this bounded local-call scan.
        if origin not in qualified_targets:
            failures.extend(
                _static_acquisition_references(
                    text, owner, symbol, is_package=is_package
                )
            )
    assert not failures, "publication reader ownership differs:\n" + "\n".join(failures)


def test_reader_facade_refuses_acquisition_reexport_and_rebinding() -> None:
    owner = "sources.neotoma.ancillary_store.reference_tables"
    genuine = "from .metadata import read_neotoma_reference_archive_inventory"
    attack = "from bijux_pollenomics.collection.sources.sead.acquisition.client import fetch_sead_rows as read_neotoma_reference_archive_inventory"
    assert not _publication_origin_failures(genuine, owner, is_package=True)
    assert _publication_origin_failures(attack, owner, is_package=True)
    assert _publication_origin_failures(
        genuine + "\nread_neotoma_reference_archive_inventory = 0",
        owner,
        is_package=True,
    )
    assert _publication_origin_failures(
        genuine + "\nfrom .publication import *", owner, is_package=True
    )
    assert _publication_origin_failures(
        genuine
        + "\nmatch 1:\n    case 1:\n        read_neotoma_reference_archive_inventory = 0",
        owner,
        is_package=True,
    )
    for control_flow in (
        "for read_neotoma_reference_archive_inventory in (None,):\n    pass",
        "with manager() as read_neotoma_reference_archive_inventory:\n    pass",
        "try:\n    pass\nexcept Exception as read_neotoma_reference_archive_inventory:\n    pass",
        "match 1:\n    case read_neotoma_reference_archive_inventory:\n        pass",
        "read_neotoma_reference_archive_inventory, other = (None, None)",
    ):
        assert _publication_origin_failures(
            genuine + "\n" + control_flow, owner, is_package=True
        )
    terminal = owner + ".metadata"
    symbol = "read_neotoma_reference_archive_inventory"
    assert not _publication_origin_failures(
        f"def {symbol}(): pass", terminal, is_package=False, symbols=frozenset({symbol})
    )
    assert _publication_origin_failures(
        attack, terminal, is_package=False, symbols=frozenset({symbol})
    )


def _cross_boundary_imports(source: str, module: str, *, boundary: str) -> list[str]:
    """Inspect static imports, including relative imports and module re-exports."""
    package = module.rpartition(".")[0]
    failures: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            try:
                owner = (
                    resolve_name("." * node.level + (node.module or ""), package)
                    if node.level
                    else (node.module or "")
                )
            except ImportError:
                failures.append(f"line {node.lineno}: invalid relative import")
                continue
            for alias in node.names:
                target = owner + "." + alias.name
                if boundary == "collection":
                    if target == "bijux_pollenomics.reporting" or target.startswith(
                        "bijux_pollenomics.reporting."
                    ):
                        failures.append(f"line {node.lineno}: {target}")
                elif owner.startswith("bijux_pollenomics.collection."):
                    owner_key = owner.removeprefix("bijux_pollenomics.collection.")
                    if alias.name not in _PUBLICATION_COLLECTION_READS.get(
                        owner_key, ()
                    ):
                        failures.append(f"line {node.lineno}: {target}")
                elif target == "bijux_pollenomics.collection" or target.startswith(
                    "bijux_pollenomics.collection."
                ):
                    failures.append(f"line {node.lineno}: {target}")
        elif isinstance(node, ast.Import):
            blocked = "bijux_pollenomics." + (
                "reporting" if boundary == "collection" else "collection"
            )
            failures.extend(
                f"line {node.lineno}: {alias.name}"
                for alias in node.names
                if alias.name == blocked or alias.name.startswith(blocked + ".")
            )
    return failures


def test_collection_and_publication_import_boundaries_are_separate() -> None:
    failures: list[str] = []
    for root, boundary in (
        (DATA_DOWNLOADER_SRC, "collection"),
        (REPORTING_SRC, "reporting"),
    ):
        for path in root.rglob("*.py"):
            relative = path.relative_to(RUNTIME_SRC)
            module = "bijux_pollenomics." + ".".join(relative.with_suffix("").parts)
            for failure in _cross_boundary_imports(
                path.read_text(encoding="utf-8"), module, boundary=boundary
            ):
                failures.append(f"{path.relative_to(REPO_ROOT)}: {failure}")
    assert not failures, "collection/publication boundary violations:\n" + "\n".join(
        failures
    )


def test_publication_boundary_accepts_readers_and_refuses_acquisition() -> None:
    source = "from bijux_pollenomics.collection.sources.neotoma.client import decode_neotoma_json_object"
    assert (
        _cross_boundary_imports(
            source, "bijux_pollenomics.reporting.map", boundary="reporting"
        )
        == []
    )
    for source in (
        "from bijux_pollenomics.collection.sources.neotoma.client import fetch_neotoma_json",
        "from bijux_pollenomics.collection.sources.sead.acquisition.client import fetch_sead_rows",
        "from bijux_pollenomics.collection.sources.neotoma.client import *",
        "import bijux_pollenomics.collection.sources.neotoma.client",
        "from bijux_pollenomics import collection",
        "from ..collection.sources.neotoma.client import fetch_neotoma_json as read",
    ):
        assert _cross_boundary_imports(
            source, "bijux_pollenomics.reporting.bridge", boundary="reporting"
        )


def test_reexported_forbidden_import_is_checked_at_its_owner() -> None:
    # A publication re-export is allowed only if its defining module passes.
    bridge = (
        "from ..collection.sources.neotoma.client import fetch_neotoma_json as read"
    )
    reader = "from .bridge import read"
    assert _cross_boundary_imports(
        bridge, "bijux_pollenomics.reporting.bridge", boundary="reporting"
    )
    assert (
        _cross_boundary_imports(
            reader, "bijux_pollenomics.reporting.reader", boundary="reporting"
        )
        == []
    )
    assert _cross_boundary_imports(
        "from ..reporting import service",
        "bijux_pollenomics.collection.bridge",
        boundary="collection",
    )
