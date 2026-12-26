"""Check native ownership before comparing reported measurements and age claims."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import json
import math
from typing import Any, cast

from bijux_pollenomics.collection.sources.neotoma.native_elements import (
    is_native_pollen,
)

Row = dict[str, Any]
OWNER = ("site_id", "collection_unit_id", "dataset_id", "country_code")
MEASUREMENT = (
    "variable_id",
    "source_taxon_id",
    "source_reported_name",
    "source_element",
    "source_element_type",
    "source_unit",
    "unit_family",
    "source_denominator",
    "denominator_status",
    "source_context",
    "source_taxon_group",
    "source_ecological_group",
    "source_value",
    "source_value_token",
    "detection_status",
    "source_payload",
)
AGE = (
    "chronology_id",
    "source_age_type",
    "source_age_unit",
    "source_age_value",
    "source_age_older",
    "source_age_younger",
    "comparability_status",
    "source_payload",
)


def unique_rows(rows: Iterable[Row], key: str) -> dict[str, Row]:
    """Reject unidentified and repeated rows before constructing an index."""
    result = {}
    for row in rows:
        identity = row.get(key)
        if not isinstance(identity, str) or not identity or identity in result:
            raise ValueError(f"Missing or repeated source identity: {key}")
        result[identity] = row
    return result


def same_owner(row: Mapping[str, Any], owner: Mapping[str, Any]) -> bool:
    """Require every source owner key, including its country disposition."""
    return all(
        isinstance(owner.get(key), str)
        and bool(owner[key])
        and row.get(key) == owner[key]
        for key in OWNER
    )


def reported_depth(sample: Row) -> int | float | None:
    """Keep a finite reported depth; no offset, unit conversion or age is inferred."""
    value = sample.get("source_depth")
    if value is None:
        return None
    if type(value) not in (int, float):
        raise ValueError("Source depth must be a finite native number or null")
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError("Source depth must be a finite native number or null")
    return cast(int | float, value)


def source_depth_units(sample: Row) -> set[str]:
    """Normalize explicit depth-unit spellings without supplying a missing unit."""
    payload = sample.get("source_payload", {})
    values = [
        payload[key]
        for key in ("depthunits", "depthunit", "depth_unit", "depth_units")
        if payload.get(key) is not None
    ]
    if sample.get("source_depth_unit") is not None:
        values.append(sample["source_depth_unit"])
    units = set()
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Invalid explicit source depth unit")
        normalized = value.strip().casefold()
        units.add(
            "cm"
            if normalized
            in {"cm", "centimeter", "centimeters", "centimetre", "centimetres"}
            else normalized
        )
    return units


def depth_profile_status(samples: Iterable[Row]) -> str:
    """Qualify a source depth profile without aborting other independent sites."""
    try:
        explicit = set().union(*(source_depth_units(sample) for sample in samples))
    except ValueError:
        return "invalid_source_depth_unit"
    return (
        "explicit_unit_contradiction" if explicit - {"cm"} else "documented_neotoma_cm"
    )


def signature(row: Row, fields: tuple[str, ...]) -> str:
    """Compare literal typed values without summing counts or selecting an age."""
    return json.dumps(
        {key: row.get(key) for key in fields},
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


@dataclass
class DatasetRecords:
    """Owned source rows, not an admitted model series or independent core."""

    dataset: Row
    samples: dict[str, Row]
    measurements: dict[str, list[Row]]
    ages: dict[str, list[Row]]

    def vector(self, sample_id: str, *, pollen_only: bool) -> Counter[str]:
        """Preserve repeated components, explicit zeros and fractional values."""
        return Counter(
            signature(row, MEASUREMENT)
            for row in self.measurements.get(sample_id, [])
            if not pollen_only
            or is_native_pollen(
                row.get("source_element"), row.get("source_element_type")
            )
        )

    def age_claims(self, sample_id: str) -> Counter[str]:
        """Compare every literal claim while keeping claim identities separately."""
        return Counter(signature(row, AGE) for row in self.ages.get(sample_id, []))

    def depths(self) -> dict[int | float, list[str]]:
        """Retain every ID at a repeated depth rather than selecting one sample."""
        result: dict[int | float, list[str]] = defaultdict(list)
        for identity, sample in sorted(self.samples.items()):
            depth = reported_depth(sample)
            if depth is not None:
                result[depth].append(identity)
        return dict(sorted(result.items()))


def dataset_records(
    datasets: Iterable[Row],
    samples: Iterable[Row],
    observations: Iterable[Row],
    age_claims: Iterable[Row],
) -> dict[str, DatasetRecords]:
    """Reconcile source IDs and ownership before any comparison or tally."""
    dataset_index = unique_rows(datasets, "dataset_id")
    sample_index = unique_rows(samples, "sample_id")
    observation_index = unique_rows(observations, "observation_id")
    claim_index = unique_rows(age_claims, "chronology_claim_id")
    result = {
        key: DatasetRecords(row, {}, defaultdict(list), defaultdict(list))
        for key, row in sorted(dataset_index.items())
    }
    for identity, sample in sample_index.items():
        dataset_id = sample.get("dataset_id")
        owner = result.get(dataset_id) if isinstance(dataset_id, str) else None
        if owner is None or not same_owner(sample, owner.dataset):
            raise ValueError("Sample dataset ownership differs")
        reported_depth(sample)
        owner.samples[identity] = sample
    for rows, subject, destination in (
        (observation_index.values(), "sample_id", "measurements"),
        (claim_index.values(), "subject_id", "ages"),
    ):
        for row in rows:
            subject_id = row.get(subject)
            if not isinstance(subject_id, str) or subject_id not in sample_index:
                raise ValueError("Measurement or age claim sample ownership differs")
            subject_sample = sample_index[subject_id]
            if not same_owner(row, subject_sample):
                raise ValueError("Measurement or age claim sample ownership differs")
            if destination == "ages" and row.get("subject_type") != "sample":
                raise ValueError("Sample age claim subject type differs")
            record = result[subject_sample["dataset_id"]]
            target = (
                record.measurements if destination == "measurements" else record.ages
            )
            target[subject_id].append(row)
    return result
