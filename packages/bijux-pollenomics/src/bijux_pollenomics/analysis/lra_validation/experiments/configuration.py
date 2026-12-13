"""Immutable experiment scope and deferred source references."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
import json
from typing import ClassVar, Literal, cast

from ..contracts import (
    SiteRecord,
    ValidationRefusal,
    canonical_json,
    finite_number,
)
from ..contracts import (
    required_identity as _required_identity,
)
from .references.model import (
    InputReference as InputReference,
)
from .references.model import (
    object_mapping as object_mapping,
)

Baseline = Literal["training_mean", "nearest_site", "inverse_distance_squared"]
BASELINES = ("training_mean", "nearest_site", "inverse_distance_squared")
PROFILE = "synthetic-withheld-site-baselines-v1"
SOURCE_PROFILE = "source-observations-withheld-site-baselines-v1"
TEMPORAL_PROFILE = "synthetic-forward-time-persistence-v1"
FITTED_PROFILE = "synthetic-withheld-site-fitted-spatial-v1"
BLOCK_PROFILE = "synthetic-spatial-block-fitted-v1"
BLOCK_SPLIT = "grouped-spatial-block-support-buffer-v1"
BLOCK_LOCAL_PROFILE = "synthetic-spatial-block-local-pollen-available-v1"
FITTED_METHOD = "clr-wgs84-rbf-ridge-v1"
TRAINING_MEAN_METHOD = "training_mean"
BLOCK_BASELINE_METHOD = TRAINING_MEAN_METHOD
FITTED_METHODS = (FITTED_METHOD, TRAINING_MEAN_METHOD)
BLOCK_METHODS = (FITTED_METHOD, BLOCK_BASELINE_METHOD)
FITTED_ROLES = {
    "vegetation_cover": "heldout_prediction",
    "pollen_composition": "heldout_prediction",
}
LOCAL_PROFILE = "synthetic-local-pollen-available-v1"
LOCAL_METHOD = "analytical_love_local_pollen"
LOCAL_EVALUATION_ROLES = {
    "vegetation_cover": "heldout_prediction",
    "pollen_composition": "in_sample_diagnostic",
}


def identity(value: object) -> str:
    """Validate a JSON identity before narrowing it to the shared contract."""
    if not isinstance(value, str):
        raise ValidationRefusal("invalid_identity", "Expected an exact string identity")
    return _required_identity(value)


def object_list(value: object, name: str) -> list[object]:
    """Admit an explicit JSON array."""
    if not isinstance(value, (list, tuple)):
        raise ValidationRefusal("invalid_experiment", f"{name} must be an array")
    return list(value)


@dataclass(frozen=True)
class ExperimentSite:
    """Grouping metadata is separate from unopened pollen and target geometry."""

    record: SiteRecord
    raw: InputReference
    geometry: InputReference


@dataclass(frozen=True)
class ExperimentScope:
    """Shared immutable input scope; observation-channel admission is separate."""

    sites: tuple[ExperimentSite, ...]
    regional_priority: tuple[str, ...]
    local_ring_count: int
    local_support_radius_m: float
    support_profile: str
    canonical_template: str

    def template(self) -> dict[str, object]:
        """Return an independent template without target observations."""
        return object_mapping(json.loads(self.canonical_template), "template")


def _scope(
    payload: Mapping[str, object], *, profile: str, selection_field: str
) -> ExperimentScope:
    row = object_mapping(payload, "experiment")
    if set(row) != {
        "schema_version",
        "profile",
        "sites",
        "regional_priority",
        selection_field,
        "local_ring_count",
        "local_support_radius_m",
        "support_profile",
        "request_template",
    }:
        raise ValidationRefusal(
            "invalid_experiment", "Unexpected or missing experiment fields"
        )
    if row["schema_version"] != "lra-experiment.v1" or row["profile"] != profile:
        raise ValidationRefusal(
            "unsupported_experiment_profile",
            "Declare an implemented exploratory profile",
        )
    count = row["local_ring_count"]
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValidationRefusal(
            "invalid_experiment", "local_ring_count must be a positive integer"
        )
    support = finite_number(row["local_support_radius_m"])
    if support <= 0 or row["support_profile"] != "same-outer-radius-homogeneous-v1":
        raise ValidationRefusal(
            "unsupported_experiment_support",
            "Declare a positive common support radius and homogeneous profile",
        )
    sites = []
    for value in object_list(row["sites"], "sites"):
        site = object_mapping(value, "site")
        if set(site) != {
            "record_id",
            "site_id",
            "identity_keys",
            "raw",
            "geometry",
        }:
            raise ValidationRefusal("invalid_experiment", "Unexpected site fields")
        keys = tuple(
            identity(key) for key in object_list(site["identity_keys"], "identity_keys")
        )
        record = SiteRecord(
            identity(site["record_id"]), identity(site["site_id"]), keys
        )
        sites.append(
            ExperimentSite(
                record,
                InputReference.parse(site["raw"], "raw"),
                InputReference.parse(site["geometry"], "geometry"),
            )
        )
    if not 3 <= len(sites) <= 128 or len(
        {site.record.record_id for site in sites}
    ) != len(sites):
        raise ValidationRefusal(
            "invalid_experiment", "Require 3–128 uniquely identified records"
        )
    priority = tuple(
        identity(item)
        for item in object_list(row["regional_priority"], "regional_priority")
    )
    record_ids = {site.record.record_id for site in sites}
    if (
        not priority
        or len(set(priority)) != len(priority)
        or not set(priority).issubset(record_ids)
    ):
        raise ValidationRefusal(
            "invalid_experiment",
            "Regional priority must name unique catalogued records",
        )
    template = validate_template(
        row["request_template"],
        data_kind="source_observations" if profile == SOURCE_PROFILE else "synthetic",
    )
    return ExperimentScope(
        tuple(sites),
        priority,
        count,
        support,
        "same-outer-radius-homogeneous-v1",
        canonical_json(template),
    )


def validate_template(
    value: object, *, data_kind: str = "synthetic"
) -> dict[str, object]:
    """Admit a declared source posture before execution or retained reopening."""
    template = object_mapping(value, "request_template")
    if (
        data_kind not in {"synthetic", "source_observations"}
        or template.get("data_kind") != data_kind
        or template.get("purpose") != "exploratory"
        or template.get("operation") != "lra"
    ):
        raise ValidationRefusal(
            "unsupported_experiment_profile",
            "Template source posture must match its exploratory experiment profile",
        )
    if any(key in template for key in ("local", "regional", "rings")):
        raise ValidationRefusal(
            "invalid_experiment",
            "Template cannot embed site observations or geometry",
        )
    required = {
        "schema_version",
        "operation",
        "data_kind",
        "purpose",
        "method_profile",
        "taxa",
        "pollen_unit",
        "configuration",
        "parameters",
        "evidence",
        "exclusions",
        "uncertainty_omissions",
        "temporal_matching",
        "versions",
    }
    if set(template) != required:
        raise ValidationRefusal(
            "invalid_experiment_template",
            "Initial template requires the closed host request fields except site-specific inputs",
        )
    configuration = object_mapping(template.get("configuration"), "configuration")
    competing_draws = {
        "joint_ppe_draws",
        "regional_pollen_draws",
        "regional_pollen_contract",
        "local_pollen_draws",
        "local_pollen_contract",
    }.intersection(configuration)
    if competing_draws:
        raise ValidationRefusal(
            "invalid_experiment_template",
            "Deterministic experiments own their pollen and PPE inputs; remove "
            + ", ".join(sorted(competing_draws)),
        )
    for method in ("reveals", "love"):
        config = object_mapping(configuration.get(method), method)
        if config.get("stochastic") is not False:
            raise ValidationRefusal(
                "unsupported_experiment_profile",
                "Initial profile uses deterministic source computations",
            )
    love = object_mapping(configuration["love"], "love")
    analytical = (
        love.get("method") == "analytical"
        and template["method_profile"] == "disqover-0.9.14-source-compatible"
    )
    constrained = (
        data_kind == "source_observations"
        and love.get("method") == "optimized"
        and love.get("optimized_profile") == "ring-taxon-preserving"
        and love.get("optimizer_backend") == "scipy.slsqp-simplex-uniform"
        and template["method_profile"] == "ring-taxon-preserving"
    )
    if not (analytical or constrained):
        raise ValidationRefusal(
            "unsupported_experiment_profile",
            "Source extraction requires an admitted analytical or constrained LOVE profile",
        )
    for evidence in object_list(template.get("evidence"), "evidence"):
        if object_mapping(evidence, "evidence").get("role") not in {
            "chronology",
            "taxa",
            "parameters",
            "dependency_lock",
            "decision",
        }:
            raise ValidationRefusal(
                "invalid_experiment",
                "Site raw/geometry evidence must come from admitted per-fold inputs",
            )
    canonical_json(template)
    return template


@dataclass(frozen=True, init=False)
class ExperimentSpec(ExperimentScope):
    """All target pollen withheld; explicit spatial baselines only."""

    profile: ClassVar[str] = PROFILE
    baselines: tuple[Baseline, ...]

    def __init__(self, payload: Mapping[str, object]) -> None:
        scope = _scope(payload, profile=self.profile, selection_field="baselines")
        row = object_mapping(payload, "experiment")
        methods = object_list(row["baselines"], "baselines")
        if (
            not methods
            or any(method not in BASELINES for method in methods)
            or len(set(map(str, methods))) != len(methods)
        ):
            raise ValidationRefusal(
                "invalid_experiment", "Baselines must be supported and unique"
            )
        super().__init__(
            scope.sites,
            scope.regional_priority,
            scope.local_ring_count,
            scope.local_support_radius_m,
            scope.support_profile,
            scope.canonical_template,
        )
        object.__setattr__(
            self, "baselines", cast(tuple[Baseline, ...], tuple(methods))
        )


@dataclass(frozen=True, init=False)
class SourceExperimentSpec(ExperimentSpec):
    """Exploratory source observations with all target pollen withheld."""

    profile: ClassVar[str] = SOURCE_PROFILE
    target_record_ids: tuple[str, ...] | None

    def __init__(self, payload: Mapping[str, object]) -> None:
        row = dict(payload)
        explicit = "target_record_ids" in row
        selection = row.pop("target_record_ids", None)
        super().__init__(row)
        targets = (
            tuple(
                identity(value) for value in object_list(selection, "target_record_ids")
            )
            if explicit
            else None
        )
        if targets is not None:
            from ..splits import grouped_leave_one_out

            grouped_leave_one_out(
                [site.record for site in self.sites], target_record_ids=targets
            )
            if set(targets) != {site.record.record_id for site in self.sites} and set(
                targets
            ) & set(self.regional_priority):
                raise ValidationRefusal(
                    "overlapping_source_target_roles",
                    "Explicit regional-only anchors cannot be target eligible",
                )
        object.__setattr__(self, "target_record_ids", targets)


@dataclass(frozen=True, init=False)
class LocalPollenSpec(ExperimentScope):
    """Observe target pollen explicitly; vegetation remains unopened."""

    method: str

    def __init__(self, payload: Mapping[str, object]) -> None:
        scope = _scope(payload, profile=LOCAL_PROFILE, selection_field="method")
        if payload["method"] != LOCAL_METHOD:
            raise ValidationRefusal(
                "unsupported_local_pollen_method",
                "Explicit analytical local-pollen assimilation is required",
            )
        super().__init__(
            scope.sites,
            scope.regional_priority,
            scope.local_ring_count,
            scope.local_support_radius_m,
            scope.support_profile,
            scope.canonical_template,
        )
        object.__setattr__(self, "method", LOCAL_METHOD)


def _block_request(
    spec: ExperimentScope,
    references: tuple[tuple[str, InputReference], ...],
    *,
    profile: str,
    method: object,
    minimum_buffer_m: float,
) -> dict[str, object]:
    """Serialize one normalized block declaration without opening inputs."""
    support = dict(references)
    return {
        "schema_version": "lra-experiment.v1",
        "profile": profile,
        "sites": [
            {
                "record_id": site.record.record_id,
                "site_id": site.record.site_id,
                "identity_keys": list(site.record.identity_keys),
                "block_id": site.record.block_id,
                "raw": {"path": site.raw.path, "sha256": site.raw.sha256},
                "geometry": {
                    "path": site.geometry.path,
                    "sha256": site.geometry.sha256,
                },
                "support": {
                    "path": support[site.record.record_id].path,
                    "sha256": support[site.record.record_id].sha256,
                },
            }
            for site in spec.sites
        ],
        "regional_priority": list(spec.regional_priority),
        "local_ring_count": spec.local_ring_count,
        "local_support_radius_m": spec.local_support_radius_m,
        "support_profile": spec.support_profile,
        "request_template": spec.template(),
        "method": method,
        "split": {"profile": BLOCK_SPLIT, "minimum_buffer_m": minimum_buffer_m},
    }


def _block_parts(
    payload: Mapping[str, object], profile: str
) -> tuple[
    dict[str, object],
    float,
    list[dict[str, object]],
    dict[str, str],
    list[tuple[str, InputReference]],
]:
    original = object_mapping(payload, "block_experiment")
    if original.get("profile") != profile:
        raise ValidationRefusal(
            "unsupported_experiment_profile", "Declare block profile"
        )
    split = object_mapping(original.pop("split", None), "split")
    if set(split) != {"profile", "minimum_buffer_m"} or split["profile"] != BLOCK_SPLIT:
        raise ValidationRefusal(
            "invalid_block_split", "Declare support-buffer scenario"
        )
    minimum = finite_number(split["minimum_buffer_m"])
    if minimum < 0:
        raise ValidationRefusal("invalid_block_split", "Buffer is nonnegative metres")
    sites, blocks, references = [], {}, []
    for value in object_list(original["sites"], "sites"):
        row = object_mapping(value, "site")
        record = identity(row["record_id"])
        blocks[record] = identity(row.pop("block_id", None))
        references.append(
            (record, InputReference.parse(row.pop("support", None), "support"))
        )
        sites.append(row)
    return original, minimum, sites, blocks, references


def _require_block_support(spec: ExperimentScope) -> None:
    reveals = object_mapping(
        object_mapping(spec.template()["configuration"], "configuration")["reveals"],
        "reveals",
    )
    if (
        "region_cutoff_m" not in reveals
        or finite_number(reveals["region_cutoff_m"]) <= 0
    ):
        raise ValidationRefusal(
            "missing_block_source_support",
            "Explicit regional integration cutoff is required",
        )


@dataclass(frozen=True, init=False)
class FittedSpatialExperimentSpec(ExperimentScope):
    """Fixed spatial parameters with both target observation channels withheld."""

    length_scale_km: float
    ridge_penalty: float

    def __init__(self, payload: Mapping[str, object]) -> None:
        scope = _scope(payload, profile=FITTED_PROFILE, selection_field="method")
        method = object_mapping(payload["method"], "method")
        if (
            set(method) != {"profile", "length_scale_km", "ridge_penalty"}
            or method["profile"] != FITTED_METHOD
        ):
            raise ValidationRefusal(
                "unsupported_fitted_spatial_method",
                "Declare the fixed CLR spatial model",
            )
        scale, penalty = (
            finite_number(method["length_scale_km"]),
            finite_number(method["ridge_penalty"]),
        )
        if scale <= 0 or penalty <= 0:
            raise ValidationRefusal(
                "invalid_spatial_configuration", "Parameters must be positive"
            )
        super().__init__(
            scope.sites,
            scope.regional_priority,
            scope.local_ring_count,
            scope.local_support_radius_m,
            scope.support_profile,
            scope.canonical_template,
        )
        object.__setattr__(self, "length_scale_km", scale)
        object.__setattr__(self, "ridge_penalty", penalty)


@dataclass(frozen=True, init=False)
class SpatialBlockExperimentSpec(FittedSpatialExperimentSpec):
    """Original geographic blocks with explicit outcome-free support declarations."""

    minimum_buffer_m: float
    support_references: tuple[tuple[str, InputReference], ...]

    def __init__(self, payload: Mapping[str, object]) -> None:
        original, minimum, sites, blocks, references = _block_parts(
            payload, BLOCK_PROFILE
        )
        original.update(profile=FITTED_PROFILE, sites=sites)
        super().__init__(original)
        object.__setattr__(
            self,
            "sites",
            tuple(
                replace(
                    site,
                    record=replace(site.record, block_id=blocks[site.record.record_id]),
                )
                for site in self.sites
            ),
        )
        object.__setattr__(self, "minimum_buffer_m", minimum)
        object.__setattr__(self, "support_references", tuple(sorted(references)))
        _require_block_support(self)

    def request(self) -> dict[str, object]:
        """Serialize the complete normalized declaration without reading observation files."""
        return _block_request(
            self,
            self.support_references,
            profile=BLOCK_PROFILE,
            minimum_buffer_m=self.minimum_buffer_m,
            method={
                "profile": FITTED_METHOD,
                "length_scale_km": self.length_scale_km,
                "ridge_penalty": self.ridge_penalty,
            },
        )


@dataclass(frozen=True, init=False)
class SpatialBlockLocalPollenSpec(LocalPollenSpec):
    """Analytical LOVE with one explicit local pollen channel per block target."""

    minimum_buffer_m: float
    support_references: tuple[tuple[str, InputReference], ...]

    def __init__(self, payload: Mapping[str, object]) -> None:
        original, minimum, sites, blocks, references = _block_parts(
            payload, BLOCK_LOCAL_PROFILE
        )
        original.update(profile=LOCAL_PROFILE, sites=sites)
        super().__init__(original)
        object.__setattr__(
            self,
            "sites",
            tuple(
                replace(
                    site,
                    record=replace(site.record, block_id=blocks[site.record.record_id]),
                )
                for site in self.sites
            ),
        )
        object.__setattr__(self, "minimum_buffer_m", minimum)
        object.__setattr__(self, "support_references", tuple(sorted(references)))
        _require_block_support(self)

    def request(self) -> dict[str, object]:
        """Serialize the normalized outcome-free spatial-block declaration."""
        return _block_request(
            self,
            self.support_references,
            profile=BLOCK_LOCAL_PROFILE,
            method=LOCAL_METHOD,
            minimum_buffer_m=self.minimum_buffer_m,
        )
