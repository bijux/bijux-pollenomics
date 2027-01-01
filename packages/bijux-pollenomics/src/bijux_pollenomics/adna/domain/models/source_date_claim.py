"""Source-owned intervals retained when sample dates are merged."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class AdnaSourceDateClaim:
    """An admitted BP interval associated with the source dataset membership."""

    younger_bp: int
    older_bp: int
    datasets: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "younger_bp": self.younger_bp,
            "older_bp": self.older_bp,
            "datasets": list(self.datasets),
        }


# Preserve the original import path used by serialized sample records.
AdnaSourceDateClaim.__module__ = "bijux_pollenomics.adna.domain.models.samples"
