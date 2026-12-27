"""Provenance manifest for the LRA engine."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
import importlib.metadata
import json
from pathlib import Path
import platform
from typing import Any

from bijux_pollenomics_lra.provenance.identity import _canonical, sha256_object
from bijux_pollenomics_lra.provenance.parameter_contract import capture_parameters
from bijux_pollenomics_lra.provenance.snapshot import snapshot_mapping
from bijux_pollenomics_lra.provenance.typed_identity import (
    TYPED_IDENTITY_VERSION,
    TypedIdentityError,
    typed_sha256_object,
)
from bijux_pollenomics_lra.version import (
    COMPATIBILITY_MODE,
    NUMERICAL_BACKEND,
    REFERENCE_ARCHIVE_SHA256,
    REFERENCE_PACKAGE,
    REFERENCE_VERSION,
    __version__,
)

SEED_CONTRACT = "numpy-entropy-snapshot-v1"
ManifestSeed = int | list[int | str] | tuple[int | str, ...] | None


@lru_cache(maxsize=3)
def _version_or_unknown(distribution: str) -> str:
    """Read each runtime dependency once in an immutable worker environment."""
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


@dataclass(frozen=True, slots=True)
class RunManifest:
    """Machine-readable provenance for one model execution."""

    algorithm: str
    parameters: Mapping[str, Any]
    inputs: Mapping[str, str]
    stochastic: bool
    seed: ManifestSeed
    compatibility_mode: str = COMPATIBILITY_MODE
    package: str = "bijux-pollenomics-lra"
    package_version: str = __version__
    reference_package: str = REFERENCE_PACKAGE
    reference_version: str = REFERENCE_VERSION
    reference_archive_sha256: str = REFERENCE_ARCHIVE_SHA256
    schema_version: str = "1.0.0"
    generated_at_utc: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    runtime: Mapping[str, str] = field(
        default_factory=lambda: {
            "numerical_backend": NUMERICAL_BACKEND,
            "python": platform.python_version(),
            "numpy": _version_or_unknown("numpy"),
            "scipy": _version_or_unknown("scipy"),
            "pandas": _version_or_unknown("pandas"),
            "platform": platform.platform(),
        }
    )

    def __post_init__(self) -> None:
        """Capture metadata independently of caller and returned containers."""
        object.__setattr__(self, "parameters", capture_parameters(self.parameters))
        if type(self.stochastic) is not bool:
            raise TypeError("Manifest stochastic declaration must be Boolean")
        seed = _canonical(self.seed)
        # Existing configurations admit scalar and sequence entropy. Retain
        # their legacy JSON value while detaching a sequence from its caller.
        object.__setattr__(
            self, "seed", tuple(seed) if isinstance(seed, list) else seed
        )
        for name in ("parameters", "inputs", "runtime"):
            value = getattr(self, name)
            if not isinstance(value, Mapping) or any(
                type(key) is not str for key in value
            ):
                raise TypeError(f"Manifest {name} requires string mapping keys")
            object.__setattr__(self, name, snapshot_mapping(_canonical(value)))

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible manifest."""
        return {key: _canonical(value) for key, value in asdict(self).items()}

    def scientific_identity(self) -> dict[str, Any]:
        """Stable run content excluding only the operational creation timestamp.

        Runtime versions remain included because numeric backend changes matter.
        Parent workflows hash this view to avoid timestamps entering identity.
        """
        identity = self.as_dict()
        identity.pop("generated_at_utc")
        return identity

    def write(self, path: str | Path) -> Path:
        """Write indented JSON."""
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(self.as_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return destination


def build_manifest(
    algorithm: str,
    parameters: Mapping[str, Any],
    inputs: Mapping[str, Any],
    *,
    stochastic: bool,
    seed: ManifestSeed,
    seed_contract: str | None = None,
) -> RunManifest:
    """Build immutable provenance with finite, string-keyed parameters.

    Legacy input identities retain their existing encoding. Generated metadata
    names are reserved even when their corresponding optional input is absent.
    """
    manifest_parameters = capture_parameters(parameters)
    if type(stochastic) is not bool:
        raise TypeError("Manifest stochastic declaration must be Boolean")
    for reserved in ("typed_input_identity", "seed_contract"):
        if reserved in manifest_parameters:
            raise ValueError(f"{reserved} is reserved for manifest generation")
    if any(type(name) is not str for name in inputs):
        raise TypeError("Manifest input names must be strings")
    if inputs:
        digests: dict[str, str] = {}
        refusals: dict[str, str] = {}
        for name, value in inputs.items():
            try:
                digests[name] = typed_sha256_object(value)
            except TypedIdentityError as error:
                refusals[name] = str(error)
        manifest_parameters["typed_input_identity"] = {
            "version": TYPED_IDENTITY_VERSION,
            "digests": digests,
            "refusals": refusals,
        }
    if seed_contract is not None:
        if type(seed_contract) is not str:
            raise TypeError("Manifest seed contract must be a string")
        manifest_parameters["seed_contract"] = seed_contract
    return RunManifest(
        algorithm=algorithm,
        parameters=manifest_parameters,
        inputs={name: sha256_object(value) for name, value in inputs.items()},
        stochastic=stochastic,
        seed=_canonical(seed),
    )
