"""Models configuration for the LRA engine."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum, StrEnum
from typing import Any

import numpy as np

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.spatial_support import RadialSupportContract
from bijux_pollenomics_lra.models.validation import (
    DEFAULT_FALL_SPEED_PROFILE,
    LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
    exact_partition_diameter,
    fall_speed_bounds,
    finite_number,
    integer,
    scalar,
)


class BasinType(StrEnum):
    """Supported pollen-basin deposition geometries."""

    LAKE = "lake"
    PEATLAND = "peatland"


class DistanceWeighting(StrEnum):
    """Distance-weighting models available in the source implementation."""

    LSM_UNSTABLE = "lsm unstable"
    LSM_UNSTABLE_LOW = "lsm unstable low"
    GPM_NEUTRAL = "gpm neutral"
    GPM_UNSTABLE = "gpm unstable"
    ONE_OVER_D = "1overd"


class LoveMethod(StrEnum):
    """Available LOVE reconstruction formulations."""

    ANALYTICAL = "analytical"
    OPTIMIZED = "optimized"


class OptimizedLoveProfile(StrEnum):
    """Distinguish the source wrapper from dimension-preserving ring equations."""

    DISQOVER_SOURCE = "disqover-0.9.14-source"
    RING_TAXON_PRESERVING = "ring-taxon-preserving"
    ORDERED_RADIAL_PARTITION = "ordered-radial-partition-v1"


class RevealsDrawPrecision(StrEnum):
    """Choose source-compatible or unrounded regional realizations."""

    SOURCE_ROUNDED = "disqover-rounded-v1"
    UNROUNDED = "unrounded-v1"


def _enum_value(value: str | Enum, enum: type[Enum], name: str) -> str:
    raw = value.value if isinstance(value, Enum) else str(value).strip().lower()
    allowed = {member.value for member in enum}
    if raw not in allowed:
        raise ValidationError(f"{name} must be one of {sorted(allowed)}")
    return raw


def _boolean(value: object, name: str) -> bool:
    if not isinstance(value, (bool, np.bool_)):
        raise ValidationError(f"{name} must be boolean")
    return bool(value)


SOURCE_LOCAL_DRAW_PROFILE = "source-per-ring-v1"
SHARED_LOCAL_DRAW_PROFILE = "shared-local-repeat-v1"
SOURCE_OPTIMIZED_OUTPUT = "source-compatible-v1"
UNROUNDED_OPTIMIZED_OUTPUT = "unrounded-v1"
SOURCE_ANALYTICAL_DEPOSITION = "source-compatible-v1"
FINITE_ANALYTICAL_DEPOSITION = "finite-positive-v1"
PARTITIONED_ANALYTICAL_DEPOSITION = "ordered-radial-partition-v1"


def _optimized_output_policy(value: str) -> None:
    if type(value) is not str or value not in (
        SOURCE_OPTIMIZED_OUTPUT,
        UNROUNDED_OPTIMIZED_OUTPUT,
    ):
        raise ValidationError("Unknown optimized output precision policy")


def _local_draw_profile(value: str) -> None:
    if type(value) is not str or value not in {
        SOURCE_LOCAL_DRAW_PROFILE,
        SHARED_LOCAL_DRAW_PROFILE,
    }:
        raise ValidationError("Unknown analytical local draw profile")


def _analytical_deposition_profile(value: str) -> None:
    if type(value) is not str or value not in {
        SOURCE_ANALYTICAL_DEPOSITION,
        FINITE_ANALYTICAL_DEPOSITION,
        PARTITIONED_ANALYTICAL_DEPOSITION,
    }:
        raise ValidationError("Unknown analytical deposition profile")


def _cover_policy(value: str) -> None:
    if value not in ("clip-and-renormalize", "source-raw"):
        raise ValidationError(
            "analytical_cover_policy must be clip-and-renormalize or source-raw"
        )


def _normalized_seed(value: Any) -> Any:
    """Capture supported entropy without retaining mutable caller-owned sequences."""
    if value is None:
        return None
    if isinstance(value, (list, tuple, np.ndarray)):
        if isinstance(value, np.ndarray) and value.ndim > 1:
            raise ValidationError("seed must not contain nested entropy")
        if (not isinstance(value, np.ndarray) or value.ndim == 1) and any(
            not np.isscalar(item) for item in value
        ):
            raise ValidationError("seed must not contain nested entropy")
    normalized_integer = integer(value, "seed", minimum=0)
    if not isinstance(value, (list, tuple, np.ndarray)) and not np.isscalar(value):
        return normalized_integer
    if isinstance(value, np.ndarray) and value.ndim == 0:
        value = value.item()
    try:
        np.random.SeedSequence(value)
    except (TypeError, ValueError, OverflowError):
        raw = scalar(value, "seed")
        try:
            exact = Decimal(raw) if isinstance(raw, str) else raw
            normalized = int(exact)
            if normalized < 0 or exact != normalized:
                raise ValueError("seed is not an exact nonnegative integer")
        except (InvalidOperation, TypeError, ValueError, OverflowError) as error:
            raise ValidationError(
                "seed must represent an exact nonnegative integer"
            ) from error
        return normalized
    if isinstance(value, (list, tuple, np.ndarray)):
        return tuple(value)
    return value


def _seed_for_export(seed: Any) -> Any:
    """Keep the legacy JSON sequence representation without exposing config state."""
    return list(seed) if isinstance(seed, tuple) else seed


@dataclass(frozen=True, slots=True)
class RevealsConfig:
    """Configuration for a regional REVEALS reconstruction."""

    basin_type: BasinType | str
    basin_diameter_m: int
    distance_weighting: DistanceWeighting | str = DistanceWeighting.LSM_UNSTABLE
    iterations: int = 1000
    region_cutoff_m: float = 100_000
    stochastic: bool = True
    seed: int | None = None
    retain_samples: bool = False
    fall_speed_profile: str = DEFAULT_FALL_SPEED_PROFILE
    draw_precision: RevealsDrawPrecision | str = RevealsDrawPrecision.SOURCE_ROUNDED

    def __post_init__(self) -> None:
        """Validate regional sampling and integration support."""
        basin_type = _enum_value(self.basin_type, BasinType, "basin_type")
        method = _enum_value(
            self.distance_weighting, DistanceWeighting, "distance_weighting"
        )
        fall_speed_bounds(self.fall_speed_profile, method)
        diameter = integer(self.basin_diameter_m, "basin_diameter_m", minimum=10)
        iterations = integer(self.iterations, "iterations")
        cutoff = finite_number(
            self.region_cutoff_m,
            "region_cutoff_m",
            minimum=0,
            strict_minimum=True,
        )
        if diameter / 2 > cutoff:
            raise ValidationError("Basin radius cannot exceed region_cutoff_m")
        object.__setattr__(self, "seed", _normalized_seed(self.seed))
        stochastic = _boolean(self.stochastic, "stochastic")
        retain_samples = _boolean(self.retain_samples, "retain_samples")
        draw_precision = _enum_value(
            self.draw_precision, RevealsDrawPrecision, "draw_precision"
        )
        object.__setattr__(self, "basin_type", basin_type)
        object.__setattr__(self, "distance_weighting", method)
        object.__setattr__(self, "basin_diameter_m", diameter)
        object.__setattr__(self, "iterations", iterations)
        object.__setattr__(self, "region_cutoff_m", cutoff)
        object.__setattr__(self, "stochastic", stochastic)
        object.__setattr__(self, "retain_samples", retain_samples)
        object.__setattr__(self, "draw_precision", draw_precision)

    def as_dict(self) -> dict[str, object]:
        """Return JSON-compatible settings."""
        return {
            "basin_type": self.basin_type,
            "basin_diameter_m": self.basin_diameter_m,
            "distance_weighting": self.distance_weighting,
            "iterations": self.iterations,
            "region_cutoff_m": self.region_cutoff_m,
            "stochastic": self.stochastic,
            "seed": _seed_for_export(self.seed),
            "retain_samples": self.retain_samples,
            "fall_speed_profile": self.fall_speed_profile,
            **(
                {"draw_precision": self.draw_precision}
                if self.draw_precision != RevealsDrawPrecision.SOURCE_ROUNDED.value
                else {}
            ),
        }


@dataclass(frozen=True, slots=True)
class LoveConfig:
    """Configuration for analytical or optimized local reconstruction."""

    method: LoveMethod | str
    regional_basin_type: BasinType | str
    regional_basin_diameter_m: int
    local_basin_diameter_m: float
    max_ring: int
    distance_weighting: DistanceWeighting | str = DistanceWeighting.LSM_UNSTABLE
    repeats: int = 100
    stochastic: bool = True
    seed: int | None = None
    retain_samples: bool = False
    ppe_error: bool = True
    optimizer_iterations: int = 200
    optimizer_max_evaluations: int | None = None
    optimizer_tolerance: float = 0.01
    fall_speed_profile: str = DEFAULT_FALL_SPEED_PROFILE
    optimized_profile: OptimizedLoveProfile | str = OptimizedLoveProfile.DISQOVER_SOURCE
    optimizer_backend: str = "scipy.differential_evolution"
    analytical_cover_policy: str = "clip-and-renormalize"
    local_draw_profile: str = SOURCE_LOCAL_DRAW_PROFILE
    optimized_output_policy: str = SOURCE_OPTIMIZED_OUTPUT
    ring_identity_profile: str = "legacy-radius-v1"
    analytical_deposition_profile: str = SOURCE_ANALYTICAL_DEPOSITION

    def __post_init__(self) -> None:
        """Validate the selected local reconstruction profile."""
        method = _enum_value(self.method, LoveMethod, "method")
        _cover_policy(self.analytical_cover_policy)
        _local_draw_profile(self.local_draw_profile)
        _analytical_deposition_profile(self.analytical_deposition_profile)
        _optimized_output_policy(self.optimized_output_policy)
        if (
            method != LoveMethod.ANALYTICAL.value
            and self.analytical_deposition_profile != SOURCE_ANALYTICAL_DEPOSITION
        ):
            raise ValidationError(
                "Analytical deposition profile requires analytical LOVE"
            )
        if (
            method != LoveMethod.OPTIMIZED.value
            and self.optimized_output_policy != SOURCE_OPTIMIZED_OUTPUT
        ):
            raise ValidationError("Unrounded optimized output requires optimized LOVE")
        if type(
            self.ring_identity_profile
        ) is not str or self.ring_identity_profile not in {
            "legacy-radius-v1",
            "ordered-ring-id-v1",
        }:
            raise ValidationError("Unknown LOVE ring identity profile")
        if (
            method != LoveMethod.ANALYTICAL.value
            and self.local_draw_profile != SOURCE_LOCAL_DRAW_PROFILE
        ):
            raise ValidationError("Shared local draws require analytical LOVE")
        optimized_profile = _enum_value(
            self.optimized_profile, OptimizedLoveProfile, "optimized_profile"
        )
        if (
            method != LoveMethod.OPTIMIZED.value
            and optimized_profile != OptimizedLoveProfile.DISQOVER_SOURCE.value
        ):
            raise ValidationError("optimized_profile requires optimized LOVE")
        if self.optimizer_backend not in {
            "scipy.differential_evolution",
            "scipy.slsqp-simplex-uniform",
        }:
            raise ValidationError("Unknown optimized LOVE optimizer backend")
        if self.optimizer_backend == "scipy.slsqp-simplex-uniform" and (
            method != LoveMethod.OPTIMIZED.value
            or optimized_profile
            not in {
                OptimizedLoveProfile.RING_TAXON_PRESERVING.value,
                OptimizedLoveProfile.ORDERED_RADIAL_PARTITION.value,
            }
        ):
            raise ValidationError(
                "Simplex SLSQP requires ring-taxon-preserving optimized LOVE"
            )
        basin_type = _enum_value(
            self.regional_basin_type, BasinType, "regional_basin_type"
        )
        distance_weighting = _enum_value(
            self.distance_weighting, DistanceWeighting, "distance_weighting"
        )
        fall_speed_bounds(self.fall_speed_profile, distance_weighting)
        if (
            self.fall_speed_profile == LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE
            and method != LoveMethod.ANALYTICAL.value
        ):
            raise ValidationError(
                "The LandClim II fall-speed profile requires analytical LOVE"
            )
        regional_diameter = integer(
            self.regional_basin_diameter_m,
            "regional_basin_diameter_m",
            minimum=10,
        )
        local_diameter = (
            exact_partition_diameter(
                self.local_basin_diameter_m, "local_basin_diameter_m"
            )
            if self.analytical_deposition_profile == PARTITIONED_ANALYTICAL_DEPOSITION
            or optimized_profile == OptimizedLoveProfile.ORDERED_RADIAL_PARTITION.value
            else finite_number(
                self.local_basin_diameter_m,
                "local_basin_diameter_m",
                minimum=0,
                strict_minimum=True,
            )
        )
        maximum_ring = integer(self.max_ring, "max_ring")
        repeats = integer(self.repeats, "repeats")
        optimizer_iterations = integer(
            self.optimizer_iterations, "optimizer_iterations"
        )
        max_evaluations = self.optimizer_max_evaluations
        if max_evaluations is not None:
            max_evaluations = integer(max_evaluations, "optimizer_max_evaluations")
        tolerance = finite_number(
            self.optimizer_tolerance,
            "optimizer_tolerance",
            minimum=0,
        )
        object.__setattr__(self, "seed", _normalized_seed(self.seed))
        stochastic = _boolean(self.stochastic, "stochastic")
        retain_samples = _boolean(self.retain_samples, "retain_samples")
        ppe_error = _boolean(self.ppe_error, "ppe_error")
        object.__setattr__(self, "method", method)
        object.__setattr__(self, "optimized_profile", optimized_profile)
        object.__setattr__(self, "regional_basin_type", basin_type)
        object.__setattr__(self, "distance_weighting", distance_weighting)
        object.__setattr__(self, "regional_basin_diameter_m", regional_diameter)
        object.__setattr__(self, "local_basin_diameter_m", local_diameter)
        object.__setattr__(self, "max_ring", maximum_ring)
        object.__setattr__(self, "repeats", repeats)
        object.__setattr__(self, "optimizer_iterations", optimizer_iterations)
        object.__setattr__(self, "optimizer_max_evaluations", max_evaluations)
        object.__setattr__(self, "optimizer_tolerance", tolerance)
        object.__setattr__(self, "stochastic", stochastic)
        object.__setattr__(self, "retain_samples", retain_samples)
        object.__setattr__(self, "ppe_error", ppe_error)

    def as_dict(self) -> dict[str, object]:
        """Return JSON-compatible settings."""
        settings: dict[str, object] = {
            "method": self.method,
            "regional_basin_type": self.regional_basin_type,
            "regional_basin_diameter_m": self.regional_basin_diameter_m,
            "local_basin_diameter_m": self.local_basin_diameter_m,
            "max_ring": self.max_ring,
            "distance_weighting": self.distance_weighting,
            "fall_speed_profile": self.fall_speed_profile,
            "repeats": self.repeats,
            "stochastic": self.stochastic,
            "seed": _seed_for_export(self.seed),
            "retain_samples": self.retain_samples,
            "ppe_error": self.ppe_error,
            "optimizer_iterations": self.optimizer_iterations,
            "optimizer_max_evaluations": self.optimizer_max_evaluations,
            "optimizer_tolerance": self.optimizer_tolerance,
        }
        if self.method == LoveMethod.OPTIMIZED.value:
            settings["optimized_profile"] = self.optimized_profile
        else:
            settings["analytical_cover_policy"] = self.analytical_cover_policy
        if self.optimizer_backend != "scipy.differential_evolution":
            settings["optimizer_backend"] = self.optimizer_backend
        if self.optimized_output_policy != SOURCE_OPTIMIZED_OUTPUT:
            settings["optimized_output_policy"] = self.optimized_output_policy
        if self.local_draw_profile != SOURCE_LOCAL_DRAW_PROFILE:
            settings["local_draw_profile"] = self.local_draw_profile
        if self.ring_identity_profile != "legacy-radius-v1":
            settings["ring_identity_profile"] = self.ring_identity_profile
        if self.analytical_deposition_profile != SOURCE_ANALYTICAL_DEPOSITION:
            settings["analytical_deposition_profile"] = (
                self.analytical_deposition_profile
            )
        return settings


@dataclass(frozen=True, slots=True)
class RegionalDrawLoveConfig:
    """Analytical LOVE settings that do not invent a regional pollen basin."""

    local_basin_diameter_m: float
    max_ring: int
    repeats: int = 1000
    stochastic: bool = True
    seed: int | None = None
    retain_samples: bool = False
    ppe_error: bool = True
    analytical_cover_policy: str = "clip-and-renormalize"
    local_draw_profile: str = SOURCE_LOCAL_DRAW_PROFILE
    ring_identity_profile: str = "legacy-radius-v1"
    analytical_deposition_profile: str = SOURCE_ANALYTICAL_DEPOSITION

    method = LoveMethod.ANALYTICAL.value
    distance_weighting = DistanceWeighting.GPM_NEUTRAL.value
    fall_speed_profile = LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE

    def __post_init__(self) -> None:
        """Validate analytical reconstruction from admitted regional draws."""
        _cover_policy(self.analytical_cover_policy)
        _local_draw_profile(self.local_draw_profile)
        _analytical_deposition_profile(self.analytical_deposition_profile)
        if type(
            self.ring_identity_profile
        ) is not str or self.ring_identity_profile not in {
            "legacy-radius-v1",
            "ordered-ring-id-v1",
        }:
            raise ValidationError("Unknown LOVE ring identity profile")
        local_diameter = (
            exact_partition_diameter(
                self.local_basin_diameter_m, "local_basin_diameter_m"
            )
            if self.analytical_deposition_profile == PARTITIONED_ANALYTICAL_DEPOSITION
            else finite_number(
                self.local_basin_diameter_m,
                "local_basin_diameter_m",
                minimum=0,
                strict_minimum=True,
            )
        )
        maximum_ring = integer(self.max_ring, "max_ring")
        repeats = integer(self.repeats, "repeats")
        object.__setattr__(self, "seed", _normalized_seed(self.seed))
        stochastic = _boolean(self.stochastic, "stochastic")
        retain_samples = _boolean(self.retain_samples, "retain_samples")
        ppe_error = _boolean(self.ppe_error, "ppe_error")
        object.__setattr__(self, "local_basin_diameter_m", local_diameter)
        object.__setattr__(self, "max_ring", maximum_ring)
        object.__setattr__(self, "repeats", repeats)
        object.__setattr__(self, "stochastic", stochastic)
        object.__setattr__(self, "retain_samples", retain_samples)
        object.__setattr__(self, "ppe_error", ppe_error)

    def as_dict(self) -> dict[str, object]:
        """Return only settings that affect the draw-fed calculation."""
        settings: dict[str, object] = {
            "configuration_kind": "regional-cover-draws",
            "analytical_cover_policy": self.analytical_cover_policy,
            "method": self.method,
            "local_basin_diameter_m": self.local_basin_diameter_m,
            "max_ring": self.max_ring,
            "distance_weighting": self.distance_weighting,
            "fall_speed_profile": self.fall_speed_profile,
            "repeats": self.repeats,
            "stochastic": self.stochastic,
            "seed": _seed_for_export(self.seed),
            "retain_samples": self.retain_samples,
            "ppe_error": self.ppe_error,
        }
        if self.local_draw_profile != SOURCE_LOCAL_DRAW_PROFILE:
            settings["local_draw_profile"] = self.local_draw_profile
        if self.ring_identity_profile != "legacy-radius-v1":
            settings["ring_identity_profile"] = self.ring_identity_profile
        if self.analytical_deposition_profile != SOURCE_ANALYTICAL_DEPOSITION:
            settings["analytical_deposition_profile"] = (
                self.analytical_deposition_profile
            )
        return settings


@dataclass(frozen=True, slots=True)
class LRAConfig:
    """Configuration for the two-stage REVEALS then LOVE workflow."""

    reveals: RevealsConfig
    love: LoveConfig
    seed: int | None = None
    couple_regional_draws: bool = True
    radial_support_contract: RadialSupportContract | None = None

    def __post_init__(self) -> None:
        """Validate compatibility before either paired numerical stage runs."""
        object.__setattr__(self, "seed", _normalized_seed(self.seed))
        if not isinstance(self.couple_regional_draws, (bool, np.bool_)):
            raise ValidationError("couple_regional_draws must be boolean")
        if self.couple_regional_draws and self.reveals.iterations < self.love.repeats:
            raise ValidationError(
                "Coupled LRA requires REVEALS iterations >= LOVE repeats"
            )
        if self.reveals.basin_type != self.love.regional_basin_type:
            raise ValidationError("REVEALS and LOVE regional basin types must agree")
        if self.reveals.basin_diameter_m != self.love.regional_basin_diameter_m:
            raise ValidationError(
                "REVEALS and LOVE regional basin diameters must agree"
            )
        if self.reveals.distance_weighting != self.love.distance_weighting:
            raise ValidationError(
                "REVEALS and LOVE distance-weighting methods must agree"
            )
        if self.radial_support_contract is not None and (
            type(self.radial_support_contract) is not RadialSupportContract
            or self.love.method != LoveMethod.OPTIMIZED.value
            or not self.couple_regional_draws
        ):
            raise ValidationError(
                "Radial support declaration requires coupled optimized LOVE"
            )
        if (
            self.love.method == LoveMethod.OPTIMIZED.value
            and self.love.optimized_profile
            == OptimizedLoveProfile.ORDERED_RADIAL_PARTITION.value
            and (
                self.radial_support_contract is None
                or self.radial_support_contract.mode != "matched-radii-v1"
            )
        ):
            raise ValidationError(
                "Ordered optimized deposition requires a matched radial support contract"
            )
        # Analytical Kreg always integrates to the historical 100 km limit.
        # Uncoupled LOVE also estimates its own regional cover at that limit;
        # coupled optimized LOVE instead uses supplied draws and explicit rings.
        if (
            self.love.method == LoveMethod.ANALYTICAL.value
            or not self.couple_regional_draws
        ) and self.reveals.region_cutoff_m != 100_000:
            raise ValidationError(
                "This paired LOVE configuration requires REVEALS "
                "region_cutoff_m=100000 to match its historical regional extent",
                reason_code="incompatible_regional_extent",
            )

    def as_dict(self) -> dict[str, object]:
        """Return the declared paired configuration for provenance."""
        return {
            "reveals": self.reveals.as_dict(),
            "love": self.love.as_dict(),
            "seed": _seed_for_export(self.seed),
            "couple_regional_draws": self.couple_regional_draws,
            **(
                {"radial_support_contract": asdict(self.radial_support_contract)}
                if self.radial_support_contract is not None
                else {}
            ),
        }


@dataclass(frozen=True, slots=True)
class ForwardConfig:
    """Outcome-free circular ring preparation with explicitly dimensioned mass."""

    local_ring_count: int
    local_basin_diameter_m: float
    distance_weighting: DistanceWeighting | str = DistanceWeighting.LSM_UNSTABLE
    regional_cover_profile: str = "closed-fractions"
    preparation_profile: str = "disqover-0.9.14-corrected-matrix-homogeneous-v1"

    def __post_init__(self) -> None:
        """Validate the declared forward ring geometry and cover profile."""
        if isinstance(self.local_ring_count, (bool, np.bool_)) or not isinstance(
            self.local_ring_count, (int, np.integer)
        ):
            raise ValidationError("local_ring_count must be an integer")
        count = integer(self.local_ring_count, "local_ring_count")
        if isinstance(self.local_basin_diameter_m, (bool, np.bool_)) or not isinstance(
            self.local_basin_diameter_m, (int, float, np.integer, np.floating)
        ):
            raise ValidationError("local_basin_diameter_m must be numeric metres")
        diameter = finite_number(
            self.local_basin_diameter_m,
            "local_basin_diameter_m",
            minimum=0,
            strict_minimum=True,
        )
        method = _enum_value(
            self.distance_weighting, DistanceWeighting, "distance_weighting"
        )
        if self.regional_cover_profile not in {
            "closed-fractions",
            "disqover-rounded-fractions",
        }:
            raise ValidationError("Unknown regional_cover_profile")
        if (
            self.preparation_profile
            != "disqover-0.9.14-corrected-matrix-homogeneous-v1"
        ):
            raise ValidationError("Unknown forward preparation_profile")
        object.__setattr__(self, "local_ring_count", count)
        object.__setattr__(self, "local_basin_diameter_m", diameter)
        object.__setattr__(self, "distance_weighting", method)
