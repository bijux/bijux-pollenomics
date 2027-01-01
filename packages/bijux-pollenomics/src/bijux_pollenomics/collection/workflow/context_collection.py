from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ...config import NORDIC_BBOX
from ..contracts.cardinality import require_nonnegative_count
from .materialization.staging import collect_into_staging_dir
from .planning.source_registry import ContextSourceSpec

__all__ = ["collect_context_source", "collect_context_source_into_dir"]


def collect_context_source(
    *,
    collect_function: Callable[..., object],
    spec: ContextSourceSpec,
    output_root: Path,
    country_boundaries: dict[str, dict[str, object]],
) -> dict[str, int]:
    """Collect one context source and return the counts it contributes."""
    source_output_root = output_root / spec.output_dir_name

    def collect_and_validate(root: Path) -> object:
        report = collect_context_source_into_dir(
            spec=spec,
            collect_function=collect_function,
            source_output_root=root,
            country_boundaries=country_boundaries,
        )
        # Validate before a staging owner can replace its previously published tree.
        _report_counts(report, spec)
        return report

    if spec.owns_output_publication:
        report = collect_and_validate(source_output_root)
    else:
        report = collect_into_staging_dir(
            final_output_root=source_output_root,
            collect=collect_and_validate,
        )
    return _report_counts(report, spec)


def _report_counts(report: object, spec: ContextSourceSpec) -> dict[str, int]:
    return {
        summary_field: require_nonnegative_count(
            getattr(report, report_field, None), field=summary_field
        )
        for summary_field, report_field in spec.count_attributes
    }


def collect_context_source_into_dir(
    *,
    spec: ContextSourceSpec,
    collect_function: Callable[..., object],
    source_output_root: Path,
    country_boundaries: dict[str, dict[str, object]],
) -> object:
    """Invoke a collector at the directory governed by its publication owner."""
    collect_kwargs = {
        "output_root": source_output_root,
        "country_boundaries": country_boundaries,
    }
    if spec.requires_bbox:
        collect_kwargs["bbox"] = NORDIC_BBOX
    return collect_function(**collect_kwargs)
