"""Match owners before counts and preserve each channel's conditional meaning."""

from collections import Counter, defaultdict
from decimal import Decimal
from typing import Any

from ...pollen_reconstruction.abborrtjarnen_source_counts.sources import classify_token
from .archive import ArchiveTable, column_name
from .contracts import BROAD, Profile
from .native import NativeProfile, NativeSample

MAX_OFFSET_M = Decimal("0.005")


def match_depths(
    archived: tuple[str, ...], native: tuple[NativeSample, ...]
) -> tuple[NativeSample, ...]:
    """Use exact half-increment depth correspondence without looking at counts."""
    depths = tuple(Decimal(token) for token in archived)
    if (
        len(depths) != len(native)
        or len(set(depths)) != len(depths)
        or any(not depth.is_finite() for depth in depths)
    ):
        raise ValueError("Unique and complete archive depth census required")
    retained: dict[str, Decimal] = {row.sample_id: row.depth_cm / 100 for row in native}
    if (
        len(retained) != len(native)
        or len({row.analysis_unit_id for row in native}) != len(native)
        or len(set(retained.values())) != len(native)
        or any(not depth.is_finite() for depth in retained.values())
    ):
        raise ValueError(
            "Unique native sample, analysis-unit and depth owners required"
        )
    matched = []
    for depth in depths:
        owners = [
            row
            for row in native
            if abs(retained[row.sample_id] - depth) <= MAX_OFFSET_M
        ]
        if len(owners) != 1:
            raise ValueError(
                "Archive depth has no unique native owner at recorded precision"
            )
        matched.append(owners[0])
    if len({row.sample_id for row in matched}) != len(native):
        raise ValueError("Archive depth correspondence is not one to one")
    return tuple(matched)


def compare_counts(token: str, native_count: int | None) -> tuple[str, str, int | None]:
    """Report original zeros without populating a native absent datum."""
    if native_count is not None and (type(native_count) is not int or native_count < 0):
        raise ValueError("Native count is not an exact nonnegative integer")
    state, count, reason = classify_token(token)
    if state == "invalid":
        raise ValueError(f"Invalid original count token: {reason}")
    if native_count is None and (count is None or count == 0):
        return (
            "both_unreported" if count is None else "archive_zero_native_unreported",
            state,
            count,
        )
    if native_count is not None and count == native_count:
        return (
            "reported_zero_equal" if count == 0 else "reported_positive_equal",
            state,
            count,
        )
    raise ValueError("Original archive and native reported counts differ")


def relate(
    profile: Profile,
    archive: ArchiveTable,
    native: NativeProfile,
    baseline: dict[int, str | None],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Join archive cells to guarded native observations for exactly one core."""
    samples = match_depths(tuple(row.depth for row in archive.rows), native.samples)
    comparisons: dict[str, Counter[str]] = defaultdict(Counter)
    nesting: dict[str, Counter[str]] = defaultdict(Counter)
    rows = []
    for record, sample in zip(archive.rows, samples, strict=True):
        parent = sample.cells.get(BROAD.taxon_id, {}).get("native_count")
        for channel, token in zip(profile.channels, record.tokens, strict=True):
            column = column_name(profile, channel)
            cell = sample.cells.get(channel.taxon_id, {})
            native_value = cell.get("native_count")
            disposition, archived_state, archived_value = compare_counts(
                token, native_value
            )
            comparisons[column][disposition] += 1
            nesting_status = "not_applicable"
            if channel.role not in {
                "ordinary_grass",
                "comparison_anchor",
                "broad_cereal_type",
            }:
                nesting_status = "both_positive_not_available"
                if (
                    parent is not None
                    and native_value is not None
                    and parent > 0
                    and native_value > 0
                ):
                    nesting_status = (
                        "exceeds_broad_on_same_count_basis"
                        if native_value > parent
                        else "not_contradicted_by_positive_order"
                    )
                nesting[column][nesting_status] += 1
            rows.append(
                {
                    "profile": profile.handle,
                    "archive_doi": profile.doi,
                    "archive_row": record.ordinal,
                    "archive_depth_m": record.depth,
                    "native_depth_cm": str(sample.depth_cm),
                    "depth_offset_m": str(
                        Decimal(record.depth) - sample.depth_cm / 100
                    ),
                    "native_dataset_id": profile.dataset_id,
                    "native_collection_unit_id": profile.collection_unit_id,
                    "native_sample_id": sample.sample_id,
                    "native_analysis_unit_id": sample.analysis_unit_id,
                    "native_analyst": sample.analyst,
                    "archive_column": column,
                    "archive_comment": channel.comment,
                    "archive_token": token,
                    "archive_status": archived_state,
                    "archive_count": archived_value,
                    "native_taxon_id": channel.taxon_id,
                    "native_name": channel.native_name,
                    "native_count": native_value,
                    "native_observation_id": cell.get("native_observation_id"),
                    "native_variable_id": cell.get("native_variable_id"),
                    "native_part": cell.get("native_part"),
                    "native_row": cell.get("native_row"),
                    "native_sample_ordinal": cell.get("native_sample_ordinal"),
                    "native_datum_ordinal": cell.get("native_datum_ordinal"),
                    "native_status": "unreported"
                    if native_value is None
                    else "explicit_zero"
                    if native_value == 0
                    else "reported_positive",
                    "correspondence": disposition,
                    "source_channel_role": channel.role,
                    "literal_author_target": baseline[channel.taxon_id],
                    "inclusive_broad_hypothesis": nesting_status,
                    "joint_cereal_count": None,
                    "terrestrial_fraction": None,
                    "terrestrial_sum_status": sample.terrestrial_sum_status,
                }
            )
    return rows, {
        "core": profile.handle,
        "dataset_id": profile.dataset_id,
        "collection_unit_id": profile.collection_unit_id,
        "matched_samples": len(samples),
        "channel_correspondence": {
            name: dict(counter) for name, counter in comparisons.items()
        },
        "inclusive_broad_hypothesis": {
            name: dict(counter) for name, counter in nesting.items()
        },
        "joint_cereal_count_status": "unavailable_overlap_or_count_definition_unresolved",
        "terrestrial_fraction_status": "unavailable_original_denominator_unresolved",
    }
