"""Assertions for the owned callback publication boundary."""

from hashlib import sha256
from pathlib import Path


def assert_owned_candidate(candidate: Path, final: Path) -> None:
    """Require an external, destination-bound private callback candidate."""
    assert isinstance(candidate, Path)
    assert candidate.name == "candidate"
    assert candidate.parent.name.startswith("publication-")
    assert (
        candidate.parent.parent.name
        == sha256(str(final.absolute()).encode("utf-8")).hexdigest()
    )
    assert candidate.parent.parent.parent.name == "collection-publication"
    assert not candidate.is_relative_to(final.absolute())
