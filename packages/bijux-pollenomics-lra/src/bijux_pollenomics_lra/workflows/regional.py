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
)
from bijux_pollenomics_lra.workflows.reveals_input_capture import (
    capture_labelled_draw_pairs,
    capture_positional_draw_pairs,
    capture_reveals_inputs,
    capture_reveals_sample_frame,
)


def run_reveals(
    pollen: pd.DataFrame,
    params: pd.DataFrame,
    config: RevealsConfig,
    *,
    ppe_draws: object | None = None,
    pollen_draws: object | None = None,
    input_ownership: str = "borrowed",
    supplied_pollen_contract: str | None = None,
    repeat_pairing_mode: str | None = None,
    _defer_content_identity: bool = False,
) -> RevealsResult:
    """Run a Python regional REVEALS reconstruction.

    Borrowed per-sample DataFrame draws must carry the pollen taxon columns.
    When both draws are supplied, labelled pairs need unique, nonmissing repeat
    keys with identical typed index values, order, dtype, class and name within
    each sample; paired positional arrays require `repeat_pairing_mode="positional"`
    and record `positional-v1`.
    This changes manifest and content identity even when numerical results agree.
    The typed identity supports plain Index and RangeIndex with supported scalar
    labels and index dtypes; dtype metadata and unsupported index types are
    refused. A range index differs from an explicit integer index.
    Paired labelled draws are captured into private numeric frames before
    validation and numerical work. Their receipt identifies the captured
    repeat axes, taxon order and converted values actually passed to REVEALS.
    Frame axes and values are read sequentially, so capture is not atomic
    across caller-owned objects; it does not establish source custody, sample
    identity or a biological dependence model. DataFrame attrs are not consumed
    or included in the capture. Captured-frame hashes use distinct input names;
    whole borrowed-input identity is explicitly unrecorded. These manifest
    and result hashes differ from previous labelled-pair runs.
    Object cells are validated
    before binary64 conversion; previously unnoticed inexact integer pollen
    counts in labelled draws may now be refused. Other borrowed input manifest
    values can still change concurrently.
    The associated sample frame is copied before use, and its coordinates are
    included as output labels, not authenticated sample identifiers.
    Paired positional draws are also copied before use and their represented
    values are recorded. Unsupported mutable objects are refused for paired
    positional capture. Snapshot ownership accepts positional arrays, not frames.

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
    pollen_draws, ppe_draws, captured_labelled = capture_labelled_draw_pairs(
        pollen_draws, ppe_draws
    )
    pollen_draws, ppe_draws, captured_positional = (
        capture_positional_draw_pairs(pollen_draws, ppe_draws)
        if not captured_labelled
        else (pollen_draws, ppe_draws, False)
    )
    if captured_labelled or captured_positional:
        pollen = capture_reveals_sample_frame(pollen)
    if repeat_pairing_mode is not None and (
        type(repeat_pairing_mode) is not str or repeat_pairing_mode != "positional"
    ):
        raise ValidationError("Unknown REVEALS repeat pairing mode")
    if captured_positional and repeat_pairing_mode != "positional":
        raise ValidationError(
            "Paired positional draws require explicit positional repeat pairing"
        )
    if captured_labelled and repeat_pairing_mode is not None:
        raise ValidationError("Labelled repeat draws cannot use positional pairing")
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
    table, deposition, samples, pairing = _reconstruct_frame(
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
        captured_labelled_draws=captured_labelled,
        captured_positional_draws=captured_positional,
    )
    manifest = build_manifest(
        "REVEALS",
        {
            **config.as_dict(),
            **entropy_receipt(),
            "paired_ppe_draws": ppe_draws is not None,
            "paired_pollen_draws": pollen_draws is not None,
            **pairing,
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
            **(
                {"captured_ppe_draws" if captured_labelled else "ppe_draws": ppe_draws}
                if ppe_draws is not None
                else {}
            ),
            **(
                {
                    "captured_pollen_draws"
                    if captured_labelled
                    else "pollen_draws": pollen_draws
                }
                if pollen_draws is not None
                else {}
            ),
        },
        stochastic=config.stochastic,
        seed=config.seed,
        seed_contract=SEED_CONTRACT,
    )
    if captured_labelled:
        identity = dict(manifest.parameters["typed_input_identity"])
        identity["refusals"] = {
            **identity["refusals"],
            "ppe_draws": "whole borrowed input identity was not captured",
            "pollen_draws": "whole borrowed input identity was not captured",
        }
        manifest = replace(
            manifest,
            parameters={**manifest.parameters, "typed_input_identity": identity},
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
