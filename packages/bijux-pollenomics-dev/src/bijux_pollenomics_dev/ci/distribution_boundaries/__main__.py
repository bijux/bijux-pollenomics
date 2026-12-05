"""Run the declared first-party dependency audit against a checkout."""

import argparse
from pathlib import Path

from .declared import audit_declared_dependencies


def main() -> int:
    """Report potential forbidden workspace edges without evaluating markers."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    violations = audit_declared_dependencies(args.repository)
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
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
