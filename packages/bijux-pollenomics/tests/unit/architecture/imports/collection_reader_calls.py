"""Bounded static checks of source-reader acquisition references."""

from __future__ import annotations

import ast
from importlib.util import resolve_name

# These source-qualified calls do not perform acquisition: the first checks
# retained admission, the second builds links, and the third parses a scalar.
# They are confined to the named caller and source symbol, not the module.
_QUALIFIED_SEAD_SOURCE_EDGES = {
    (
        "sources.sead.evidence.chronology_overlay",
        "build_historical_chronology_overlay",
    ): frozenset(
        {
            "bijux_pollenomics.collection.sources.sead.acquisition.governed.validate_governed_sead_admission"
        }
    ),
    (
        "sources.sead.evidence.normalization.site_context",
        "normalize_sead_rows",
    ): frozenset(
        {
            "bijux_pollenomics.collection.sources.sead.acquisition.access.build_sead_site_access_model",
            "bijux_pollenomics.collection.sources.sead.acquisition.fetch.parse_optional_int",
        }
    ),
}


def _static_acquisition_references(
    source: str, owner: str, symbol: str, *, is_package: bool
) -> list[str]:
    """Inspect directly named acquisition references in a local function chain.

    This is a bounded syntax check, not a general call graph or purity proof.
    """
    tree = ast.parse(source)
    module = "bijux_pollenomics.collection." + owner
    package = module if is_package else module.rpartition(".")[0]
    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    if symbol not in functions:
        return []
    aliases: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            try:
                imported = (
                    resolve_name("." * node.level + (node.module or ""), package)
                    if node.level
                    else (node.module or "")
                )
            except ImportError:
                continue
            for alias in node.names:
                if alias.name != "*":
                    aliases.setdefault(alias.asname or alias.name, set()).add(
                        imported + "." + alias.name
                    )
        elif isinstance(node, ast.Import):
            for alias in node.names:
                key = alias.asname or alias.name.split(".")[0]
                aliases.setdefault(key, set()).add(alias.name if alias.asname else key)

    def dotted(node: ast.AST) -> set[str]:
        if isinstance(node, ast.Name):
            return aliases.get(node.id, {node.id})
        if isinstance(node, ast.Attribute):
            return {parent + "." + node.attr for parent in dotted(node.value)}
        return set()

    def acquisition(name: str) -> bool:
        return (
            ".collection." in name
            and (".acquisition." in name or name.endswith(".acquisition"))
        ) or name in {
            "bijux_pollenomics.core.http.fetch_binary",
            "bijux_pollenomics.core.http.fetch_text",
            "bijux_pollenomics.core.http.fetch_text_once",
            "bijux_pollenomics.core.http.fetch_json",
            "urllib.request.urlopen",
        }

    pending = [symbol]
    visited: set[str] = set()
    failures: list[str] = []
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        for node in ast.walk(functions[name]):
            if isinstance(node, (ast.Name, ast.Attribute)):
                for target in sorted(dotted(node)):
                    if acquisition(
                        target
                    ) and target not in _QUALIFIED_SEAD_SOURCE_EDGES.get(
                        (owner, name), ()
                    ):
                        failures.append(
                            f"{owner}.{name}: acquisition reference {target}"
                        )
            if (
                isinstance(node, ast.Name)
                and isinstance(node.ctx, ast.Load)
                and node.id in functions
                and node.id not in visited
            ):
                pending.append(node.id)
    return failures
