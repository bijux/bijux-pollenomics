"""Run the first-party source and declared dependency audits."""

import argparse
from pathlib import Path

from bijux_pollenomics.architecture.dependencies import (
    find_forbidden_distribution_imports,
    find_package_import_cycles,
)

from .declared import audit_declared_dependencies


def main() -> int:
    """Report potential forbidden workspace edges without evaluating markers."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument(
        "--workspace",
        action="store_true",
        help="also check source imports and eager cycles",
    )
    args = parser.parse_args()
    source_violations = (
        find_forbidden_distribution_imports(args.repository) if args.workspace else ()
    )
    cycles = (
        find_package_import_cycles(
            args.repository / "packages/bijux-pollenomics/src/bijux_pollenomics"
        )
        if args.workspace
        else ()
    )
    violations = audit_declared_dependencies(args.repository)
    for source_violation in source_violations:
        print(
            f"{source_violation.source_path}:{source_violation.line}: "
            f"forbidden import {source_violation.importee}"
        )
    for cycle in cycles:
        print("eager import cycle component: " + ", ".join(cycle.modules))
    for item in violations:
        print(
            f"{item.source_distribution} -> {item.target_distribution}: "
            f"{item.kind}; requirement={item.requirement!r}; "
            f"marker={item.marker!r}; via={item.via_extra!r}; "
            f"activation_marker={item.activation_marker!r}"
            + (
                f"; activation_requirements={item.activation_requirements!r}"
                if item.activation_requirements
                else ""
            )
        )
    if args.workspace:
        print(
            f"workspace dependency audit: {len(source_violations)} forbidden imports, "
            f"{len(cycles)} eager cycles, {len(violations)} declared violations"
        )
    return 1 if source_violations or cycles or violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
