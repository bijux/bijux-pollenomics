"""Reject unexpected transitive axioms in the pairing theorem audit output."""

from __future__ import annotations

from pathlib import Path
import re
import sys

NAME = "Pollenomics.pairingCheck_sound"
ALLOWED = frozenset({"propext", "Quot.sound"})


def check(output: str) -> None:
    """Accept only the declared theorem and its permitted Lean kernel axioms."""
    no_axioms = f"'{NAME}' does not depend on any axioms"
    if output.strip() == no_axioms:
        return
    match = re.fullmatch(
        rf"\s*'{re.escape(NAME)}' depends on axioms:\s*\[([^\]]*)\]\s*", output
    )
    if match is None:
        raise ValueError("Missing or ambiguous pairing theorem axiom audit")
    names = [item.strip() for item in match.group(1).split(",")]
    if not names or any(not name for name in names) or not set(names) <= ALLOWED:
        raise ValueError("Pairing theorem uses an unapproved axiom")


def main() -> None:
    """Validate an exact Lean audit log."""
    if len(sys.argv) != 2:
        raise SystemExit("usage: check_axioms.py AUDIT_LOG")
    check(Path(sys.argv[1]).read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
