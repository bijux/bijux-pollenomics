"""Bounded paired-ring covariance and survivor-selection decomposition."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.results import LoveResult
from bijux_pollenomics_lra.provenance.content_identity import love_content_sha256
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.reconstruction.composition import conditioned_draw_covariance

MAX_REPEATS = 128
MAX_TAXA = 16
_STATUSES = frozenset(
    {"valid", "unsupported", "nonfinite", "zero_positive_mass", "support_unresolved"}
)


@dataclass(frozen=True)
class RingDraws:
    """One ring's caller-declared repeat IDs, statuses, taxa and stored fractions."""

    ring_id: str
    draw_ids: tuple[int, ...]
    taxa: tuple[str, ...]
    values: np.ndarray
    statuses: tuple[str, ...]


@dataclass(frozen=True)
class TaxonShift:
    """Exact represented means and the additive selection decomposition."""

    taxon: str
    left_mean: Fraction | None
    right_mean: Fraction | None
    common_left_mean: Fraction | None
    common_right_mean: Fraction | None
    common_shift: Fraction | None
    left_selection: Fraction | None
    right_selection: Fraction | None
    total_shift: Fraction | None


@dataclass(frozen=True)
class PairedRadiusSummary:
    """Exact finite moments and explicit availability for one named ring pair."""

    left_ring: str
    right_ring: str
    taxa: tuple[str, ...]
    statuses: tuple[tuple[int, str, str], ...]
    common_draw_ids: tuple[int, ...]
    shifts: tuple[TaxonShift, ...]
    joint_covariance: tuple[tuple[Fraction, ...], ...] | None
    contrast_covariance: tuple[tuple[Fraction, ...], ...] | None
    numerical_covariance_status: tuple[tuple[str, ...], ...] | None
    source_identity: str | None = None
    source_inputs: tuple[tuple[str, str], ...] = ()


def _snapshot(ring: RingDraws) -> tuple[tuple[int, ...], np.ndarray, tuple[str, ...]]:
    if (
        not isinstance(ring, RingDraws)
        or type(ring.ring_id) is not str
        or not ring.ring_id.strip()
    ):
        raise ValidationError("A named ring is required")
    if (
        type(ring.draw_ids) is not tuple
        or not 0 < len(ring.draw_ids) <= MAX_REPEATS
        or any(type(value) is not int or value < 0 for value in ring.draw_ids)
        or len(set(ring.draw_ids)) != len(ring.draw_ids)
    ):
        raise ValidationError("Require unique nonnegative integer repeat identities")
    if (
        type(ring.taxa) is not tuple
        or not 0 < len(ring.taxa) <= MAX_TAXA
        or any(type(value) is not str or not value.strip() for value in ring.taxa)
        or len(set(ring.taxa)) != len(ring.taxa)
    ):
        raise ValidationError("Require a bounded unique ordered taxon axis")
    if (
        type(ring.statuses) is not tuple
        or len(ring.statuses) != len(ring.draw_ids)
        or any(
            type(value) is not str or value not in _STATUSES for value in ring.statuses
        )
    ):
        raise ValidationError("Require one recognized status per repeat")
    if "unsupported" in ring.statuses and any(
        value != "unsupported" for value in ring.statuses
    ):
        raise ValidationError("Ring support cannot vary by repeat")
    if type(ring.values) is not np.ndarray or ring.values.dtype != np.dtype("float64"):
        raise ValidationError("Require represented binary64 values without coercion")
    values = ring.values.copy()
    if values.shape != (len(ring.draw_ids), len(ring.taxa)):
        raise ValidationError("Repeat, ring and taxon axes differ")
    selected = values[np.asarray([status == "valid" for status in ring.statuses])]
    if not np.isfinite(selected).all() or ((selected < 0) | (selected > 1)).any():
        raise ValidationError("Valid ring values must be finite fractions")
    return ring.draw_ids, values, ring.statuses


def _means(rows: list[tuple[Fraction, ...]], width: int) -> tuple[Fraction, ...] | None:
    if not rows:
        return None
    return tuple(
        sum((row[i] for row in rows), Fraction()) / len(rows) for i in range(width)
    )


def compare_paired_rings(left: RingDraws, right: RingDraws) -> PairedRadiusSummary:
    """Join explicit repeat IDs and separate paired change from selection shifts.

    Identities are caller declarations. The single-result adapter below binds
    the positional repeat axis to one producer-sealed result; two unrelated runs
    are never paired by seed or array position here.
    """
    left_ids, left_values, left_status = _snapshot(left)
    right_ids, right_values, right_status = _snapshot(right)
    if left.ring_id == right.ring_id or left.taxa != right.taxa:
        raise ValidationError("Require distinct rings and the same ordered taxon axis")
    width = len(left.taxa)
    left_at = {identity: index for index, identity in enumerate(left_ids)}
    right_at = {identity: index for index, identity in enumerate(right_ids)}
    identities = sorted(left_at.keys() | right_at.keys())
    statuses = tuple(
        (
            identity,
            left_status[left_at[identity]] if identity in left_at else "absent",
            right_status[right_at[identity]] if identity in right_at else "absent",
        )
        for identity in identities
    )
    common = tuple(
        identity for identity, a, b in statuses if a == "valid" and b == "valid"
    )

    def fractions(values: np.ndarray, indices: list[int]) -> list[tuple[Fraction, ...]]:
        return [
            tuple(Fraction.from_float(float(value)) for value in values[index])
            for index in indices
        ]

    all_left = fractions(
        left_values, [i for i, status in enumerate(left_status) if status == "valid"]
    )
    all_right = fractions(
        right_values, [i for i, status in enumerate(right_status) if status == "valid"]
    )
    common_left = fractions(left_values, [left_at[identity] for identity in common])
    common_right = fractions(right_values, [right_at[identity] for identity in common])
    la, ra = _means(all_left, width), _means(all_right, width)
    lc, rc = _means(common_left, width), _means(common_right, width)
    shifts: list[TaxonShift] = []
    for i, taxon in enumerate(left.taxa):
        total = None if la is None or ra is None else ra[i] - la[i]
        paired = None if lc is None or rc is None else rc[i] - lc[i]
        left_selection = None if lc is None or la is None else la[i] - lc[i]
        right_selection = None if rc is None or ra is None else ra[i] - rc[i]
        shifts.append(
            TaxonShift(
                taxon,
                None if la is None else la[i],
                None if ra is None else ra[i],
                None if lc is None else lc[i],
                None if rc is None else rc[i],
                paired,
                left_selection,
                right_selection,
                total,
            )
        )

    joint = contrast = numerical_status = None
    if len(common) >= 2:
        combined = [a + b for a, b in zip(common_left, common_right, strict=True)]
        means = _means(combined, 2 * width)
        assert means is not None
        n = len(combined)
        matrix = tuple(
            tuple(
                sum(
                    ((row[i] - means[i]) * (row[j] - means[j]) for row in combined),
                    Fraction(),
                )
                / (n - 1)
                for j in range(2 * width)
            )
            for i in range(2 * width)
        )
        contrast = tuple(
            tuple(
                matrix[i][j]
                + matrix[width + i][width + j]
                - matrix[i][width + j]
                - matrix[width + i][j]
                for j in range(width)
            )
            for i in range(width)
        )
        values = np.concatenate(
            (
                left_values[[left_at[x] for x in common]],
                right_values[[right_at[x] for x in common]],
            ),
            axis=1,
        )
        names = [f"component_{i}" for i in range(2 * width)]
        native = conditioned_draw_covariance(
            values[:, np.newaxis, :], np.full((n, 1), "valid"), names
        )
        status_rows: list[tuple[str, ...]] = []
        for i, left_name in enumerate(names):
            row_status: list[str] = []
            for j, right_name in enumerate(names):
                entry = native[
                    (native["taxon_i"] == left_name) & (native["taxon_j"] == right_name)
                ]
                if len(entry) != 1:
                    raise ValidationError(
                        "Existing covariance consumer returned an inconsistent axis"
                    )
                status = str(entry.iloc[0]["covariance_status"])
                if status == "estimated" and float(
                    entry.iloc[0]["covariance"]
                ) != float(matrix[i][j]):
                    raise ValidationError(
                        "Existing covariance differs from exact represented moments"
                    )
                if status not in {"estimated", "numerically_unresolved"}:
                    raise ValidationError("Existing covariance disposition differs")
                row_status.append(status)
            status_rows.append(tuple(row_status))
        numerical_status = tuple(status_rows)
        joint = matrix
    return PairedRadiusSummary(
        left.ring_id,
        right.ring_id,
        left.taxa,
        statuses,
        common,
        tuple(shifts),
        joint,
        contrast,
        numerical_status,
    )


def compare_love_radii(
    result: LoveResult, left_ring: str, right_ring: str
) -> PairedRadiusSummary:
    """Compare two radii within one intact, shared-local-repeat LOVE result.

    Repeat IDs are the result's local positional draw labels, not global IDs and
    not proof of any independence. Retained local input arrays and the regional
    draw input identity are checked against that result's scientific manifest.
    """
    if not isinstance(result, LoveResult) or result._content_identity is None:
        raise ValidationError("Require one producer-sealed LOVE result")
    identity = result._content_identity
    if love_content_sha256(result) != identity:
        raise ValidationError("LOVE result content changed after production")
    parameters = result.manifest.parameters
    if (
        result.method != "analytical"
        or parameters.get("local_draw_profile") != "shared-local-repeat-v1"
        or parameters.get("ring_identity_profile") != "ordered-ring-id-v1"
        or parameters.get("paired_regional_cover_draws") is not True
        or "regional_cover_draws" not in result.manifest.inputs
    ):
        raise ValidationError(
            "Require ordered rings and shared local and regional repeats"
        )
    status = result.auxiliary.get("cover_draw_status")
    geometry = result.auxiliary.get("ring_geometry")
    values = result.samples.get("cover")
    local_ppe = result.samples.get("local_ppe")
    local_counts = result.samples.get("local_counts")
    if (
        not isinstance(status, pd.DataFrame)
        or not isinstance(geometry, pd.DataFrame)
        or type(values) is not np.ndarray
    ):
        raise ValidationError(
            "Require retained conditioned samples, statuses and ring geometry"
        )
    mean_frame = result.cover.get("mean")
    if not isinstance(mean_frame, pd.DataFrame):
        raise ValidationError("Require the named conditioned taxon axis")
    taxa = tuple(mean_frame.columns)
    if (
        values.ndim != 3
        or status.shape != values.shape[:2]
        or len(taxa) != values.shape[2]
        or status.index.name != "draw"
        or not status.index.equals(pd.RangeIndex(values.shape[0], name="draw"))
        or list(status.columns) != list(geometry.index[: values.shape[1]])
        or list(mean_frame.index) != list(status.columns)
        or left_ring not in status.columns
        or right_ring not in status.columns
        or status.columns.has_duplicates
        or geometry.index.has_duplicates
    ):
        raise ValidationError("LOVE repeat, ring or taxon identity differs")
    input_names = (
        "effective_local_ppe",
        "effective_local_counts",
        "regional_cover_draws",
        "local_pollen",
        "params",
        "rings",
    )
    if any(type(result.manifest.inputs.get(name)) is not str for name in input_names):
        raise ValidationError("LOVE input identity receipt is incomplete")
    for name, array in (
        ("effective_local_ppe", local_ppe),
        ("effective_local_counts", local_counts),
    ):
        if (
            type(array) is not np.ndarray
            or array.shape != (values.shape[0], len(taxa))
            or result.manifest.inputs.get(name) != sha256_object(array)
        ):
            raise ValidationError(
                "Retained local repeat inputs differ from their manifest"
            )
    left_position = list(status.columns).index(left_ring)
    right_position = list(status.columns).index(right_ring)
    draw_ids = tuple(range(values.shape[0]))
    result_summary = compare_paired_rings(
        RingDraws(
            left_ring,
            draw_ids,
            taxa,
            values[:, left_position, :].copy(),
            tuple(status[left_ring]),
        ),
        RingDraws(
            right_ring,
            draw_ids,
            taxa,
            values[:, right_position, :].copy(),
            tuple(status[right_ring]),
        ),
    )
    if love_content_sha256(result) != identity:
        raise ValidationError("LOVE result changed during comparison")
    return PairedRadiusSummary(
        result_summary.left_ring,
        result_summary.right_ring,
        result_summary.taxa,
        result_summary.statuses,
        result_summary.common_draw_ids,
        result_summary.shifts,
        result_summary.joint_covariance,
        result_summary.contrast_covariance,
        result_summary.numerical_covariance_status,
        identity,
        tuple(sorted((name, result.manifest.inputs[name]) for name in input_names)),
    )
