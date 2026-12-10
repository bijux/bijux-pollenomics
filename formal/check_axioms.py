"""Reject unexpected transitive axioms in the pairing theorem audit output."""

from __future__ import annotations

import re
import sys
from pathlib import Path

NAME = "Pollenomics.pairingCheck_sound"
ALLOWED = frozenset({"propext", "Quot.sound"})


def check(output: str, name: str = NAME) -> None:
    """Accept only the declared theorem and its permitted Lean kernel axioms."""
    no_axioms = f"'{name}' does not depend on any axioms"
    if output.strip() == no_axioms:
        return
    match = re.fullmatch(
        rf"\s*'{re.escape(name)}' depends on axioms:\s*\[([^\]]*)\]\s*", output
    )
    if match is None:
        raise ValueError("Missing or ambiguous pairing theorem axiom audit")
    names = [item.strip() for item in match.group(1).split(",")]
    if not names or any(not name for name in names) or not set(names) <= ALLOWED:
        raise ValueError("Pairing theorem uses an unapproved axiom")


def main() -> None:
    """Validate an exact Lean audit log."""
    if len(sys.argv) not in (2, 3):
        raise SystemExit("usage: check_axioms.py AUDIT_LOG [THEOREM]")
    check(
        Path(sys.argv[1]).read_text(encoding="utf-8"),
        sys.argv[2] if len(sys.argv) == 3 else NAME,
    )


if __name__ == "__main__":
    main()
