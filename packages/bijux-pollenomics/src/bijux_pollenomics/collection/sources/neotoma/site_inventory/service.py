from __future__ import annotations

from collections.abc import Iterable

from ..client import neotoma_download_dataset_id
from .merging import merge_neotoma_site_rows
from .source_projection import build_neotoma_site_row_from_download
from .summaries import populate_neotoma_site_summary_fields


def build_neotoma_site_rows_from_downloads(
    download_rows: Iterable[dict[str, object]],
) -> list[dict[str, object]]:
    """Aggregate one full download per identified dataset into enriched sites.

    Duplicate rows, including identical rows, are refused before returning an
    inventory: the producer has no policy for merging partial downloads.
    """
    site_rows = []
    seen_dataset_ids: set[int] = set()
    for item in download_rows:
        dataset_id = neotoma_download_dataset_id(item, clean_optional_text_fn=str)
        if dataset_id is None:
            raise ValueError("Neotoma download row must identify exactly one dataset")
        if dataset_id in seen_dataset_ids:
            raise ValueError("Neotoma download coverage contains duplicate dataset IDs")
        seen_dataset_ids.add(dataset_id)
        row = build_neotoma_site_row_from_download(item)
        if row is not None:
            site_rows.append(row)
    merged_rows = merge_neotoma_site_rows(site_rows)
    for row in merged_rows:
        populate_neotoma_site_summary_fields(row)
    return merged_rows
