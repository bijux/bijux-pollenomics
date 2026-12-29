from __future__ import annotations

from collections.abc import Iterable
import copy
from decimal import Decimal
import json

from bijux_pollenomics.core.text import clean_optional_text

from ..client import decode_neotoma_json_object, positive_native_id
from .owner_metadata import (
    native_owner_key,
    reconcile_dataset_doi,
    reconcile_owner_field,
    validate_chronology_owners,
)


def _geography_identity(value: object) -> object:
    """Compare native JSON without losing numeric precision or value types."""
    if not isinstance(value, str):
        raise ValueError("geography must be a JSON text")
    decode_neotoma_json_object(value)
    parsed = json.loads(value, parse_int=Decimal, parse_float=Decimal)

    def typed(item: object) -> object:
        if isinstance(item, dict):
            return (
                "object",
                tuple(sorted((key, typed(val)) for key, val in item.items())),
            )
        if isinstance(item, list):
            return ("array", tuple(typed(val) for val in item))
        return (type(item).__name__, item)

    return typed(parsed)


def _reconcile_geography(
    existing: dict[str, object], incoming: dict[str, object]
) -> None:
    left, right = existing.get("geography"), incoming.get("geography")
    left_present = (
        left is not None
        and left != ""
        and not (isinstance(left, str) and not left.strip())
    )
    right_present = (
        right is not None
        and right != ""
        and not (isinstance(right, str) and not right.strip())
    )
    if not left_present or not right_present:
        return
    try:
        compatible = _geography_identity(left) == _geography_identity(right)
    except (ValueError, TypeError, ArithmeticError, RecursionError):
        compatible = False
    if not compatible:
        claims = sorted((repr(left), repr(right)))
        raise ValueError(
            f"Neotoma site {existing.get('siteid')!r} has conflicting geography claims: "
            + " versus ".join(claims)
        )
    # Preserve one actual source representation, independent of download order.
    assert isinstance(left, str) and isinstance(right, str)
    existing["geography"] = min(left, right)


def merge_neotoma_site_rows(
    rows: Iterable[dict[str, object]],
) -> list[dict[str, object]]:
    """Merge rows by positive native site ID, accepting ASCII decimal text.

    An unidentified site is refused rather than grouped with another unknown
    site or discarded. Input row objects are not mutated.
    """
    merged_rows: dict[int, dict[str, object]] = {}
    for index, row in enumerate(rows):
        try:
            site_id = positive_native_id(row.get("siteid"), allow_decimal_text=True)
        except ValueError as error:
            raise ValueError(
                f"Neotoma site row {index} has invalid site identity: {row.get('siteid')!r}"
            ) from error
        existing = merged_rows.get(site_id)
        if existing is None:
            merged_rows[site_id] = copy.deepcopy(row)
            merged_rows[site_id]["siteid"] = site_id
            merged_rows[site_id]["collectionunits"] = normalize_collection_units(
                row.get("collectionunits")
            )
            continue
        merge_neotoma_site_row(existing, row)

    for site in merged_rows.values():
        normalize_unambiguous_sample_order(site)

    return [merged_rows[site_id] for site_id in sorted(merged_rows)]


def normalize_unambiguous_sample_order(site: dict[str, object]) -> None:
    """Canonicalize complete native sample lists without inventing identities."""
    units = site.get("collectionunits")
    if not isinstance(units, list):
        return
    unit_keys: set[tuple[str, ...]] = set()
    for unit in units:
        if not isinstance(unit, dict):
            continue
        unit_key = collection_unit_key(unit)
        if unit_key in unit_keys:
            raise ValueError(
                f"Neotoma site {site.get('siteid')!r} has duplicate collection unit {unit_key!r}"
            )
        unit_keys.add(unit_key)
        if not isinstance(unit.get("datasets"), list):
            continue
        dataset_keys: set[tuple[str, ...]] = set()
        for dataset in unit["datasets"]:
            if not isinstance(dataset, dict):
                continue
            key = dataset_key(dataset)
            if key in dataset_keys:
                raise ValueError(
                    f"Neotoma collection unit {unit_key!r} has duplicate dataset {key!r}"
                )
            dataset_keys.add(key)
            validate_chronology_owners(dataset.get("chronologies"))
            if not isinstance(dataset.get("samples"), list):
                continue
            samples = dataset["samples"]
            try:
                for sample in samples:
                    if not isinstance(sample, dict):
                        raise ValueError("malformed sample")
                    positive_native_id(sample.get("sampleid"))
            except ValueError:
                # A standalone incomplete population remains unavailable to
                # summaries; combining it with another population refuses.
                continue
            reconcile_dataset_samples(dataset, dataset)


def merge_neotoma_site_row(
    existing: dict[str, object], incoming: dict[str, object]
) -> None:
    """Merge one incoming Neotoma site row into an existing deduplicated site row."""
    _reconcile_geography(existing, incoming)
    for field in (
        "sitename",
        "area",
        "altitude",
        "notes",
        "sitedescription",
        "geopolitical",
    ):
        reconcile_owner_field(
            existing, incoming, field, f"site {existing.get('siteid')!r}"
        )
    for key, value in incoming.items():
        if key == "collectionunits":
            continue
        if not clean_optional_text(existing.get(key)):
            existing[key] = copy.deepcopy(value)

    existing_units = normalize_collection_units(existing.get("collectionunits"))
    incoming_units = normalize_collection_units(incoming.get("collectionunits"))
    existing["collectionunits"] = merge_collection_units(existing_units, incoming_units)


def normalize_collection_units(value: object) -> list[dict[str, object]]:
    """Normalize collection-unit payloads to a mutable list of dictionaries."""
    if not isinstance(value, list):
        return []
    return [copy.deepcopy(unit) for unit in value if isinstance(unit, dict)]


def merge_collection_units(
    existing_units: list[dict[str, object]],
    incoming_units: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Merge collection units and deduplicate nested dataset rows."""
    merged_units = [copy.deepcopy(unit) for unit in existing_units]
    unit_positions = {
        collection_unit_key(unit): index for index, unit in enumerate(merged_units)
    }

    for incoming_unit in incoming_units:
        key = collection_unit_key(incoming_unit)
        if key not in unit_positions:
            merged_units.append(copy.deepcopy(incoming_unit))
            unit_positions[key] = len(merged_units) - 1
            continue

        existing_unit = merged_units[unit_positions[key]]
        for field in (
            "collectionunitid",
            "collectionunit",
            "handle",
            "collectionunittype",
            "collectiondevice",
            "depositionalenvironment",
            "location",
            "notes",
            "waterdepth",
            "gpslocation",
        ):
            reconcile_owner_field(
                existing_unit, incoming_unit, field, f"collection unit {key!r}"
            )

        merged_datasets = normalize_datasets(existing_unit.get("datasets"))
        dataset_positions = {
            dataset_key(dataset): index for index, dataset in enumerate(merged_datasets)
        }
        for incoming_dataset in normalize_datasets(incoming_unit.get("datasets")):
            key = dataset_key(incoming_dataset)
            if key in dataset_positions:
                existing_dataset = merged_datasets[dataset_positions[key]]
                reconcile_dataset_samples(existing_dataset, incoming_dataset)
                reconcile_dataset_chronologies(existing_dataset, incoming_dataset)
                reconcile_dataset_doi(existing_dataset, incoming_dataset)
                for field in incoming_dataset:
                    if field in {"samples", "chronologies", "defaultchronology", "doi"}:
                        continue
                    reconcile_owner_field(
                        existing_dataset, incoming_dataset, field, f"dataset {key!r}"
                    )
                continue
            dataset_positions[key] = len(merged_datasets)
            merged_datasets.append(copy.deepcopy(incoming_dataset))
        existing_unit["datasets"] = sort_datasets(merged_datasets)

    for unit in merged_units:
        unit["datasets"] = sort_datasets(normalize_datasets(unit.get("datasets")))
    return sorted(merged_units, key=collection_unit_sort_key)


def reconcile_dataset_chronologies(
    existing: dict[str, object], incoming: dict[str, object]
) -> None:
    """Refuse incompatible complete chronology populations and default choices."""
    left, right = existing.get("chronologies"), incoming.get("chronologies")
    validate_chronology_owners(left)
    validate_chronology_owners(right)
    context = f"Neotoma dataset {existing.get('datasetid')!r} chronology population"
    if left is None and right is None:
        if "chronologies" in existing or "chronologies" in incoming:
            existing["chronologies"] = None
    elif not isinstance(left, list) or not isinstance(right, list):
        raise ValueError(f"{context}: unavailable or malformed population conflict")
    else:

        def indexed(
            population: list[object],
        ) -> dict[int, tuple[str, dict[str, object]]]:
            found: dict[int, tuple[str, dict[str, object]]] = {}
            for wrapper in population:
                if not isinstance(wrapper, dict):
                    raise ValueError(f"{context}: malformed chronology wrapper")
                nested = wrapper.get("chronology")
                wrapped = isinstance(nested, dict) and "chronologyid" in nested
                payload = nested if wrapped else wrapper
                assert isinstance(payload, dict)
                envelope = (
                    {k: v for k, v in wrapper.items() if k != "chronology"}
                    if wrapped
                    else {}
                )
                try:
                    identity = positive_native_id(payload.get("chronologyid"))
                except ValueError as error:
                    raise ValueError(
                        f"{context}: invalid chronology identity"
                    ) from error
                signature = json.dumps(
                    [payload, envelope],
                    sort_keys=True,
                    ensure_ascii=False,
                    allow_nan=False,
                )
                if identity in found and found[identity][0] != signature:
                    raise ValueError(f"{context}: chronology payload conflict")
                if identity not in found or json.dumps(
                    wrapper, sort_keys=True
                ) < json.dumps(found[identity][1], sort_keys=True):
                    found[identity] = (signature, wrapper)
            return found

        a, b = indexed(left), indexed(right)
        if a.keys() != b.keys():
            raise ValueError(f"{context}: source populations conflict")
        if any(a[key][0] != b[key][0] for key in a):
            raise ValueError(f"{context}: chronology payload conflict")
        existing["chronologies"] = [
            copy.deepcopy(
                min(
                    (a[key][1], b[key][1]),
                    key=lambda row: json.dumps(row, sort_keys=True),
                )
            )
            for key in sorted(a)
        ]
    default_a, default_b = (
        existing.get("defaultchronology"),
        incoming.get("defaultchronology"),
    )
    if default_a is not None and default_b is not None:
        try:
            default_a = positive_native_id(default_a)
            default_b = positive_native_id(default_b)
        except ValueError as error:
            raise ValueError(f"{context}: invalid default chronology") from error
    if default_a != default_b:
        raise ValueError(f"{context}: default chronology selection conflict")
    if (
        isinstance(left, list)
        and isinstance(right, list)
        and default_a is not None
        and default_a not in a
    ):
        raise ValueError(f"{context}: default chronology is absent from the population")


def reconcile_dataset_samples(
    existing: dict[str, object], incoming: dict[str, object]
) -> None:
    """Reconcile samples only when both matched datasets expose their population.

    Unknown populations cannot be treated as empty or replaced by a partial
    known population. Sample payload disagreements require source resolution.
    """
    left, right = existing.get("samples"), incoming.get("samples")
    context = f"Neotoma dataset {existing.get('datasetid')!r} samples"
    if left is None and right is None:
        if "samples" in existing or "samples" in incoming:
            existing["samples"] = None
        return
    if not isinstance(left, list) or not isinstance(right, list):
        raise ValueError(f"{context}: unavailable or malformed population conflict")

    by_id: dict[int, dict[str, object]] = {}
    representations: dict[int, str] = {}
    for sample in [*left, *right]:
        if not isinstance(sample, dict):
            raise ValueError(f"{context}: malformed sample")
        try:
            sample_id = positive_native_id(sample.get("sampleid"))
        except ValueError as error:
            raise ValueError(f"{context}: invalid or missing sample ID") from error
        representation = json.dumps(sample, sort_keys=True, ensure_ascii=False)
        if sample_id in by_id and representations[sample_id] != representation:
            raise ValueError(f"{context}: conflicting sample ID {sample_id}")
        by_id[sample_id] = copy.deepcopy(sample)
        representations[sample_id] = representation
    existing["samples"] = [by_id[sample_id] for sample_id in sorted(by_id)]


def normalize_datasets(value: object) -> list[dict[str, object]]:
    """Normalize dataset payloads to a mutable list of dictionaries."""
    if not isinstance(value, list):
        return []
    return [copy.deepcopy(dataset) for dataset in value if isinstance(dataset, dict)]


def collection_unit_key(unit: dict[str, object]) -> tuple[str, ...]:
    """Build a stable identity key for one Neotoma collection unit."""
    collection_unit_id = native_owner_key(unit.get("collectionunitid"))
    handle = clean_optional_text(unit.get("handle"))
    collection_unit = clean_optional_text(unit.get("collectionunit"))
    collection_unit_type = clean_optional_text(unit.get("collectionunittype"))
    if collection_unit_id:
        return (collection_unit_id, "", "", "")
    return (collection_unit_id, handle, collection_unit, collection_unit_type)


def collection_unit_sort_key(unit: dict[str, object]) -> tuple[str, ...]:
    """Sort collection units consistently for reproducible output."""
    return (
        clean_optional_text(unit.get("collectionunitid")).zfill(12),
        clean_optional_text(unit.get("handle")),
        clean_optional_text(unit.get("collectionunit")),
        clean_optional_text(unit.get("collectionunittype")),
    )


def dataset_key(dataset: dict[str, object]) -> tuple[str, str]:
    """Build a stable identity key for one Neotoma dataset row."""
    dataset_id = native_owner_key(dataset.get("datasetid"))
    dataset_type = clean_optional_text(dataset.get("datasettype"))
    return (dataset_id, "") if dataset_id else (dataset_id, dataset_type)


def sort_datasets(datasets: list[dict[str, object]]) -> list[dict[str, object]]:
    """Sort datasets consistently for reproducible output."""
    return sorted(
        datasets,
        key=lambda dataset: (
            clean_optional_text(dataset.get("datasetid")).zfill(12),
            clean_optional_text(dataset.get("datasettype")),
        ),
    )


def normalize_chronologies(value: object) -> list[dict[str, object]]:
    """Normalize chronology payloads to a mutable list of dictionaries."""
    if not isinstance(value, list):
        return []
    return [copy.deepcopy(item) for item in value if isinstance(item, dict)]


def parse_int_or_default(value: object, *, default: int = 0) -> int:
    """Parse one optional numeric field as integer with fallback."""
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    text = clean_optional_text(value)
    if not text:
        return default
    try:
        return int(text)
    except ValueError:
        return default
