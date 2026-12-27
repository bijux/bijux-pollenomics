"""Models results for the LRA engine."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.forward_buffers import (
    ImmutableBufferViews,
    immutable_float_storage,
)
from bijux_pollenomics_lra.models.validation import vector
from bijux_pollenomics_lra.optimization.solver import OptimizationResult
from bijux_pollenomics_lra.provenance.manifest import RunManifest


@dataclass(slots=True)
class RevealsResult:
    """Regional reconstruction table, K factors, optional draws, and provenance."""

    table: pd.DataFrame
    deposition: pd.Series
    manifest: RunManifest
    samples: np.ndarray | None = None
    _content_identity: str | None = field(default=None, init=False, repr=False)

    def __setattr__(self, name: str, value: object) -> None:
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be replaced")
        object.__setattr__(self, name, value)

    def __delattr__(self, name: str) -> None:
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be deleted")
        object.__delattr__(self, name)

    def write(self, directory: str | Path, *, allow_unverified: bool = False) -> Path:
        """Write a complete artifact bundle."""
        from bijux_pollenomics_lra.outputs.serialization import write_reveals_result

        return write_reveals_result(self, directory, allow_unverified=allow_unverified)


@dataclass(slots=True)
class LoveResult:
    """Normalised local reconstruction result."""

    method: str
    cover: Mapping[str, pd.DataFrame]
    manifest: RunManifest
    pollen_percentages: Mapping[str, pd.DataFrame] = field(default_factory=dict)
    outlier: pd.Series | None = None
    outlier_quantile: pd.Series | None = None
    objective_values: pd.DataFrame | None = None
    diagnostics: list[OptimizationResult] = field(default_factory=list)
    samples: Mapping[str, np.ndarray] = field(default_factory=dict)
    auxiliary: Mapping[str, Any] = field(default_factory=dict)
    _content_identity: str | None = field(default=None, init=False, repr=False)

    def __setattr__(self, name: str, value: object) -> None:
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be replaced")
        object.__setattr__(self, name, value)

    def __delattr__(self, name: str) -> None:
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be deleted")
        object.__delattr__(self, name)

    def write(self, directory: str | Path, *, allow_unverified: bool = False) -> Path:
        """Write a complete artifact bundle."""
        from bijux_pollenomics_lra.outputs.serialization import write_love_result

        return write_love_result(self, directory, allow_unverified=allow_unverified)


@dataclass(slots=True)
class LRAResult:
    """One paired regional and local LRA reconstruction."""

    regional: RevealsResult
    local: LoveResult
    manifest: RunManifest
    _content_identity: str | None = field(default=None, init=False, repr=False)

    def __setattr__(self, name: str, value: object) -> None:
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be replaced")
        object.__setattr__(self, name, value)

    def __delattr__(self, name: str) -> None:
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be deleted")
        object.__delattr__(self, name)

    def write(self, directory: str | Path, *, allow_unverified: bool = False) -> Path:
        """Write regional, local, and parent manifests."""
        from bijux_pollenomics_lra.outputs.serialization import write_lra_result

        return write_lra_result(self, directory, allow_unverified=allow_unverified)


@dataclass(slots=True)
class LRASeriesResult:
    """A coordinate-keyed sequence of paired LRA reconstructions."""

    runs: Mapping[str, LRAResult]
    manifest: RunManifest
    _content_identity: str | None = field(default=None, init=False, repr=False)

    def __setattr__(self, name: str, value: object) -> None:
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be replaced")
        object.__setattr__(self, name, value)

    def __delattr__(self, name: str) -> None:
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be deleted")
        object.__delattr__(self, name)

    def write(self, directory: str | Path, *, allow_unverified: bool = False) -> Path:
        from bijux_pollenomics_lra.outputs.serialization import (
            write_lra_series_result,
        )

        return write_lra_series_result(
            self, directory, allow_unverified=allow_unverified
        )


@dataclass(frozen=True, slots=True)
class ForwardResult(ImmutableBufferViews):
    """Pollen prediction and inspectable unnormalized deposition contributions."""

    _buffer_fields = frozenset(
        (
            "pollen_fraction",
            "local_deposition",
            "regional_deposition",
            "total_deposition",
        )
    )

    pollen_fraction: np.ndarray
    local_deposition: np.ndarray
    regional_deposition: np.ndarray
    total_deposition: np.ndarray
    method_profile: str = "disqover-0.9.14-homogeneous-local-forward"

    def __post_init__(self) -> None:
        """Bind immutable components and refuse incompatible numerical evidence."""
        names = (
            "pollen_fraction",
            "local_deposition",
            "regional_deposition",
            "total_deposition",
        )
        arrays = [vector(getattr(self, name), name, nonnegative=True) for name in names]
        pollen, local, regional, total = arrays
        if any(array.shape != pollen.shape for array in arrays):
            raise ValidationError("Forward result taxon dimensions must match")
        if not isinstance(self.method_profile, str) or not self.method_profile.strip():
            raise ValidationError("Forward result requires a method profile")
        # The exact two-taxon owner rounds each component independently. A few
        # binary64 ulps accommodate this without accepting different predictions.
        tolerance = 8 * np.finfo(float).eps
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            expected_total = local + regional
            if not np.isfinite(expected_total).all() or not np.allclose(
                total, expected_total, rtol=tolerance, atol=0
            ):
                raise ValidationError("Forward result deposition components disagree")
            maximum = float(total.max())
            if maximum <= 0:
                raise ValidationError(
                    "Forward result requires positive deposition mass"
                )
            scaled = total / maximum
            expected_pollen = scaled / scaled.sum()
            if not np.allclose(pollen, expected_pollen, rtol=tolerance, atol=0):
                raise ValidationError("Forward result pollen fractions disagree")
        for name, array in zip(names, arrays, strict=True):
            object.__setattr__(self, name, immutable_float_storage(array))
        object.__setattr__(self, "_buffers_sealed", True)


@dataclass(slots=True)
class MultisiteRevealsResult:
    """Publication profile estimates with site support and source limitations.

    Cover and SE are fractions; absent site/bin support is masked NaN. Negative
    source variance yields NaN SE and explicit diagnostics, never clipped SE.
    """

    cover: pd.DataFrame
    standard_error: pd.DataFrame
    site_cover: Mapping[str, pd.DataFrame]
    site_standard_error: Mapping[str, pd.DataFrame]
    site_count: pd.Series
    availability: pd.DataFrame
    deposition: Mapping[str, pd.DataFrame]
    bootstrap_indices: Mapping[str, np.ndarray]
    regional_cover_draws: Mapping[str, np.ndarray]
    site_ids: tuple[str, ...]
    bin_ids: tuple[str, ...]
    bin_bounds_bp: tuple[tuple[float, float], ...]
    taxon_ids: tuple[str, ...]
    diagnostics: list[dict[str, object]]
    manifest: RunManifest
    regional_parameter_sha256: str | None = None
    _content_identity: str | None = field(default=None, init=False, repr=False)

    def __setattr__(self, name: str, value: object) -> None:
        """Keep the producer's parameter identity fixed after construction."""
        if name == "regional_parameter_sha256" and hasattr(self, name):
            raise AttributeError("Regional parameter identity cannot be replaced")
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be replaced")
        object.__setattr__(self, name, value)

    def __delattr__(self, name: str) -> None:
        """Keep the producer's parameter identity present for publication."""
        if name == "regional_parameter_sha256":
            raise AttributeError("Regional parameter identity cannot be deleted")
        if name == "_content_identity" and getattr(self, name, None) is not None:
            raise AttributeError("Computation content identity cannot be deleted")
        object.__delattr__(self, name)

    def write(self, directory: str | Path) -> Path:
        """Write producer-sealed results; manual or replaced objects are unverified."""
        from bijux_pollenomics_lra.outputs.publication import write_multisite_result

        return write_multisite_result(self, directory)


@dataclass(frozen=True, slots=True)
class PreparedForwardInputs:
    """Independent read-only numerical inputs; no observed target outcomes."""

    taxa: tuple[str, ...]
    local_k: np.ndarray
    terrestrial_fraction: np.ndarray
    ppe: np.ndarray
    regional_deposition: np.ndarray
    regional_cover: np.ndarray
    full_k: np.ndarray
    full_terrestrial_fraction: np.ndarray
    ring_bounds_m: np.ndarray
    regional_cutoff_m: float
    local_basin_diameter_m: float
    distance_weighting: str
    regional_cover_profile: str
    preparation_profile: str
    method_profile: str = "disqover-0.9.14-homogeneous-local-forward"
    geometry_profile: str = "circular-shore-contiguous-v1"
    kernel_basin_type: str = "peatland"
    wind_speed_m_s: float = 3.0
    deposition_units: str = "relative-kernel-mass"
