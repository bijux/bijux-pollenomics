"""Keep the REVEALS paper's calculation and source roles distinct."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
SPEC = importlib.util.spec_from_file_location(
    "paper_evidence_verifier", ROOT / "reports/exports/papers/verify.py"
)
assert SPEC is not None and SPEC.loader is not None
VERIFIER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFIER)


@pytest.mark.parametrize("role", ["historical production", "measured vegetation"])
@pytest.mark.parametrize("reference", ["sugita-2007a", "archived-model-output"])
def test_source_role_cannot_promote_a_citation_or_calculation(
    role: str, reference: str
) -> None:
    source = (ROOT / "reports/science/reveals-theory-paper.md").read_bytes()
    replacement = ("| " + role + " | Not established | none |").encode()
    assert replacement in source
    source = source.replace(
        replacement,
        replacement.replace(
            b"Not established | none", f"Established | {reference}".encode()
        ),
    )
    with pytest.raises(ValueError, match="REVEALS evidence roles"):
        VERIFIER.verify_reveals_evidence_roles(source)


def test_scoped_paper_roles_are_present() -> None:
    source = (ROOT / "reports/science/reveals-theory-paper.md").read_bytes()
    VERIFIER.verify_reveals_evidence_roles(source)
