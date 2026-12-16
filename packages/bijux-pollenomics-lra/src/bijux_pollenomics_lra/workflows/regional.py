"""Workflows regional for the LRA engine."""

from __future__ import annotations

from dataclasses import replace

import pandas as pd

from bijux_pollenomics_lra.models.configuration import (
    RevealsConfig,
    RevealsDrawPrecision,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.randomness import stage_entropy
from bijux_pollenomics_lra.models.results import (
    RevealsResult,
)
from bijux_pollenomics_lra.models.supplied_pollen import (
    FIXED_TOTAL_POLLEN_COUNTS,
    POLLEN_PERCENTAGE_COMPOSITION,
    validate_fixed_total_pollen,
    validate_percentage_pollen,
)
from bijux_pollenomics_lra.models.validation import (
    DEFAULT_FALL_SPEED_PROFILE,
    LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE,
    _require_present_taxon_labels,
    fall_speed_bounds,
)
from bijux_pollenomics_lra.provenance.content_identity import seal_reveals_result
from bijux_pollenomics_lra.provenance.manifest import SEED_CONTRACT, build_manifest
from bijux_pollenomics_lra.reconstruction.regional import (
    _reconstruct_frame,
    _validate_repeat_pairing,
)
from bijux_pollenomics_lra.workflows.reveals_input_capture import capture_reveals_inputs


def run_reveals(
    pollen: pd.DataFrame,
    params: pd.DataFrame,
    config: RevealsConfig,
    *,
    ppe_draws: object | None = None,
    pollen_draws: object | None = None,
    input_ownership: str = "borrowed",
    supplied_pollen_contract: str | None = None,
    _defer_content_identity: bool = False,
) -> RevealsResult:
    """Run a Python regional REVEALS reconstruction.

    Borrowed per-sample DataFrame draws must carry the pollen taxon columns.
    When both draws are supplied, labelled pairs need unique, nonmissing repeat
    keys with identical typed index values, order, dtype, class and name within
    each sample; arrays denote positional pairing and record `positional-v1`.
    This changes manifest and content identity even when numerical results agree.
    The typed identity supports plain Index and RangeIndex with supported scalar
    labels and index dtypes; dtype metadata and unsupported index types are
    refused. A range index differs from an explicit integer index.
    Borrowed inputs can change concurrently; their manifest is not an atomic
    snapshot of consumed values, and unsupported typed input metadata is
    reported as a provenance refusal rather than an input identity. The
    per-sample repeat-axis receipt records only represented index identities;
    it does not establish sample source identity or shared scientific dependence.
    Snapshot ownership accepts positional draw arrays, not DataFrames.

    Sample coordinates are numeric output labels, not inferred ages or source
    IDs. Distinct known source values that collapse to one binary64 label and
    integers not exactly representable in binary64 are refused. Repeated equal
    labels remain permitted; caller-side sample identity stays separate.
    """
    if type(input_ownership) is not str or input_ownership not in {
        "borrowed",
        "snapshot",
    }:
        raise ValidationError("Unknown REVEALS input ownership")
    if supplied_pollen_contract is not None and (
        type(supplied_pollen_contract) is not str
        or supplied_pollen_contract
        not in {FIXED_TOTAL_POLLEN_COUNTS, POLLEN_PERCENTAGE_COMPOSITION}
        or input_ownership != "snapshot"
        or pollen_draws is None
    ):
        raise ValidationError(
            "Percentage pollen contract requires snapshot ownership and explicit draws"
            if type(supplied_pollen_contract) is str
            and supplied_pollen_contract == POLLEN_PERCENTAGE_COMPOSITION
            else "Fixed-total pollen contract requires snapshot ownership and explicit draws"
        )
    if isinstance(pollen, pd.DataFrame):
        _require_present_taxon_labels(pollen.columns[1:])
    if input_ownership == "snapshot":
        pollen, params, config, ppe_draws, pollen_draws = capture_reveals_inputs(
            pollen, params, config, ppe_draws, pollen_draws
        )
    if supplied_pollen_contract == FIXED_TOTAL_POLLEN_COUNTS:
        validate_fixed_total_pollen(
            pollen.iloc[:, 1:].to_numpy(dtype=object),
            pollen_draws,
            (len(pollen), config.iterations, pollen.shape[1] - 1),
        )
    elif supplied_pollen_contract == POLLEN_PERCENTAGE_COMPOSITION:
        validate_percentage_pollen(
            pollen_draws, (len(pollen), config.iterations, pollen.shape[1] - 1)
        )
    effective_seed, entropy_receipt = stage_entropy(
        config.seed,
        required=config.stochastic and (ppe_draws is None or pollen_draws is None),
    )
    table, deposition, samples = _reconstruct_frame(
        pollen,
        params,
        config.basin_type,
        config.basin_diameter_m,
        config.distance_weighting,
        config.iterations,
        config.region_cutoff_m,
        None,
        None,
        False,
        False,
        rng=effective_seed,
        stochastic=config.stochastic,
        ppe_draws=ppe_draws,
        pollen_draws=pollen_draws,
        output_dir=".",
        collect_samples=config.retain_samples,
        fall_speed_profile=config.fall_speed_profile,
        draw_precision=config.draw_precision,
    )
    manifest = build_manifest(
        "REVEALS",
        {
            **config.as_dict(),
            **entropy_receipt(),
            "paired_ppe_draws": ppe_draws is not None,
            "paired_pollen_draws": pollen_draws is not None,
            **_validate_repeat_pairing(pollen_draws, ppe_draws),
            **(
                {"supplied_pollen_contract": supplied_pollen_contract}
                if supplied_pollen_contract is not None
                else {}
            ),
            "equation": "Sugita-2007-B1",
            **(
                {"input_ownership": "snapshot"} if input_ownership == "snapshot" else {}
            ),
        },
        {
            "pollen": pollen,
            "params": params,
            **({"ppe_draws": ppe_draws} if ppe_draws is not None else {}),
            **({"pollen_draws": pollen_draws} if pollen_draws is not None else {}),
        },
        stochastic=config.stochastic,
        seed=config.seed,
        seed_contract=SEED_CONTRACT,
    )
    if config.draw_precision == RevealsDrawPrecision.UNROUNDED.value:
        manifest = replace(manifest, compatibility_mode="reveals-unrounded-v1")
    if config.fall_speed_profile == LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE:
        manifest = replace(
            manifest,
            compatibility_mode=(
                "landclimii-gpm-neutral-expanded-regional-unrounded-v1"
                if config.draw_precision == RevealsDrawPrecision.UNROUNDED.value
                else "landclimii-gpm-neutral-expanded-regional-v1"
            ),
            parameters={
                **manifest.parameters,
                "fall_speed_contract": {
                    "operation": "regional-reveals",
                    "domain_m_s": list(
                        fall_speed_bounds(
                            config.fall_speed_profile, config.distance_weighting
                        )
                    ),
                    "distance_weighting": config.distance_weighting,
                    "source_wrapper_domain_m_s": list(
                        fall_speed_bounds(
                            DEFAULT_FALL_SPEED_PROFILE, config.distance_weighting
                        )
                    ),
                    "reference_scope": "disqover-0.9.14-gpm-kernel-and-b1",
                    "wrapper_admission": "expanded-python-domain",
                },
            },
        )
    result = RevealsResult(table, deposition, manifest, samples)
    return result if _defer_content_identity else seal_reveals_result(result)
