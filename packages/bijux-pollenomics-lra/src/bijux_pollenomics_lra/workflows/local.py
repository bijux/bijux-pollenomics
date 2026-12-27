"""Workflows local for the LRA engine."""

from __future__ import annotations

from dataclasses import replace
from typing import cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.configuration import (
    PARTITIONED_ANALYTICAL_DEPOSITION,
    SHARED_LOCAL_DRAW_PROFILE,
    LoveConfig,
    LoveMethod,
    OptimizedLoveProfile,
    RegionalDrawLoveConfig,
)
from bijux_pollenomics_lra.models.errors import ConvergenceError, ValidationError
from bijux_pollenomics_lra.models.randomness import love_stage_entropy
from bijux_pollenomics_lra.models.regional_draw_source import RegionalCoverDrawSource
from bijux_pollenomics_lra.models.results import LoveResult
from bijux_pollenomics_lra.models.supplied_pollen import (
    FIXED_TOTAL_POLLEN_COUNTS,
    POLLEN_PERCENTAGE_COMPOSITION,
    validate_fixed_total_pollen,
    validate_percentage_pollen,
)
from bijux_pollenomics_lra.models.validation import (
    LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE as LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
)
from bijux_pollenomics_lra.models.validation import (
    _reject_nested_taxon_labels,
    _require_present_taxon_labels,
    _validate_draw_taxa,
    frame,
    sample_counts,
)
from bijux_pollenomics_lra.models.validation import (
    normalise_parameters as normalise_parameters,
)
from bijux_pollenomics_lra.optimization.solver import (
    ReplayOptimizer,
    SimplexSLSQPOptimizer,
)
from bijux_pollenomics_lra.provenance.content_identity import seal_love_result
from bijux_pollenomics_lra.provenance.manifest import SEED_CONTRACT, build_manifest
from bijux_pollenomics_lra.reconstruction.analytical import (
    LOVEr,
    analytical_mean_status,
)
from bijux_pollenomics_lra.reconstruction.composition import (
    MAX_COVARIANCE_ENTRIES,
    condition_love_cover,
    conditioned_draw_covariance,
)
from bijux_pollenomics_lra.reconstruction.inputs import (
    _regional_cover_draws,
    _summary_frames,
)
from bijux_pollenomics_lra.reconstruction.optimized import LOVEoptim
from bijux_pollenomics_lra.version import COMPATIBILITY_MODE as COMPATIBILITY_MODE
from bijux_pollenomics_lra.workflows.love_input_capture import capture_love_inputs
from bijux_pollenomics_lra.workflows.love_preparation import (
    _prepare_love_params as _prepare_love_params,
)
from bijux_pollenomics_lra.workflows.love_preparation import (
    _prepare_regional_table,
    _validate_draw_only_inputs,
)
from bijux_pollenomics_lra.workflows.love_preparation import (
    love_compatibility_mode as love_compatibility_mode,
)
from bijux_pollenomics_lra.workflows.ring_identity import bind_ring_identities


def run_love(
    local_pollen: pd.DataFrame,
    regional_pollen: pd.DataFrame | None,
    params: pd.DataFrame,
    rings: pd.DataFrame,
    config: LoveConfig | RegionalDrawLoveConfig,
    *,
    replay_candidates: object | None = None,
    regional_cover_draws: object | None = None,
    local_ppe_draws: object | None = None,
    local_count_draws: object | None = None,
    supplied_pollen_contract: str | None = None,
    input_ownership: str = "borrowed",
    _draw_source: RegionalCoverDrawSource | None = None,
    _local_site_id: str | None = None,
    _local_sample_id: str | None = None,
    _defer_content_identity: bool = False,
) -> LoveResult:
    """Run analytical or optimized Python LOVE for one paired sample.

    Ring-taxon-preserving optimized LOVE requires radii in metres and circular
    annulus and terrestrial areas in square metres. Annulus areas must agree
    with the radii within a relative tolerance of 1e-8; terrestrial area must
    lie between zero and the supplied annulus area. Unrepresentable positive
    area support is refused. The DISQOVER source profile instead preserves its
    historical area-ratio and warning behavior for replay.

    Ring-taxon-preserving optimized LOVE also refuses nonfinite or negative
    source kernel factors and zero factors in rings with terrestrial support;
    these checks do not establish physical kernel validity.

    Analytical LOVE can opt into ``finite-positive-v1`` deposition admission.
    For evaluated rings, source-calculated local and regional factors must be
    finite and positive; positive regional contributions must survive the
    correction arithmetic. This does not qualify physical deposition support.
    The default retains the source-compatible behavior.

    Labelled regional-cover, replay-candidate and optimized local-count tables
    must have the same taxon columns, in order, as the pollen input. Nested
    labelled values are refused. Unlabelled arrays and sequences use that
    order positionally. Source-profile analytical local PPE and count draws
    require three-dimensional positional tensors. The shared-repeat profile
    joins top-level labelled frames by their repeat and taxon identities.

    Supplied regional-cover draws must be fractions between zero and one whose
    sum is within ``taxa * 0.000005 + 1e-12`` of one, allowing the historical
    REVEALS percentage rounding. Admitted values are used without normalization.
    """
    if type(input_ownership) is not str or input_ownership not in {
        "borrowed",
        "snapshot",
    }:
        raise ValidationError("Unknown LOVE input ownership")
    if config.method == "analytical":
        for value, name in (
            (local_ppe_draws, "local_ppe_draws"),
            (local_count_draws, "local_count_draws"),
        ):
            if value is not None:
                _reject_nested_taxon_labels(
                    value,
                    name,
                    allow_top_level=config.local_draw_profile
                    == SHARED_LOCAL_DRAW_PROFILE,
                )
    if supplied_pollen_contract is not None and (
        type(supplied_pollen_contract) is not str
        or supplied_pollen_contract
        not in {FIXED_TOTAL_POLLEN_COUNTS, POLLEN_PERCENTAGE_COMPOSITION}
        or input_ownership != "snapshot"
        or local_count_draws is None
    ):
        raise ValidationError(
            "Percentage pollen contract requires snapshot ownership and explicit draws"
            if type(supplied_pollen_contract) is str
            and supplied_pollen_contract == POLLEN_PERCENTAGE_COMPOSITION
            else "Fixed-total pollen contract requires snapshot ownership and explicit draws"
        )
    if _draw_source is not None:
        if (
            not isinstance(_draw_source, RegionalCoverDrawSource)
            or regional_cover_draws is not _draw_source.values
        ):
            if input_ownership == "snapshot":
                raise ValidationError(
                    "LOVE snapshot requires the exact authenticated draw source"
                )
            raise ValidationError(
                "Draw-only LOVE requires the named analytical profile and exact taxon axis",
                reason_code="invalid_draw_only_love",
            )
        if (
            input_ownership == "snapshot"
            and type(_draw_source) is not RegionalCoverDrawSource
        ):
            raise ValidationError(
                "LOVE snapshot requires the exact authenticated draw source"
            )
        _draw_source = RegionalCoverDrawSource._validated_capture(
            _draw_source, cast(np.ndarray, regional_cover_draws)
        )
        regional_cover_draws = _draw_source.values
    for pollen in (local_pollen, regional_pollen):
        if isinstance(pollen, pd.DataFrame):
            _require_present_taxon_labels(pollen.columns[1:])
    if input_ownership == "snapshot":
        if any(
            value is not None and type(value) is not str
            for value in (_local_site_id, _local_sample_id)
        ):
            raise ValidationError("LOVE snapshot requires ordinary source identifiers")
        (
            local_pollen,
            regional_pollen,
            params,
            rings,
            config,
            replay_candidates,
            regional_cover_draws,
            local_ppe_draws,
            local_count_draws,
        ) = capture_love_inputs(
            local_pollen,
            regional_pollen,
            params,
            rings,
            config,
            replay_candidates,
            regional_cover_draws,
            local_ppe_draws,
            local_count_draws,
            _draw_source,
        )
    local_table = frame(local_pollen, "local_pollen")
    regional_table = _prepare_regional_table(
        regional_pollen, config, _draw_source, frame
    )
    _, taxa, _ = sample_counts(local_table, "local_pollen")
    if supplied_pollen_contract is not None:
        supplied = np.asarray(local_count_draws, dtype=object)
        shape = (
            (config.repeats, len(taxa))
            if config.method == "optimized"
            or config.local_draw_profile == "shared-local-repeat-v1"
            else (config.repeats, config.max_ring, len(taxa))
        )
        if supplied_pollen_contract == FIXED_TOTAL_POLLEN_COUNTS:
            validate_fixed_total_pollen(
                local_table.iloc[:, 1:].to_numpy(dtype=object),
                supplied[np.newaxis, ...],
                (1, *shape),
            )
        else:
            validate_percentage_pollen(supplied, shape)
    if regional_table is not None:
        _, regional_taxa, _ = sample_counts(regional_table, "regional_pollen")
        if taxa != regional_taxa:
            raise ValidationError(
                "Local and regional pollen taxa must agree exactly in name and order"
            )
    _validate_draw_only_inputs(
        _draw_source,
        regional_table,
        params,
        config,
        _local_site_id,
        _local_sample_id,
        taxa,
        regional_cover_draws,
        frame,
    )
    _regional_cover_draws(
        regional_cover_draws, config.repeats, taxa, allow_vector=False
    )
    love_params = _prepare_love_params(params, taxa, config)
    effective_seed, entropy_receipt = love_stage_entropy(config, replay_candidates)

    if config.method == LoveMethod.ANALYTICAL.value:
        if replay_candidates is not None:
            raise ValidationError(
                "Analytical LOVE does not consume optimizer candidates"
            )
        analytical_raw = LOVEr(
            local_table,
            regional_table,
            love_params,
            rings,
            config.max_ring,
            repeats=config.repeats,
            rng=effective_seed,
            stochastic=config.stochastic,
            regional_cover_draws=regional_cover_draws,
            local_ppe_draws=local_ppe_draws,
            local_count_draws=local_count_draws,
            return_samples=True,
            draw_source=_draw_source,
            local_draw_profile=config.local_draw_profile,
            deposition_profile=config.analytical_deposition_profile,
        )
        if not bool(analytical_raw["valid_ring"].any()):
            raise ValidationError(
                "No requested local ring is supported by analytical LOVE geometry",
                reason_code="no_valid_local_rings",
            )
        cover = {
            "mean": analytical_raw["Mean"],
            "q10": analytical_raw["Q10"],
            "q90": analytical_raw["Q90"],
            "sd": analytical_raw["SD"],
        }
        auxiliary: dict[str, object] = {
            "Kreg": analytical_raw["Kreg"],
            "Kloc": analytical_raw["Kloc"],
            "valid_ring": analytical_raw["valid_ring"],
            "raw_outlier_draw_accounting": analytical_raw["OutlierDrawAccounting"],
            "raw_mean_cell_status": analytical_mean_status(
                analytical_raw["Mean"], analytical_raw["valid_ring"]
            ),
        }
        raw_samples = analytical_raw["samples"]
        cover_samples = raw_samples
        if config.analytical_cover_policy == "clip-and-renormalize":
            auxiliary.update(
                {f"raw_cover_{name}": value for name, value in cover.items()}
            )
            supported_rings = analytical_raw["valid_ring"].to_numpy(dtype=bool)
            cover_samples, draw_status = condition_love_cover(
                raw_samples, analytical_raw["valid_ring"].to_numpy(dtype=bool)
            )
            status_columns = [f"ring_{i + 1}" for i in range(len(supported_rings))]
            auxiliary["cover_draw_status"] = pd.DataFrame(
                draw_status,
                columns=status_columns,
                index=pd.RangeIndex(config.repeats, name="draw"),
            )
            accounting = pd.DataFrame(
                {
                    "ring": status_columns,
                    "radius_m": analytical_raw["Mean"].index.to_numpy(dtype=float),
                    "supported": supported_rings,
                    "attempted": np.where(supported_rings, config.repeats, 0),
                    "valid": (draw_status == "valid").sum(axis=0),
                    "zero_positive_mass": (draw_status == "zero_positive_mass").sum(
                        axis=0
                    ),
                    "nonfinite": (draw_status == "nonfinite").sum(axis=0),
                }
            )
            accounting["failed"] = (
                accounting["zero_positive_mass"] + accounting["nonfinite"]
            )
            auxiliary["cover_draw_accounting"] = accounting
            if config.retain_samples:
                entry_count = len(supported_rings) * len(taxa) ** 2
                if entry_count > MAX_COVARIANCE_ENTRIES:
                    auxiliary["cover_draw_covariance_disposition"] = {
                        "status": "not_computed_resource_limit",
                        "requested_entries": entry_count,
                        "max_entries": MAX_COVARIANCE_ENTRIES,
                    }
                else:
                    auxiliary["cover_draw_covariance"] = conditioned_draw_covariance(
                        cover_samples, draw_status, taxa
                    )
            adjusted = _summary_frames(
                cover_samples,
                analytical_raw["Mean"].index.to_numpy(dtype=float),
                taxa,
                include_sd=True,
            )
            cover = {
                "mean": adjusted["mean"],
                "q10": adjusted["Q10"],
                "q90": adjusted["Q90"],
                "sd": adjusted["SD"],
            }
        analytical_samples: dict[str, np.ndarray] = (
            {"cover": cover_samples, "raw_cover": raw_samples}
            if config.retain_samples
            else {}
        )
        if config.retain_samples and "local_ppe_realizations" in analytical_raw:
            analytical_samples["local_ppe"] = analytical_raw["local_ppe_realizations"]
            analytical_samples["local_counts"] = analytical_raw[
                "local_count_realizations"
            ]
        result = LoveResult(
            method=config.method,
            cover=cover,
            outlier=analytical_raw["Outlier"],
            outlier_quantile=analytical_raw["OutlierQant"],
            auxiliary=auxiliary,
            samples=analytical_samples,
            manifest=replace(
                build_manifest(
                    (
                        "LOVE-analytical-clip-and-renormalize"
                        if config.analytical_cover_policy == "clip-and-renormalize"
                        else "LOVE-analytical"
                    ),
                    {
                        **config.as_dict(),
                        "effective_options_contract": "love-effective-options.v1",
                        **entropy_receipt(),
                        **(
                            {"input_ownership": "snapshot"}
                            if input_ownership == "snapshot"
                            else {}
                        ),
                        **(
                            {
                                "regional_input_kind": "multisite_cover_draws",
                                "regional_draw_source": _draw_source.as_provenance(),
                                "local_site_id": _local_site_id,
                                "local_sample_id": _local_sample_id,
                                "regional_cohort_overlap": _local_site_id
                                in _draw_source.regional_site_ids,
                            }
                            if _draw_source is not None
                            else {}
                        ),
                        "paired_regional_cover_draws": regional_cover_draws is not None,
                        **(
                            {"regional_draw_taxon_axis": "labelled-columns"}
                            if isinstance(regional_cover_draws, pd.DataFrame)
                            else {}
                        ),
                        "paired_local_ppe_draws": local_ppe_draws is not None,
                        "paired_local_count_draws": local_count_draws is not None,
                        **(
                            {"supplied_pollen_contract": supplied_pollen_contract}
                            if supplied_pollen_contract is not None
                            else {}
                        ),
                        "equations": ["Sugita-2007-6", "Sugita-2007-7"],
                        "source_geometry": (
                            "ordered-radial-partition-v1"
                            if config.analytical_deposition_profile
                            == PARTITIONED_ANALYTICAL_DEPOSITION
                            else "disqover-0.9.14"
                        ),
                        **(
                            {"radial_partition": analytical_raw["radial_partition"]}
                            if "radial_partition" in analytical_raw
                            else {}
                        ),
                        **(
                            {
                                "cover_conditioning": "valid-draws-per-ring",
                                "cover_draw_accounting": accounting.to_dict(
                                    orient="records"
                                ),
                            }
                            if config.analytical_cover_policy == "clip-and-renormalize"
                            else {}
                        ),
                    },
                    {
                        "local_pollen": local_table,
                        **(
                            {"regional_pollen": regional_table}
                            if regional_table is not None
                            else {}
                        ),
                        "params": params,
                        "rings": rings,
                        **(
                            {
                                "effective_local_ppe": analytical_raw[
                                    "local_ppe_realizations"
                                ],
                                "effective_local_counts": analytical_raw[
                                    "local_count_realizations"
                                ],
                            }
                            if "local_ppe_realizations" in analytical_raw
                            else {}
                        ),
                        **(
                            {"regional_draw_source": _draw_source.as_provenance()}
                            if _draw_source is not None
                            else {}
                        ),
                        **(
                            {"regional_cover_draws": regional_cover_draws}
                            if regional_cover_draws is not None
                            else {}
                        ),
                        **(
                            {"local_ppe_draws": local_ppe_draws}
                            if local_ppe_draws is not None
                            else {}
                        ),
                        **(
                            {"local_count_draws": local_count_draws}
                            if local_count_draws is not None
                            else {}
                        ),
                    },
                    stochastic=config.stochastic,
                    seed=config.seed,
                    seed_contract=SEED_CONTRACT,
                ),
                compatibility_mode=love_compatibility_mode(config),
            ),
        )
        if config.ring_identity_profile == "ordered-ring-id-v1":
            result = bind_ring_identities(
                result, rings, config.max_ring, config.repeats
            )
        return result if _defer_content_identity else seal_love_result(result)

    if not isinstance(config, LoveConfig):
        raise ValidationError(
            "Draw-only LOVE supports the analytical method only",
            reason_code="invalid_draw_only_love",
        )
    if regional_table is None:
        raise ValidationError(
            "Regional pollen is required for optimized LOVE",
            reason_code="regional_pollen_required",
        )
    if local_ppe_draws is not None:
        raise ValidationError(
            "Optimized LOVE does not consume local_ppe_draws in this profile"
        )
    if (
        replay_candidates is not None
        and config.optimizer_backend != "scipy.differential_evolution"
    ):
        raise ValidationError(
            "Candidate replay cannot select another optimizer backend"
        )
    if replay_candidates is not None:
        _validate_draw_taxa(replay_candidates, taxa, "replay_candidates")
        _reject_nested_taxon_labels(
            replay_candidates, "replay_candidates", allow_top_level=True
        )
        if isinstance(replay_candidates, (pd.DataFrame, pd.Series)):
            replay_candidates = replay_candidates.to_numpy(copy=True)
    optimizer = (
        ReplayOptimizer(cast(np.ndarray, replay_candidates))
        if replay_candidates is not None
        else SimplexSLSQPOptimizer()
        if config.optimizer_backend == "scipy.slsqp-simplex-uniform"
        else None
    )
    raw = LOVEoptim(
        local_table,
        regional_table,
        love_params,
        rings,
        config.max_ring,
        repeats=config.repeats,
        rng=effective_seed,
        stochastic=config.stochastic,
        regional_cover_draws=regional_cover_draws,
        local_count_draws=local_count_draws,
        optimizer=optimizer,
        itermax=config.optimizer_iterations,
        max_evaluations=config.optimizer_max_evaluations,
        tolerance=config.optimizer_tolerance,
        return_samples=config.retain_samples,
        optimized_profile=config.optimized_profile,
        output_policy=config.optimized_output_policy,
    )
    if not raw["optimizers"]:
        raise ValidationError(
            "No requested local ring has usable terrestrial area",
            reason_code="no_valid_local_rings",
        )
    if any(not diagnostic.success for diagnostic in raw["optimizers"]):
        raise ConvergenceError(
            [diagnostic.as_dict() for diagnostic in raw["optimizers"]]
        )
    cover = {
        "mean": raw["cover"]["mean"],
        "q10": raw["cover"]["Q10"],
        "q90": raw["cover"]["Q90"],
    }
    pollen_percentages = {
        "mean": raw["pollenpercentages"]["mean"],
        "q10": raw["pollenpercentages"]["Q10"],
        "q90": raw["pollenpercentages"]["Q90"],
    }
    samples: dict[str, np.ndarray] = {}
    if config.retain_samples:
        samples = {
            "cover": raw["cover_samples"],
            "pollen_percentages": raw["pollen_samples"],
        }
    result = LoveResult(
        method=config.method,
        cover=cover,
        pollen_percentages=pollen_percentages,
        objective_values=raw["mBestValue"],
        diagnostics=raw["optimizers"],
        auxiliary={
            "K": raw["K"],
            "terrestrial_fraction": raw["terrestrial_fraction"],
        },
        samples=samples,
        manifest=replace(
            build_manifest(
                (
                    "LOVE-optimized-ring-taxon-preserving"
                    if config.optimized_profile
                    in {
                        OptimizedLoveProfile.RING_TAXON_PRESERVING.value,
                        OptimizedLoveProfile.ORDERED_RADIAL_PARTITION.value,
                    }
                    else "LOVE-optimized"
                ),
                {
                    **config.as_dict(),
                    "effective_options_contract": "love-effective-options.v1",
                    "optimized_output_policy": config.optimized_output_policy,
                    **entropy_receipt(),
                    **(
                        {"input_ownership": "snapshot"}
                        if input_ownership == "snapshot"
                        else {}
                    ),
                    "optimizer_backend": (
                        "candidate-replay"
                        if replay_candidates is not None
                        else config.optimizer_backend
                    ),
                    "candidate_count": (
                        len(np.asarray(replay_candidates))
                        if replay_candidates is not None
                        else None
                    ),
                    "paired_regional_cover_draws": regional_cover_draws is not None,
                    **(
                        {"regional_draw_taxon_axis": "labelled-columns"}
                        if isinstance(regional_cover_draws, pd.DataFrame)
                        else {}
                    ),
                    **(
                        {"local_count_draw_taxon_axis": "labelled-columns"}
                        if isinstance(local_count_draws, pd.DataFrame)
                        else {}
                    ),
                    "paired_local_count_draws": local_count_draws is not None,
                    **(
                        {"local_support_by_ring": raw["local_support_by_ring"]}
                        if "local_support_by_ring" in raw
                        else {}
                    ),
                    **(
                        {"supplied_pollen_contract": supplied_pollen_contract}
                        if supplied_pollen_contract is not None
                        else {}
                    ),
                    "source_quirks": [
                        "calK_forces_peatland",
                        "sampled_PPE_vector_is_not_used_by_reference_objective",
                    ],
                },
                {
                    "local_pollen": local_table,
                    "regional_pollen": regional_table,
                    "params": params,
                    "rings": rings,
                    **(
                        {"regional_cover_draws": regional_cover_draws}
                        if regional_cover_draws is not None
                        else {}
                    ),
                    **(
                        {"local_count_draws": local_count_draws}
                        if local_count_draws is not None
                        else {}
                    ),
                    **(
                        {"replay_candidates": replay_candidates}
                        if replay_candidates is not None
                        else {}
                    ),
                },
                stochastic=config.stochastic,
                seed=config.seed,
                seed_contract=SEED_CONTRACT,
            ),
            compatibility_mode=love_compatibility_mode(config),
        ),
    )
    if config.ring_identity_profile == "ordered-ring-id-v1":
        result = bind_ring_identities(result, rings, config.max_ring, config.repeats)
    return result if _defer_content_identity else seal_love_result(result)


def run_love_from_regional_draws(
    local_pollen: pd.DataFrame,
    draw_source: RegionalCoverDrawSource,
    params: pd.DataFrame,
    rings: pd.DataFrame,
    config: RegionalDrawLoveConfig,
    *,
    local_site_id: str,
    local_sample_id: str,
    local_ppe_draws: object | None = None,
    local_count_draws: object | None = None,
    supplied_pollen_contract: str | None = None,
    input_ownership: str = "borrowed",
) -> LoveResult:
    """Run named analytical LOVE from authenticated regional cover draw claims.

    The host authenticates source-file digests before constructing draw_source.
    For either ownership mode, one source capture is revalidated against its
    selected tensor digest and axes and sealed before LOVE consumes it. This
    does not authenticate the parent files. A regional-cohort overlap is recorded
    as a method control, never a held-out result. No regional pollen row is
    invented for numerical or manifest input.
    """
    if not isinstance(draw_source, RegionalCoverDrawSource):
        raise ValidationError("A typed regional draw source is required")
    if any(
        not isinstance(value, str) or not value.strip()
        for value in (local_site_id, local_sample_id)
    ):
        raise ValidationError("Local site and sample identities are required")
    if config.repeats != len(draw_source.draw_ids):
        raise ValidationError(
            "LOVE repeat count must equal the selected regional draw count",
            reason_code="regional_draw_count_mismatch",
        )
    return run_love(
        local_pollen,
        None,
        params,
        rings,
        config,
        regional_cover_draws=draw_source.values,
        local_ppe_draws=local_ppe_draws,
        local_count_draws=local_count_draws,
        supplied_pollen_contract=supplied_pollen_contract,
        input_ownership=input_ownership,
        _draw_source=draw_source,
        _local_site_id=local_site_id,
        _local_sample_id=local_sample_id,
    )
