"""Workflows paired for the LRA engine."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.configuration import (
    PARTITIONED_ANALYTICAL_DEPOSITION,
    SHARED_LOCAL_DRAW_PROFILE,
    LoveMethod,
    LRAConfig,
    RevealsDrawPrecision,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.results import (
    LRAResult,
)
from bijux_pollenomics_lra.models.validation import (
    _float_array,
    _refuse_inexact_integer_counts,
    _taxon_labels,
    _validate_draw_taxa,
)
from bijux_pollenomics_lra.provenance.content_identity import (
    seal_love_result,
    seal_lra_result,
    seal_reveals_result,
)
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.provenance.manifest import SEED_CONTRACT, build_manifest
from bijux_pollenomics_lra.workflows.local import love_compatibility_mode, run_love
from bijux_pollenomics_lra.workflows.paired_input_capture import capture_paired_inputs
from bijux_pollenomics_lra.workflows.radial_support import analyze_radial_support
from bijux_pollenomics_lra.workflows.regional import run_reveals
from bijux_pollenomics_lra.workflows.reveals_input_capture import (
    _copy_value,
    _frame,
    reject_capture_metadata,
)


def _seed_from_sequence(sequence: np.random.SeedSequence) -> int:
    return int(sequence.generate_state(1, dtype=np.uint32)[0])


def _lra_compatibility_mode(config: LRAConfig) -> str:
    """Name the local equations and the selected regional precision together."""
    local = love_compatibility_mode(config.love)
    if config.reveals.draw_precision == RevealsDrawPrecision.UNROUNDED.value:
        return f"{local}+reveals-unrounded-v1"
    return local


def run_lra(
    local_pollen: pd.DataFrame,
    regional_pollen: pd.DataFrame,
    params: pd.DataFrame,
    rings: pd.DataFrame,
    config: LRAConfig,
    *,
    replay_candidates: object | None = None,
    input_ownership: str = "borrowed",
    joint_ppe_draws: pd.DataFrame | None = None,
    regional_pollen_draws: object | None = None,
    regional_pollen_contract: str | None = None,
    local_pollen_draws: object | None = None,
    local_pollen_contract: str | None = None,
) -> LRAResult:
    """Run the complete regional REVEALS then local LOVE workflow.

    An optional radial support contract compares scalar interval bounds before
    either stage; its caller declarations do not establish geographic overlap.
    The contract applies only to coupled optimized LOVE.
    Each supplied pollen draw tensor requires its own representation contract,
    coupled regional draws and snapshot ownership. Capture is sequential.
    """
    if type(input_ownership) is not str or input_ownership not in {
        "borrowed",
        "snapshot",
    }:
        raise ValidationError("Unknown LRA input ownership")
    if config.radial_support_contract is not None and input_ownership != "snapshot":
        raise ValidationError("Declared radial support requires snapshot ownership")
    if (regional_pollen_draws is None) != (regional_pollen_contract is None) or (
        (local_pollen_draws is None) != (local_pollen_contract is None)
    ):
        raise ValidationError(
            "Paired pollen draws require a declaration for each supplied stage"
        )
    if (
        regional_pollen_draws is not None or local_pollen_draws is not None
    ) and input_ownership != "snapshot":
        raise ValidationError(
            "Paired pollen draw declarations require snapshot ownership"
        )
    if (
        regional_pollen_draws is not None or local_pollen_draws is not None
    ) and not config.couple_regional_draws:
        raise ValidationError(
            "Paired pollen draw declarations require coupled regional draws"
        )
    if regional_pollen_draws is not None or local_pollen_draws is not None:
        reject_capture_metadata((), (regional_pollen_draws, local_pollen_draws))
        regional_pollen_draws = _copy_value(regional_pollen_draws)
        local_pollen_draws = _copy_value(local_pollen_draws)
    if input_ownership == "snapshot":
        local_pollen, regional_pollen, params, rings, config, replay_candidates = (
            capture_paired_inputs(
                local_pollen, regional_pollen, params, rings, config, replay_candidates
            )
        )
    reveals_config = config.reveals
    love_config = config.love
    radial_support = (
        analyze_radial_support(
            config.radial_support_contract,
            rings,
            shore=love_config.local_basin_diameter_m / 2,
            cutoff=reveals_config.region_cutoff_m,
            local_count=love_config.max_ring,
        )
        if config.radial_support_contract is not None
        else None
    )
    joint_values = None
    if joint_ppe_draws is not None:
        if (
            not config.couple_regional_draws
            or love_config.method != LoveMethod.ANALYTICAL.value
            or love_config.local_draw_profile != SHARED_LOCAL_DRAW_PROFILE
            or reveals_config.iterations != love_config.repeats
            or len(regional_pollen) != 1
        ):
            raise ValidationError(
                "Joint PPE requires coupled analytical LOVE with shared local draws, "
                "one regional sample and equal iteration and repeat counts"
            )
        reject_capture_metadata((joint_ppe_draws,), ())
        captured_draws = _frame(joint_ppe_draws)
        regional_taxa = _taxon_labels(regional_pollen.columns[1:])
        local_taxa = _taxon_labels(local_pollen.columns[1:])
        if regional_taxa != local_taxa:
            raise ValidationError("Joint PPE taxa must match regional and local order")
        _validate_draw_taxa(captured_draws, regional_taxa, "Joint PPE")
        try:
            _refuse_inexact_integer_counts(
                captured_draws.to_numpy(dtype=object).flat, "joint_ppe_draws"
            )
        except ValidationError as exc:
            raise ValidationError(
                "joint_ppe_draws integer PPE value cannot be represented exactly"
            ) from exc
        joint_values = _float_array(captured_draws, "joint_ppe_draws").copy()
        if joint_values.shape != (
            reveals_config.iterations,
            len(captured_draws.columns),
        ):
            raise ValidationError("Joint PPE draws must have shape (iterations, taxa)")
        if not np.isfinite(joint_values).all() or np.any(joint_values <= 0):
            raise ValidationError("Joint PPE values must be finite and positive")
    if config.seed is not None:
        regional_sequence, local_sequence = np.random.SeedSequence(config.seed).spawn(2)
        reveals_config = replace(
            reveals_config, seed=_seed_from_sequence(regional_sequence)
        )
        love_config = replace(love_config, seed=_seed_from_sequence(local_sequence))

    # A true two-stage LRA run passes the regional REVEALS realizations into
    # LOVE rather than independently re-running REVEALS inside LOVE.  Samples
    # are retained internally for that hand-off even when the public result is
    # configured not to expose them.
    internal_reveals_config = (
        replace(reveals_config, retain_samples=True)
        if config.couple_regional_draws and not reveals_config.retain_samples
        else reveals_config
    )
    regional_kwargs: dict[str, Any] = (
        {"ppe_draws": joint_values[np.newaxis, :, :]}
        if joint_values is not None
        else {}
    )
    if regional_pollen_draws is not None:
        regional_kwargs.update(
            pollen_draws=regional_pollen_draws,
            supplied_pollen_contract=regional_pollen_contract,
            input_ownership="snapshot",
        )
    if joint_values is not None and regional_pollen_draws is not None:
        regional_kwargs["repeat_pairing_mode"] = "positional"
    regional_result = run_reveals(
        regional_pollen,
        params,
        internal_reveals_config,
        _defer_content_identity=True,
        **regional_kwargs,
    )
    if input_ownership == "snapshot":
        regional_result.manifest = replace(
            regional_result.manifest,
            parameters={
                **regional_result.manifest.parameters,
                "input_ownership": "parent-snapshot",
            },
        )
    regional_draws = None
    if config.couple_regional_draws:
        if regional_result.samples is None or regional_result.samples.shape[0] != 1:
            raise ValidationError(
                "Coupled LRA requires exactly one regional pollen sample"
            )
        percentages = regional_result.samples[0, : love_config.repeats, :]
        if reveals_config.draw_precision == RevealsDrawPrecision.UNROUNDED.value:
            with np.errstate(under="ignore"):
                regional_draws = percentages / 100
        else:
            regional_draws = percentages / 100
        if (
            reveals_config.draw_precision == RevealsDrawPrecision.UNROUNDED.value
            and np.any((percentages > 0) & (regional_draws == 0))
        ):
            raise ValidationError(
                "Unrounded regional cover loses positive support in fraction conversion"
            )

    joint_kwargs: dict[str, Any] = (
        {"local_ppe_draws": joint_values} if joint_values is not None else {}
    )
    if local_pollen_draws is not None:
        joint_kwargs.update(
            local_count_draws=local_pollen_draws,
            supplied_pollen_contract=local_pollen_contract,
            input_ownership="snapshot",
        )
    local_result = run_love(
        local_pollen,
        regional_pollen,
        params,
        rings,
        love_config,
        replay_candidates=replay_candidates,
        regional_cover_draws=regional_draws,
        _defer_content_identity=True,
        **joint_kwargs,
    )
    extent = {
        **(
            {"declared_radial_support": radial_support}
            if radial_support is not None
            else {}
        ),
        "reveals_cutoff_m": reveals_config.region_cutoff_m,
        "love_background_cutoff_m": (
            reveals_config.region_cutoff_m if config.couple_regional_draws else 100_000
        ),
        "love_background_source": (
            "paired-reveals-draws"
            if config.couple_regional_draws
            else "internal-reveals"
        ),
        "love_deposition_support": (
            {
                "kind": "ordered-radial-partition",
                "cutoff_m": 100_000,
                "per_output_partitions": local_result.manifest.parameters[
                    "radial_partition"
                ],
            }
            if love_config.method == LoveMethod.ANALYTICAL.value
            and love_config.analytical_deposition_profile
            == PARTITIONED_ANALYTICAL_DEPOSITION
            else {"kind": "historical-analytical", "cutoff_m": 100_000}
            if love_config.method == LoveMethod.ANALYTICAL.value
            else {
                "kind": "supplied-rings",
                "local_ring_count": love_config.max_ring,
                "rings": [
                    {"inner_m": float(inner), "outer_m": float(outer)}
                    for inner, outer in rings[["inner", "outer"]].to_numpy(dtype=float)
                ],
            }
        ),
    }
    local_result.manifest = replace(
        local_result.manifest,
        parameters={
            **local_result.manifest.parameters,
            "effective_regional_extent": extent,
            **(
                {"input_ownership": "parent-snapshot"}
                if input_ownership == "snapshot"
                else {}
            ),
        },
    )
    if not reveals_config.retain_samples:
        regional_result.samples = None
    seal_reveals_result(regional_result)
    seal_love_result(local_result)
    manifest = replace(
        build_manifest(
            "LRA",
            {
                **config.as_dict(),
                "stage_order": ["REVEALS", f"LOVE-{love_config.method}"],
                "regional_draw_handoff": config.couple_regional_draws,
                **(
                    {"joint_ppe_profile": "caller-shared-repeat-v1"}
                    if joint_values is not None
                    else {}
                ),
                **(
                    {"regional_pollen_contract": regional_pollen_contract}
                    if regional_pollen_draws is not None
                    else {}
                ),
                **(
                    {"local_pollen_contract": local_pollen_contract}
                    if local_pollen_draws is not None
                    else {}
                ),
                **(
                    {"input_ownership": "snapshot"}
                    if input_ownership == "snapshot"
                    else {}
                ),
                "effective_regional_extent": extent,
                "regional_child_manifest_sha256": sha256_object(
                    regional_result.manifest.scientific_identity()
                ),
                "local_child_manifest_sha256": sha256_object(
                    local_result.manifest.scientific_identity()
                ),
            },
            {
                "local_pollen": local_pollen,
                "regional_pollen": regional_pollen,
                "params": params,
                "rings": rings,
                **(
                    {"joint_ppe_draws": joint_values}
                    if joint_values is not None
                    else {}
                ),
                **(
                    {"regional_pollen_draws": regional_pollen_draws}
                    if regional_pollen_draws is not None
                    else {}
                ),
                **(
                    {"local_pollen_draws": local_pollen_draws}
                    if local_pollen_draws is not None
                    else {}
                ),
                **(
                    {"replay_candidates": replay_candidates}
                    if input_ownership == "snapshot" and replay_candidates is not None
                    else {}
                ),
            },
            stochastic=bool(reveals_config.stochastic or love_config.stochastic),
            seed=config.seed,
            seed_contract=SEED_CONTRACT,
        ),
        compatibility_mode=_lra_compatibility_mode(config),
    )
    result = LRAResult(regional_result, local_result, manifest)
    seal_lra_result(result)
    return result
