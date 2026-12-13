"""Workflows series for the LRA engine."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from fractions import Fraction
from numbers import Integral, Real
from typing import Any, cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.configuration import (
    LRAConfig,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.results import (
    LRAResult,
    LRASeriesResult,
)
from bijux_pollenomics_lra.models.series_coordinates import SeriesCoordinateContract
from bijux_pollenomics_lra.models.supplied_pollen import (
    FIXED_TOTAL_POLLEN_COUNTS,
    POLLEN_PERCENTAGE_COMPOSITION,
)
from bijux_pollenomics_lra.models.validation import (
    _require_present_taxon_labels,
    _taxon_labels,
    frame,
)
from bijux_pollenomics_lra.provenance.content_identity import seal_series_result
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.provenance.manifest import SEED_CONTRACT, build_manifest
from bijux_pollenomics_lra.workflows.paired import (
    _lra_compatibility_mode,
    _seed_from_sequence,
    run_lra,
)
from bijux_pollenomics_lra.workflows.paired_input_capture import capture_paired_inputs
from bijux_pollenomics_lra.workflows.reveals_input_capture import (
    _copy_value,
    reject_capture_metadata,
)


def _pairing_coordinates(
    values: pd.Series,
) -> tuple[np.ndarray, list[tuple[int, int]]]:
    """Preserve exact identities alongside coordinates used by the model."""
    coordinates_list: list[float] = []
    identities: list[tuple[int, int]] = []
    # Preserve original object scalars: pandas numeric coercion can round a large
    # integer when another row is a fractional float, before any later check.
    for original in values.tolist():
        is_real = isinstance(original, Real)
        if isinstance(original, (bool, np.bool_)) or not is_real:
            raise ValidationError(
                "LRA series coordinates must be numeric scalars, excluding booleans",
                reason_code="invalid_coordinate_type",
            )
        try:
            converted = float(original)
        except (OverflowError, ValueError) as error:
            raise ValidationError("LRA series coordinates must be finite") from error
        if not np.isfinite(converted):
            raise ValidationError("LRA series coordinates must be finite")
        # Python integer comparison avoids NumPy implicitly promoting both sides.
        if isinstance(original, Integral) and int(converted) != int(original):
            raise ValidationError(
                "LRA series integer coordinates must be exactly representable as binary64",
                reason_code="coordinate_precision_loss",
            )
        # Compare trusted numeric representations by their exact rational value.
        # Arbitrary Real implementations can override equality or conversion and
        # cannot establish an identity suitable for matching two observations.
        if type(original) is int:
            identity = (original, 1)
        elif type(original) is Fraction:
            identity = (original.numerator, original.denominator)
        elif type(original) is float:
            identity = original.as_integer_ratio()
        elif isinstance(original, np.generic) and type(original) is original.dtype.type:
            if np.issubdtype(original.dtype, np.integer):
                identity = (int(original), 1)
            elif np.issubdtype(original.dtype, np.floating):
                identity = cast(np.floating, original).as_integer_ratio()
            else:
                raise ValidationError("LRA series coordinate identity is unsupported")
        else:
            raise ValidationError("LRA series coordinate identity is unsupported")
        identities.append(identity)
        coordinates_list.append(converted)
    coordinates = np.asarray(coordinates_list, dtype=float)
    if len(np.unique(coordinates)) != len(coordinates):
        raise ValidationError(
            "LRA series coordinates must be unique after binary64 conversion",
            reason_code="duplicate_coordinate",
        )
    return coordinates, identities


def _pairing_positions(
    local_identities: list[tuple[int, int]], regional_identities: list[tuple[int, int]]
) -> list[int]:
    """Match exact local keys to their regional row positions."""
    local_keys = set(local_identities)
    regional_keys = set(regional_identities)
    if local_keys != regional_keys:
        missing_local = len(regional_keys - local_keys)
        missing_regional = len(local_keys - regional_keys)
        raise ValidationError(
            "Local/regional coordinates do not match; "
            f"missing local count={missing_local}, missing regional count={missing_regional}"
        )
    regional_lookup = {
        identity: position for position, identity in enumerate(regional_identities)
    }
    return [regional_lookup[identity] for identity in local_identities]


_POSITIONAL_SEED_PROFILE = "position-v1"
_COORDINATE_SEED_PROFILE = "coordinate-rational-sha256-v1"


def _coordinate_child_seed(seed: Any, identity: tuple[int, int]) -> int:
    """Derive an order-independent seed from exact pairing identity and entropy."""
    entropy = np.random.SeedSequence(seed).generate_state(4, dtype=np.uint32)
    digest = sha256_object(
        {
            "profile": _COORDINATE_SEED_PROFILE,
            "entropy_words": [int(value) for value in entropy],
            "numerator_hex": hex(identity[0]),
            "denominator_hex": hex(identity[1]),
        }
    )
    return int(digest, 16)


def _coordinate_child_seeds(seed: Any, identities: list[tuple[int, int]]) -> list[int]:
    """Refuse duplicate downstream stage seed values before any model runs."""
    seeds = [_coordinate_child_seed(seed, identity) for identity in identities]
    _require_distinct_stage_seeds(seeds, profile="Coordinate-derived")
    return seeds


def _require_distinct_stage_seeds(seeds: list[int], *, profile: str) -> None:
    """Check actual paired-stage identifiers before any child can run."""
    seen: set[int] = set()
    for child in seeds:
        for stage in np.random.SeedSequence(child).spawn(2):
            value = _seed_from_sequence(stage)
            if value in seen:
                raise ValidationError(
                    f"{profile} series stage seeds collide",
                    reason_code="series_seed_collision",
                )
            seen.add(value)


def _capture_coordinate_draws(
    draws: object, identities: list[tuple[int, int]], stage: str
) -> dict[tuple[int, int], object]:
    """Capture an exact, complete coordinate-to-draw relation before any run."""
    if type(draws) not in (list, tuple) or not draws:
        raise ValidationError(f"{stage} draws require nonempty coordinate pairs")
    coordinates: list[object] = []
    values: list[object] = []
    for entry in cast(list[Any] | tuple[Any, ...], draws):
        if type(entry) not in (list, tuple) or len(entry) != 2:
            raise ValidationError(f"{stage} draws require coordinate pairs")
        coordinates.append(entry[0])
        values.append(entry[1])
    _, keys = _pairing_coordinates(pd.Series(coordinates, dtype=object))
    if set(keys) != set(identities):
        raise ValidationError(f"{stage} draw coordinates must match the series")
    reject_capture_metadata((), tuple(values))
    captured = [_copy_value(value) for value in values]
    return dict(zip(keys, captured, strict=True))


def run_lra_series(
    local_pollen: pd.DataFrame,
    regional_pollen: pd.DataFrame,
    params: pd.DataFrame,
    rings: pd.DataFrame,
    config: LRAConfig,
    *,
    replay_candidates: object | None = None,
    input_ownership: str = "borrowed",
    series_seed_profile: str = _POSITIONAL_SEED_PROFILE,
    coordinate_contract: SeriesCoordinateContract | str | None = None,
    regional_pollen_draws_by_coordinate: object | None = None,
    regional_pollen_contract: str | None = None,
    local_pollen_draws_by_coordinate: object | None = None,
    local_pollen_contract: str | None = None,
) -> LRASeriesResult:
    """Run paired LRA reconstructions for all exactly matching coordinates.

    The first column of each pollen table is the pairing key.  Duplicate keys,
    missing counterparts, and differing taxon order are rejected rather than
    implicitly interpolated or re-ordered. The optional coordinate seed profile
    makes a seeded child's streams independent of row order and unrelated rows;
    the numeric pairing key does not establish a scientific coordinate meaning.
    An optional coordinate contract records caller-declared, identical axis
    semantics and a decision identity; it does not verify the assertion. The
    explicit "numeric-only-v1" contract preserves historical pairing behavior.
    Omitting the contract preserves historical pairing and manifest identity.
    Supplied stage draws are coordinate/draw pairs with complete exact keys; each
    supplied stage requires a representation contract and snapshot ownership.
    Arrays use the common pollen-table taxon order and do not carry their own
    labels. These declarations do not establish a sampling law.
    """
    if coordinate_contract is None:
        admitted_contract: dict[str, object] | None = None
    elif type(coordinate_contract) is str and coordinate_contract == "numeric-only-v1":
        admitted_contract = {"profile": "numeric-only-v1"}
    elif type(coordinate_contract) is SeriesCoordinateContract:
        admitted_contract = coordinate_contract.admitted()
    else:
        raise ValidationError("Unknown LRA series coordinate contract")
    if type(series_seed_profile) is not str or series_seed_profile not in {
        _POSITIONAL_SEED_PROFILE,
        _COORDINATE_SEED_PROFILE,
    }:
        raise ValidationError("Unknown LRA series seed profile")
    if series_seed_profile == _COORDINATE_SEED_PROFILE and config.seed is None:
        raise ValidationError("Coordinate-derived series seeds require a parent seed")
    if type(input_ownership) is not str or input_ownership not in {
        "borrowed",
        "snapshot",
    }:
        raise ValidationError("Unknown LRA series input ownership")
    for pollen in (local_pollen, regional_pollen):
        if isinstance(pollen, pd.DataFrame):
            _require_present_taxon_labels(pollen.columns[1:])
    if input_ownership == "snapshot":
        local_pollen, regional_pollen, params, rings, config, replay_candidates = (
            capture_paired_inputs(
                local_pollen, regional_pollen, params, rings, config, replay_candidates
            )
        )
    local = frame(local_pollen, "local_pollen")
    regional = frame(regional_pollen, "regional_pollen")
    if _taxon_labels(local.columns[1:]) != _taxon_labels(regional.columns[1:]):
        raise ValidationError(
            "Local and regional series must have identical taxon columns"
        )
    local_coordinates, local_identities = _pairing_coordinates(local.iloc[:, 0])
    _, regional_identities = _pairing_coordinates(regional.iloc[:, 0])
    regional_positions = _pairing_positions(local_identities, regional_identities)
    supplied = (
        (regional_pollen_draws_by_coordinate, regional_pollen_contract, "regional"),
        (local_pollen_draws_by_coordinate, local_pollen_contract, "local"),
    )
    for draws, contract, stage in supplied:
        if (draws is None) != (contract is None):
            raise ValidationError(
                f"{stage} series draws require a representation contract"
            )
    for _, contract, stage in supplied:
        if contract is not None and (
            type(contract) is not str
            or contract
            not in (FIXED_TOTAL_POLLEN_COUNTS, POLLEN_PERCENTAGE_COMPOSITION)
        ):
            raise ValidationError(
                f"Unknown {stage} series pollen representation contract"
            )
    if any(draws is not None for draws, _, _ in supplied) and (
        input_ownership != "snapshot" or not config.couple_regional_draws
    ):
        raise ValidationError(
            "Series pollen draws require snapshot ownership and coupled regional draws"
        )
    regional_draw_map = (
        _capture_coordinate_draws(
            regional_pollen_draws_by_coordinate, local_identities, "regional"
        )
        if regional_pollen_draws_by_coordinate is not None
        else None
    )
    local_draw_map = (
        _capture_coordinate_draws(
            local_pollen_draws_by_coordinate, local_identities, "local"
        )
        if local_pollen_draws_by_coordinate is not None
        else None
    )
    if series_seed_profile == _COORDINATE_SEED_PROFILE:
        child_seeds: Sequence[int | None] = list(
            _coordinate_child_seeds(config.seed, local_identities)
        )
    elif config.seed is not None:
        positional_seeds = [
            _seed_from_sequence(sequence)
            for sequence in np.random.SeedSequence(config.seed).spawn(len(local))
        ]
        _require_distinct_stage_seeds(positional_seeds, profile="Positional")
        child_seeds = positional_seeds
    else:
        child_seeds = [None] * len(local)
    runs: dict[str, LRAResult] = {}
    for position, coordinate in enumerate(local_coordinates):
        numeric_coordinate = float(coordinate)
        regional_index = regional_positions[position]
        child_config = config
        child_seed = child_seeds[position]
        if child_seed is not None:
            child_config = replace(config, seed=child_seed)
        # Seventeen significant digits preserve distinct binary64 coordinates.
        key = format(numeric_coordinate, ".17g")
        ownership_kwargs: dict[str, Any] = (
            {"input_ownership": "snapshot"} if input_ownership == "snapshot" else {}
        )
        if regional_draw_map is not None:
            ownership_kwargs.update(
                regional_pollen_draws=regional_draw_map[local_identities[position]],
                regional_pollen_contract=regional_pollen_contract,
            )
        if local_draw_map is not None:
            ownership_kwargs.update(
                local_pollen_draws=local_draw_map[local_identities[position]],
                local_pollen_contract=local_pollen_contract,
            )
        runs[key] = run_lra(
            local.iloc[[position]],
            regional.iloc[[regional_index]],
            params,
            rings,
            child_config,
            replay_candidates=replay_candidates,
            **ownership_kwargs,
        )

    manifest = replace(
        build_manifest(
            "LRA-series",
            {
                **config.as_dict(),
                "coordinates": list(runs),
                **(
                    {"regional_pollen_contract": regional_pollen_contract}
                    if regional_draw_map is not None
                    else {}
                ),
                **(
                    {"local_pollen_contract": local_pollen_contract}
                    if local_draw_map is not None
                    else {}
                ),
                **(
                    {"series_coordinate_contract": admitted_contract}
                    if admitted_contract is not None
                    else {}
                ),
                **(
                    {
                        "series_seed_profile": _COORDINATE_SEED_PROFILE,
                        "series_seed_coordinate_semantics": "numeric_pairing_key_only",
                    }
                    if series_seed_profile == _COORDINATE_SEED_PROFILE
                    else {}
                ),
                **(
                    {"input_ownership": "snapshot"}
                    if input_ownership == "snapshot"
                    else {}
                ),
                "run_manifest_sha256": {
                    key: sha256_object(run.manifest.scientific_identity())
                    for key, run in runs.items()
                },
            },
            {
                "local_pollen": local,
                "regional_pollen": regional,
                "params": params,
                "rings": rings,
                **(
                    {"replay_candidates": replay_candidates}
                    if input_ownership == "snapshot" and replay_candidates is not None
                    else {}
                ),
            },
            stochastic=bool(config.reveals.stochastic or config.love.stochastic),
            seed=config.seed,
            seed_contract=SEED_CONTRACT,
        ),
        compatibility_mode=_lra_compatibility_mode(config),
    )
    result = LRASeriesResult(runs, manifest)
    seal_series_result(result)
    return result
