"""Opt-in conditional date-moment diagnostics for reconciled source records."""

from __future__ import annotations

from collections.abc import Iterable

from .moment_compatibility import screen_reconciled_date_moments
from .projection_validation import validate_reconciliation
from .reconciliation import AadrPanelReconciliation


def project_conditional_date_moments(
    reconciliation: AadrPanelReconciliation, selected_ids: Iterable[str]
) -> dict[str, object]:
    """Screen a caller-selected roster, retaining its actual source-row links.

    The caller supplies the population; this projection does not authenticate
    selection, identify people, or establish the common-law/coverage premises.
    It never admits, replaces, or chooses a date.
    """
    if isinstance(selected_ids, (str, bytes)):
        raise TypeError("Selected IDs must be a roster of distinct source IDs")
    requested = tuple(selected_ids)
    if any(
        type(item) is not str or not item or item != item.strip() for item in requested
    ):
        raise ValueError("Selected IDs must be nonempty canonical strings")
    if len(set(requested)) != len(requested):
        raise ValueError("Selected source IDs must be unique")
    validate_reconciliation(reconciliation)
    records = {record.genetic_id: record for record in reconciliation.records}
    if any(item not in records for item in requested):
        raise ValueError("Selected source ID is absent from reconciliation")
    entries: list[dict[str, object]] = []
    for genetic_id in sorted(requested):
        record = records[genetic_id]
        screen = screen_reconciled_date_moments(record)
        entries.append(
            {
                "genetic_id": genetic_id,
                "source_rows": [
                    {
                        "source_file_key": link.source_file_key,
                        "source_sha256": link.source_sha256,
                        "source_release": link.source_release,
                        "dataset_name": link.dataset_name,
                        "source_record_number": link.source_record_number,
                        "source_line_start": link.source_line_start,
                        "source_line_end": link.source_line_end,
                    }
                    for link in record.source_rows
                ],
                "chronology_status": record.chronology_status,
                "status": screen.status,
                "reason": screen.reason,
                "interval_bp": screen.interval_bp,
                "mass_upper_bound": (
                    str(screen.mass_upper_bound)
                    if screen.mass_upper_bound is not None
                    else None
                ),
            }
        )
    return {
        "schema_version": "aadr-conditional-date-moments.v1",
        "selection": "caller_supplied_source_ids",
        "common_probability_law_authenticated": False,
        "interval_coverage_authenticated": False,
        "scientifically_admitted": False,
        "records": entries,
    }
