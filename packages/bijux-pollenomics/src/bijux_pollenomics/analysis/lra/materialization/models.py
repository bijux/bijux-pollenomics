"""Immutable source and output identities for the admission audit."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path

from bijux_pollenomics.evidence.source_custody import SourceRow, canonical_bytes

__all__ = ["AdmissionReport", "SourceRow", "canonical_bytes", "producer_identity"]


@dataclass(frozen=True)
class AdmissionReport:
    """An accounting projection, never an accepted scientific reconstruction."""

    output_directory: Path
    manifest_sha256: str
    available_samples: int
    selected_samples: int
    available_observations: int
    selected_observations: int


def producer_identity() -> dict[str, object]:
    """Conservatively bind all host Python implementation bytes used by the audit."""
    root = Path(__file__).resolve().parents[3]
    records = [
        {
            "path": path.relative_to(root).as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in sorted(root.rglob("*.py"))
    ]
    return {
        "scope": "bijux_pollenomics_python_package",
        "files": records,
        "sha256": hashlib.sha256(canonical_bytes(records)).hexdigest(),
    }
