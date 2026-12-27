"""One adapter for regional, local and paired source-compatible workflows."""

from __future__ import annotations

from typing import Any

from ..engine.discovery import (
    JOINT_PPE_CAPABILITY,
    PAIRED_POLLEN_CAPABILITY,
    RADIAL_SUPPORT_CAPABILITY,
    RING_IDENTITY_CAPABILITY,
    SERIES_COORDINATE_SEED_CAPABILITY,
    SHARED_LOCAL_DRAW_CAPABILITY,
    UNROUNDED_OPTIMIZED_OUTPUT_CAPABILITY,
    EngineBinding,
    require_binding_capability,
    required_capability_for_profile,
)
from ..engine.errors import LRARefusal
from ..inputs.validation import ValidatedRequest
from .parameter_frames import parameter_frame


def _configuration(
    binding: EngineBinding, payload: dict[str, Any]
) -> tuple[Any, Any, Any]:
    supplied = payload["configuration"]
    operation = payload["operation"]
    capability = required_capability_for_profile(payload["method_profile"])
    if capability is not None and payload["method_profile"] in {
        "ordered-radial-analytical-v1",
        "ordered-radial-optimized-v1",
    }:
        require_binding_capability(binding, capability)
    if supplied.get("love", {}).get("optimized_output_policy") == "unrounded-v1":
        require_binding_capability(binding, UNROUNDED_OPTIMIZED_OUTPUT_CAPABILITY)
    if supplied.get("love", {}).get("ring_identity_profile") == "ordered-ring-id-v1":
        require_binding_capability(binding, RING_IDENTITY_CAPABILITY)
    if supplied.get("series_seed_profile") == "coordinate-rational-sha256-v1":
        require_binding_capability(binding, SERIES_COORDINATE_SEED_CAPABILITY)
    if "radial_support_contract" in supplied:
        if operation not in {"lra", "series"}:
            raise LRARefusal(
                "unsupported_radial_support_operation",
                "Declared radial support requires paired LRA or series",
            )
        require_binding_capability(binding, RADIAL_SUPPORT_CAPABILITY)
    if "joint_ppe_draws" in supplied:
        if operation != "lra":
            raise LRARefusal(
                "unsupported_joint_ppe_operation",
                "Joint PPE draws require a paired LRA request",
            )
        require_binding_capability(binding, JOINT_PPE_CAPABILITY)
    pollen_keys = {
        "regional_pollen_draws",
        "regional_pollen_contract",
        "local_pollen_draws",
        "local_pollen_contract",
    }
    if pollen_keys.intersection(supplied):
        if operation != "lra":
            raise LRARefusal(
                "unsupported_paired_pollen_operation",
                "Declared pollen draws require a paired LRA request",
            )
        if any(
            (f"{stage}_pollen_draws" in supplied)
            != (f"{stage}_pollen_contract" in supplied)
            for stage in ("regional", "local")
        ):
            raise LRARefusal(
                "invalid_paired_pollen_declaration",
                "Each supplied pollen draw tensor requires its own contract",
            )
        require_binding_capability(binding, PAIRED_POLLEN_CAPABILITY)
    if supplied.get("love", {}).get("local_draw_profile") == "shared-local-repeat-v1":
        require_binding_capability(binding, SHARED_LOCAL_DRAW_CAPABILITY)
    if "seed" not in supplied:
        raise LRARefusal(
            "missing_random_seed",
            "Every host run requires an explicit reproducible seed",
        )
    if operation == "reveals" and (
        "love" in supplied or "couple_regional_draws" in supplied
    ):
        raise LRARefusal(
            "unused_lra_configuration", "REVEALS does not consume LOVE configuration"
        )
    if operation == "love" and (
        "reveals" in supplied or "couple_regional_draws" in supplied
    ):
        raise LRARefusal(
            "unused_lra_configuration", "Standalone LOVE uses its own regional settings"
        )
    regional = payload["regional"]["basin"]
    reveals_values = {
        "basin_type": regional["site_type"],
        "basin_diameter_m": regional["diameter_m"],
        "seed": supplied["seed"],
    }
    love_values = None
    if "local" in payload:
        local = payload["local"]["basin"]
        if local["site_type"] != "lake":
            raise LRARefusal(
                "unsupported_local_basin_profile",
                "The adopted LOVE facade's local-basin profile is lake only",
            )
        love_values = {
            "regional_basin_type": regional["site_type"],
            "regional_basin_diameter_m": regional["diameter_m"],
            "local_basin_diameter_m": local["diameter_m"],
            "seed": supplied["seed"],
        }
    for name, values in (("reveals", reveals_values), ("love", love_values)):
        if values is None:
            continue
        for key, value in supplied.get(name, {}).items():
            if key == "local_draw_profile" and value == "source-per-ring-v1":
                continue
            if key == "optimized_output_policy" and value == "source-compatible-v1":
                continue
            if key in values and values[key] != value:
                raise LRARefusal(
                    "configuration_evidence_conflict",
                    f"{name}.{key} differs from admitted geometry, rings or seed",
                )
            values[key] = value
    if love_values is not None and "max_ring" not in love_values:
        raise LRARefusal(
            "missing_local_ring_limit",
            "LOVE must declare max_ring separately from the full supplied regional ring set",
        )
    try:
        reveals = (
            binding.api.RevealsConfig(**reveals_values) if operation != "love" else None
        )
        love = (
            binding.api.LoveConfig(**love_values) if love_values is not None else None
        )
        if love is not None and (
            (payload["method_profile"] == "ring-taxon-preserving")
            != (getattr(love, "optimized_profile", None) == "ring-taxon-preserving")
        ):
            raise LRARefusal(
                "method_profile_configuration_mismatch",
                "Validated product label and constructed LOVE profile disagree",
            )
        if love is not None:
            for label, field in (
                ("ordered-radial-analytical-v1", "analytical_deposition_profile"),
                ("ordered-radial-optimized-v1", "optimized_profile"),
            ):
                if (payload["method_profile"] == label) != (
                    getattr(love, field, None) == "ordered-radial-partition-v1"
                ):
                    raise LRARefusal(
                        "method_profile_configuration_mismatch",
                        "Validated product label and constructed LOVE profile disagree",
                    )
        if love is not None and (
            love.max_ring > len(payload["rings"])
            or (love.method == "optimized" and love.max_ring >= len(payload["rings"]))
        ):
            raise LRARefusal(
                "invalid_local_ring_limit",
                "Optimized LOVE needs regional rings beyond max_ring; all limits must lie within supplied rings",
            )
        if (
            love is not None
            and love.method == "analytical"
            and any(
                ring["terrestrial_area_m2"] != ring["ring_area_m2"]
                for ring in payload["rings"]
            )
        ):
            raise LRARefusal(
                "unsupported_analytical_land_mask",
                "Analytical LOVE assumes fully terrestrial rings; partial land masks require the optimized profile",
            )
        if (
            love is not None
            and love.method == "analytical"
            and getattr(love, "analytical_deposition_profile", None)
            != "ordered-radial-partition-v1"
            and payload["rings"][0]["inner_m"]
            <= payload["local"]["basin"]["diameter_m"] / 2
        ):
            raise LRARefusal(
                "invalid_analytical_ring_support",
                "Analytical LOVE requires ring inner distances strictly beyond the local basin radius",
            )
        paired = None
        if operation in {"lra", "series"}:
            paired = binding.api.LRAConfig(
                reveals,
                love,
                seed=supplied["seed"],
                couple_regional_draws=supplied.get("couple_regional_draws", True),
                **(
                    {
                        "radial_support_contract": binding.api.RadialSupportContract(
                            **supplied["radial_support_contract"]
                        )
                    }
                    if "radial_support_contract" in supplied
                    else {}
                ),
            )
        if (
            love is not None
            and love.method == "analytical"
            and love.fall_speed_profile == "landclimii-2016-gpm-neutral-analytical-v1"
        ):
            check_profile = getattr(
                binding.api, "validate_analytical_regional_draw_requirement", None
            )
            if not callable(check_profile):
                raise LRARefusal(
                    "lra_extension_capability_unavailable",
                    "Regional draw prerequisite checker is unavailable",
                )
            check_profile(
                love.fall_speed_profile,
                paired is not None and paired.couple_regional_draws,
            )
        if "joint_ppe_draws" in supplied:
            check_context = getattr(binding.api, "validate_joint_ppe_context", None)
            check_values = getattr(binding.api, "validate_joint_ppe_values", None)
            if (
                not callable(check_context)
                or not callable(check_values)
                or paired is None
            ):
                raise LRARefusal(
                    "lra_extension_capability_unavailable",
                    "Joint PPE prerequisite checker is unavailable",
                )
            check_context(paired, len(payload["regional"]["samples"]))
            check_values(
                supplied["joint_ppe_draws"],
                iterations=reveals.iterations,
                taxon_count=len(payload["taxa"]),
            )
    except LRARefusal:
        raise
    except (TypeError, ValueError) as exc:
        raise LRARefusal("invalid_engine_configuration", str(exc)) from exc
    return reveals, love, paired


def validate_engine_configuration(
    binding: EngineBinding, request: ValidatedRequest
) -> None:
    """Validate geometry/configuration consistency without running a reconstruction."""
    _configuration(binding, request.payload())


def reconstruct(binding: EngineBinding, request: ValidatedRequest) -> Any:
    """Invoke the selected operation; numerical errors never select another backend."""
    import pandas as pd

    payload = request.payload()
    reveals, love, paired = _configuration(binding, payload)
    tables = {
        role: pd.DataFrame(
            [[row["coordinate"], *row["counts"]] for row in payload[role]["samples"]],
            columns=["coordinate", *payload["taxa"]],
        )
        for role in ("regional", "local")
        if role in payload
    }
    parameters = parameter_frame(payload)
    try:
        if payload["operation"] == "reveals":
            return binding.api.run_reveals(tables["regional"], parameters, reveals)
        rings = pd.DataFrame(
            [
                {
                    "inner": row["inner_m"],
                    "outer": row["outer_m"],
                    "mean": row["mean_m"],
                    "ring": row["ring_area_m2"],
                    "terrestrial": row["terrestrial_area_m2"],
                }
                for row in payload["rings"]
            ]
        )
        if payload["operation"] == "love":
            return binding.api.run_love(
                tables["local"], tables["regional"], parameters, rings, love
            )
        operation = (
            binding.api.run_lra_series
            if payload["operation"] == "series"
            else binding.api.run_lra
        )
        extra: dict[str, Any] = {}
        if any(
            key in payload["configuration"]
            for key in ("regional_pollen_draws", "local_pollen_draws")
        ):
            extra["input_ownership"] = "snapshot"
            for key in (
                "regional_pollen_draws",
                "regional_pollen_contract",
                "local_pollen_draws",
                "local_pollen_contract",
            ):
                if key in payload["configuration"]:
                    extra[key] = payload["configuration"][key]
        if "radial_support_contract" in payload["configuration"]:
            extra["input_ownership"] = "snapshot"
        series_profile = payload["configuration"].get("series_seed_profile")
        if (
            payload["operation"] == "series"
            and series_profile == "coordinate-rational-sha256-v1"
        ):
            extra["series_seed_profile"] = series_profile
        if "joint_ppe_draws" in payload["configuration"]:
            rows = payload["configuration"]["joint_ppe_draws"]
            extra["joint_ppe_draws"] = pd.DataFrame(rows, columns=payload["taxa"])
        return operation(
            tables["local"], tables["regional"], parameters, rings, paired, **extra
        )

    except binding.api.LRAError as exc:
        raise LRARefusal(
            getattr(exc, "reason_code", "lra_numerical_refusal"),
            str(exc),
            diagnostics=getattr(exc, "diagnostics", None),
        ) from exc
