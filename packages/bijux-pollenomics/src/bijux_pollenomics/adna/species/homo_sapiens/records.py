"""AADR annotation-row parsing into canonical Homo sapiens records."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import csv
from dataclasses import replace
import io
from pathlib import Path

from bijux_pollenomics.adna.domain.locality import build_locality_identity
from bijux_pollenomics.adna.domain.models import (
    AdnaCoordinate,
    AdnaSampleIdentity,
    AdnaSampleRecord,
)
from bijux_pollenomics.adna.species.homo_sapiens_schema import (
    resolve_homo_sapiens_schema,
    schema_value,
)

from .dating import dating_basis, sample_chronology
from .materialization.coordinates import parse_aadr_coordinates
from .text import clean_text


def iter_homo_sapiens_samples_from_anno(
    path: Path,
    *,
    dataset_name: str,
    source_release: str,
    source_family: str,
    record_modality: str,
    review_strength: str,
    provenance_quality: str,
) -> Iterable[AdnaSampleRecord]:
    """Yield source records; unusable coordinates retain refusal evidence.

    Missing or partial coordinates do not create a point. The source-accountability
    loader retains every original row, including rows without a usable identity.
    """
    with path.open(encoding="utf-8-sig", newline="") as handle:
        yield from _iter_samples_from_handle(
            handle,
            dataset_name=dataset_name,
            source_release=source_release,
            source_family=source_family,
            record_modality=record_modality,
            review_strength=review_strength,
            provenance_quality=provenance_quality,
        )


def iter_homo_sapiens_samples_from_bytes(
    raw: bytes,
    *,
    dataset_name: str,
    source_release: str,
    source_family: str,
    record_modality: str,
    review_strength: str,
    provenance_quality: str,
) -> Iterable[AdnaSampleRecord]:
    with io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline="") as handle:
        yield from _iter_samples_from_handle(
            handle,
            dataset_name=dataset_name,
            source_release=source_release,
            source_family=source_family,
            record_modality=record_modality,
            review_strength=review_strength,
            provenance_quality=provenance_quality,
        )


def _iter_samples_from_handle(
    handle: Iterable[str],
    *,
    dataset_name: str,
    source_release: str,
    source_family: str,
    record_modality: str,
    review_strength: str,
    provenance_quality: str,
) -> Iterable[AdnaSampleRecord]:
    reader = csv.reader(handle, delimiter="\t")
    headings = next(reader, ())
    schema = resolve_homo_sapiens_schema(headings)
    selected = {
        name: headings.index(name) for name in schema.values() if name is not None
    }
    for values in reader:
        if not values:
            continue
        if len(values) != len(headings):
            raise ValueError(
                f"AADR annotation row ending on line {reader.line_num} "
                f"has {len(values)} fields; expected {len(headings)}"
            )
        row = {name: values[index] for name, index in selected.items()}
        record = _parse_sample_row(
            row,
            schema=schema,
            dataset_name=dataset_name,
            source_release=source_release,
            source_family=source_family,
            record_modality=record_modality,
            review_strength=review_strength,
            provenance_quality=provenance_quality,
        )
        if record is not None:
            yield record


def _parse_sample_row(
    row: Mapping[str, str],
    *,
    schema: Mapping[str, str | None],
    dataset_name: str,
    source_release: str,
    source_family: str,
    record_modality: str,
    review_strength: str,
    provenance_quality: str,
) -> AdnaSampleRecord | None:
    genetic_id = clean_text(schema_value(row, schema, "genetic_id"))
    latitude_raw = schema_value(row, schema, "latitude")
    longitude_raw = schema_value(row, schema, "longitude")
    coordinate = parse_aadr_coordinates(latitude_raw, longitude_raw)
    if not genetic_id or coordinate.status in {"missing", "partial"}:
        return None
    latitude_text = clean_text(latitude_raw) if coordinate.admitted else latitude_raw
    longitude_text = clean_text(longitude_raw) if coordinate.admitted else longitude_raw
    latitude = coordinate.latitude
    longitude = coordinate.longitude
    source_locality = clean_text(schema_value(row, schema, "locality"))
    locality = source_locality or "Unspecified locality"
    political_entity = clean_text(schema_value(row, schema, "political_entity"))
    locality_identity = build_locality_identity(
        species_name="Homo sapiens",
        source_family=source_family,
        locality_text=locality,
        political_entity=political_entity,
        latitude_text=latitude_text,
        longitude_text=longitude_text,
    )
    return AdnaSampleRecord(
        identity=AdnaSampleIdentity(
            namespace="homo_sapiens:aadr_genetic_id",
            stable_token=genetic_id,
            accession_lineage=(
                "species:Homo sapiens",
                f"source:{source_family}",
                f"release:{source_release}",
                f"dataset:{dataset_name}",
                f"genetic_id:{genetic_id}",
            ),
        ),
        locality_identity=replace(locality_identity, locality_text=source_locality),
        species_latin_name="Homo sapiens",
        species_common_name="human",
        source_family=source_family,
        source_release=source_release,
        record_modality=record_modality,
        review_strength=review_strength,
        provenance_quality=provenance_quality,
        master_id=clean_text(schema_value(row, schema, "master_id")),
        group_id=clean_text(schema_value(row, schema, "group_id")),
        locality=locality,
        political_entity=political_entity,
        coordinates=AdnaCoordinate(
            latitude=latitude,
            longitude=longitude,
            latitude_text=latitude_text,
            longitude_text=longitude_text,
            confidence="unknown",
        ),
        publication=clean_text(schema_value(row, schema, "publication")),
        year_first_published=clean_text(
            schema_value(row, schema, "year_first_published")
        ),
        full_date=clean_text(schema_value(row, schema, "full_date")),
        chronology=sample_chronology(row, schema),
        data_type=clean_text(schema_value(row, schema, "data_type")),
        molecular_sex=clean_text(schema_value(row, schema, "molecular_sex")),
        datasets=(dataset_name,),
    )


_dating_basis = dating_basis
