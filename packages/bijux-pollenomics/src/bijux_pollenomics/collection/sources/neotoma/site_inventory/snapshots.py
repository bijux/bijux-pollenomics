from __future__ import annotations

from collections.abc import Iterable
import copy

from .merging import (
    collection_unit_sort_key,
    normalize_collection_units,
    normalize_datasets,
    sort_datasets,
)
from .summaries import (
    COUNT_AVAILABILITY_SCHEMA,
    count_neotoma_dataset_analysis_units,
    count_neotoma_dataset_chronologies,
    count_neotoma_dataset_samples,
    count_neotoma_dataset_taxa,
    validate_neotoma_count_availability,
)


def build_neotoma_site_snapshot_rows(
    rows: Iterable[dict[str, object]],
    *,
    input_kind: str = "source",
) -> list[dict[str, object]]:
    """Build snapshots; caller declares compact input without asserting its custody."""
    if input_kind not in {"source", "compact"}:
        raise ValueError("Neotoma snapshot input kind must be source or compact")
    snapshot_rows: list[dict[str, object]] = []
    for row in rows:
        validate_neotoma_count_availability(row)
        snapshot = copy.deepcopy(row)
        snapshot_units = []
        for unit in normalize_collection_units(snapshot.get("collectionunits")):
            snapshot_unit: dict[str, object] = {
                key: copy.deepcopy(value)
                for key, value in unit.items()
                if key != "datasets"
            }
            snapshot_datasets = [
                build_neotoma_dataset_snapshot(dataset, input_kind=input_kind)
                for dataset in normalize_datasets(unit.get("datasets"))
            ]
            snapshot_unit["datasets"] = sort_datasets(snapshot_datasets)
            snapshot_units.append(snapshot_unit)
        snapshot["collectionunits"] = sorted(
            snapshot_units, key=collection_unit_sort_key
        )
        snapshot_rows.append(snapshot)
    return snapshot_rows


def build_neotoma_dataset_snapshot(
    dataset: dict[str, object], *, input_kind: str = "source"
) -> dict[str, object]:
    """Build a compact dataset summary without nested samples or chronologies."""
    validate_neotoma_count_availability(dataset)
    if input_kind not in {"source", "compact"}:
        raise ValueError("Neotoma snapshot input kind must be source or compact")
    count_keys = (
        "sample_count",
        "analysis_unit_count",
        "chronology_count",
        "taxon_count",
    )
    if input_kind == "compact":
        if any(
            key in dataset for key in ("samples", "chronologies", "defaultchronology")
        ):
            raise ValueError("Neotoma compact snapshot contains source populations")
        for key in count_keys:
            value = dataset.get(key)
            if key not in dataset or (
                value is not None and (type(value) is not int or value < 0)
            ):
                raise ValueError(f"Invalid Neotoma compact count: {key}")
        if dataset["chronology_count"] is None:
            raise ValueError("Invalid Neotoma compact count: chronology_count")
        return copy.deepcopy(dataset)
    if "samples" not in dataset and any(key in dataset for key in count_keys):
        raise ValueError(
            "Ambiguous Neotoma compact input; declare input_kind='compact'"
        )
    snapshot = {
        key: copy.deepcopy(value)
        for key, value in dataset.items()
        if key not in {"samples", "chronologies", "defaultchronology"}
    }
    snapshot["sample_count"] = count_neotoma_dataset_samples(dataset)
    snapshot["analysis_unit_count"] = count_neotoma_dataset_analysis_units(dataset)
    snapshot["chronology_count"] = count_neotoma_dataset_chronologies(dataset)
    snapshot["taxon_count"] = count_neotoma_dataset_taxa(dataset)
    if any(
        snapshot[key] is None
        for key in ("sample_count", "analysis_unit_count", "taxon_count")
    ):
        snapshot["count_availability_schema"] = COUNT_AVAILABILITY_SCHEMA
    return snapshot
