from __future__ import annotations

from collections.abc import Iterable

from ..client import neotoma_download_dataset_id, positive_native_id
from ..source_ownership.native_dataset import native_dataset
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
    sample_owners: dict[int, int] = {}
    for item in download_rows:
        dataset_id = neotoma_download_dataset_id(item, clean_optional_text_fn=str)
        if dataset_id is None:
            raise ValueError("Neotoma download row must identify exactly one dataset")
        if dataset_id in seen_dataset_ids:
            raise ValueError("Neotoma download coverage contains duplicate dataset IDs")
        seen_dataset_ids.add(dataset_id)
        site = item.get("site")
        dataset = native_dataset(site) if isinstance(site, dict) else None
        samples = dataset.get("samples") if dataset is not None else None
        if isinstance(samples, list):
            for sample in samples:
                if not isinstance(sample, dict):
                    continue
                try:
                    sample_id = positive_native_id(sample.get("sampleid"))
                except ValueError:
                    continue
                previous = sample_owners.setdefault(sample_id, dataset_id)
                if previous != dataset_id:
                    raise ValueError(
                        f"Neotoma sample {sample_id} has conflicting dataset owners"
                    )
        row = build_neotoma_site_row_from_download(item)
        if row is not None:
            site_rows.append(row)
    merged_rows = merge_neotoma_site_rows(site_rows)
    for row in merged_rows:
        populate_neotoma_site_summary_fields(row)
    return merged_rows
