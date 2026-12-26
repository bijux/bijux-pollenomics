"""Build unambiguous Python module identities from source paths."""

from pathlib import Path


def module_name(source_root: Path, path: Path) -> str:
    """Include package markers and namespace components in canonical names."""
    relative_parts = list(path.relative_to(source_root).with_suffix("").parts)
    if relative_parts[-1] == "__init__":
        relative_parts.pop()
    return ".".join((source_root.name, *relative_parts))


def module_paths(source_root: Path) -> dict[str, Path]:
    """Refuse paths that would overwrite the same canonical module identity."""
    result: dict[str, Path] = {}
    for path in sorted(source_root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        name = module_name(source_root, path)
        if name in result:
            raise ValueError(
                f"ambiguous module identity {name}: {result[name]} and {path}"
            )
        result[name] = path
    for name, path in result.items():
        parent = name.rpartition(".")[0]
        while parent:
            owner = result.get(parent)
            if owner is not None and owner.name != "__init__.py":
                raise ValueError(
                    f"non-package module {parent} shadows descendant {name}: {owner} and {path}"
                )
            parent = parent.rpartition(".")[0]
    return result
