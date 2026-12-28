"""Bind private country projection to the maintained boundary authority."""

from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.country.decisions import (
    build_neotoma_site_country_decisions,
)
from bijux_pollenomics.collection.sources.neotoma.production.execution_api import (
    _load_validated_boundary_authority,
)
from bijux_pollenomics.collection.sources.neotoma.production.models import (
    _BoundaryAuthority,
)
from bijux_pollenomics.collection.sources.neotoma.relational.country import (
    country_attribution,
)

_TOKEN = object()


def _fingerprint(value: dict[str, dict[str, object]]) -> str:
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    return sha256(encoded).hexdigest()


class CountryBoundary:
    """A separately pinned boundary source; it does not authorize site use."""

    def __init__(
        self, root: Path, authority: _BoundaryAuthority, *, _token: object
    ) -> None:
        """Keep only a boundary loaded through the validated capture owner."""
        if _token is not _TOKEN:
            raise ValueError(
                "Boundary context must come from validated source evidence"
            )
        self._root = root
        self._authority = authority
        self._fingerprint = _fingerprint(authority.boundaries)

    @classmethod
    def capture(cls, root: Path, expected_authority_id: str) -> CountryBoundary:
        """Load the maintained boundary authority and bind its declared identity."""
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Boundary root must be an ordinary directory")
        root = root.resolve(strict=True)
        authority = _load_validated_boundary_authority(root)
        if authority.authority_id != expected_authority_id:
            raise ValueError("Boundary authority differs from the trusted identity")
        return cls(root, authority, _token=_TOKEN)

    def assert_unchanged(self) -> None:
        """Recheck both the on-disk authority and the captured in-memory values."""
        current = _load_validated_boundary_authority(self._root)
        if (
            current != self._authority
            or _fingerprint(self._authority.boundaries) != self._fingerprint
        ):
            raise ValueError("Boundary authority changed during country projection")

    @property
    def authority_id(self) -> str:
        """Return the separately validated boundary evidence identity."""
        return self._authority.authority_id

    def project(self, site: dict[str, Any]) -> dict[str, Any]:
        """Return the source-qualified country disposition, never coordinates."""
        if _fingerprint(self._authority.boundaries) != self._fingerprint:
            raise ValueError("Captured boundary values changed")
        identity = site.get("siteid")
        if type(identity) is not int or identity <= 0:
            raise ValueError("Public source site identity is invalid")
        decision = build_neotoma_site_country_decisions(
            (site,),
            self._authority.boundaries,
            boundary_artifact_digest=self._authority.artifact_digest,
            boundary_version=self._authority.version,
        )[str(identity)]
        if _fingerprint(self._authority.boundaries) != self._fingerprint:
            raise ValueError("Captured boundary values changed during projection")
        result = asdict(country_attribution(decision))
        return {
            key: result[key]
            for key in (
                "final_country_code",
                "decision_status",
                "decision_method",
                "ambiguity_reason",
                "refusal_reason",
                "boundary_artifact_digest",
                "boundary_version",
                "source_vs_derived_comparison",
            )
        } | {"boundary_authority_id": self._authority.authority_id}
