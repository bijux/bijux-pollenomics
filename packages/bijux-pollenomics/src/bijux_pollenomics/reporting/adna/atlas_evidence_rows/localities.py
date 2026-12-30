"""Load atlas-visible animal locality summaries."""

from __future__ import annotations

from collections.abc import Iterable
import json
from pathlib import Path
from typing import cast

from ....adna import (
    AdnaCoordinate,
    AdnaLocalityIdentity,
    AdnaLocalitySummary,
    build_species_support_matrix,
)
from ....adna.domain.models.localities import AdnaSampleChronologySupport
from ....adna.domain.source_text import (
    required_source_text,
    source_text_or_empty,
)
from ....adna.governance.atlas_candidates.chronology import (
    _atlas_public_locality_chronology,
)
from ....adna.governance.atlas_candidates.locality_values import (
    validated_locality_values,
)
from ....adna.governance.atlas_candidates.point_inputs import read_point_file
from ....adna.workflow.paths import adna_species_dir
from .chronology import _optional_str
from .service import build_tracked_animal_atlas_evidence_rows


def load_tracked_animal_mappable_localities(
    data_root: Path,
) -> tuple[AdnaLocalitySummary, ...]:
    """Load only the locality rows that are actually eligible for point publication."""
    visible_sites = {}
    for visible_row in build_tracked_animal_atlas_evidence_rows(data_root):
        key = (visible_row.species_latin_name, visible_row.site_record_id)
        if not all(key) or key in visible_sites:
            raise ValueError(f"Duplicate or missing atlas locality owner: {key!r}")
        visible_sites[key] = visible_row
    localities: list[AdnaLocalitySummary] = []
    seen: set[tuple[str, str]] = set()
    species_dir = adna_species_dir(Path(data_root))
    for species in build_species_support_matrix():
        if species.latin_name == "Homo sapiens":
            continue
        raw = read_point_file(
            species_dir / species.slug, "normalized/locality_summaries.json"
        )
        if raw is None:
            continue
        payload = json.loads(raw.decode("utf-8"))
        for row in payload.get("localities", []):
            if not isinstance(row, dict):
                continue
            identity = row.get("identity", {})
            if not isinstance(identity, dict):
                continue
            token = identity.get("stable_token")
            if not isinstance(token, str) or not token.strip():
                raise ValueError("Locality identity requires a stable token")
            key = (species.latin_name, token.strip())
            if row.get("species_latin_name") != species.latin_name:
                raise ValueError(f"Locality species conflicts with owner: {key!r}")
            if key in seen:
                raise ValueError(f"Duplicate source locality owner: {key!r}")
            seen.add(key)
            admitted = visible_sites.get(key)
            if admitted is None:
                continue
            if "sample_chronologies" not in row:
                row = row | {
                    "sample_chronologies": [
                        support.as_dict() for support in admitted.sample_chronologies
                    ]
                }
            locality = _parse_locality_summary(row)
            if (
                set(locality.sample_ids) != set(admitted.sample_ids)
                or locality.sample_count != admitted.sample_count
                or locality.nordic_inclusion is not admitted.nordic_inclusion
                or (locality.coordinates.latitude, locality.coordinates.longitude)
                != (admitted.latitude, admitted.longitude)
            ):
                raise ValueError(
                    f"Atlas locality evidence conflicts with visible owner: {key!r}"
                )
            localities.append(locality)
    missing = set(visible_sites).difference(seen)
    if missing:
        raise ValueError(
            f"Visible atlas locality owners missing from source: {sorted(missing)!r}"
        )
    localities.sort(
        key=lambda locality: (
            locality.species_latin_name,
            not locality.nordic_inclusion,
            locality.locality or "",
        )
    )
    return tuple(localities)


def _parse_locality_summary(payload: dict[str, object]) -> AdnaLocalitySummary:
    identity = payload.get("identity", {})
    coordinates = payload.get("coordinates", {})
    chronology = payload.get("chronology", {})
    if (
        not isinstance(identity, dict)
        or not isinstance(coordinates, dict)
        or not isinstance(chronology, dict)
    ):
        raise TypeError(
            "Tracked locality summary must include identity, coordinates, and chronology"
        )
    support_rows = payload.get("sample_chronologies", [])
    if not isinstance(support_rows, list) or any(
        not isinstance(row, dict) for row in support_rows
    ):
        raise TypeError("Tracked sample chronologies must be a list of objects")
    supports = tuple(AdnaSampleChronologySupport.from_dict(row) for row in support_rows)
    sample_ids, sample_count, inclusion, latitude, longitude = (
        validated_locality_values(payload)
    )
    return AdnaLocalitySummary(
        identity=AdnaLocalityIdentity(
            namespace=source_text_or_empty(identity.get("namespace")),
            stable_token=required_source_text(
                identity.get("stable_token"), "stable_token"
            ),
            locality_text=source_text_or_empty(identity.get("locality_text")),
            political_entity=_optional_str(identity.get("political_entity")),
            source_anchor_tokens=tuple(
                required_source_text(item, "source_anchor_token")
                for item in cast(
                    Iterable[object], identity.get("source_anchor_tokens", [])
                )
            ),
        ),
        species_latin_name=required_source_text(
            payload.get("species_latin_name"), "species_latin_name"
        ),
        species_common_name=source_text_or_empty(payload.get("species_common_name")),
        source_family=source_text_or_empty(payload.get("source_family")),
        source_releases=tuple(
            required_source_text(item, "source_releases")
            for item in cast(Iterable[object], payload.get("source_releases", []))
        ),
        record_modalities=tuple(
            required_source_text(item, "record_modalities")
            for item in cast(Iterable[object], payload.get("record_modalities", []))
        ),
        review_strengths=tuple(
            required_source_text(item, "review_strengths")
            for item in cast(Iterable[object], payload.get("review_strengths", []))
        ),
        provenance_qualities=tuple(
            required_source_text(item, "provenance_qualities")
            for item in cast(Iterable[object], payload.get("provenance_qualities", []))
        ),
        locality=_optional_str(payload.get("locality")),
        coordinates=AdnaCoordinate(
            latitude=latitude,
            longitude=longitude,
            latitude_text=source_text_or_empty(coordinates.get("latitude_text")),
            longitude_text=source_text_or_empty(coordinates.get("longitude_text")),
            confidence=source_text_or_empty(coordinates.get("confidence")) or "unknown",
        ),
        sample_count=sample_count,
        sample_ids=tuple(sample_ids),
        datasets=tuple(
            required_source_text(item, "datasets")
            for item in cast(Iterable[object], payload.get("datasets", []))
        ),
        chronology=_atlas_public_locality_chronology(chronology),
        sample_chronologies=supports,
        sample_namespace=source_text_or_empty(payload.get("sample_namespace")),
        project_accessions=tuple(
            required_source_text(item, "project_accessions")
            for item in cast(Iterable[object], payload.get("project_accessions", []))
        ),
        original_location_text=source_text_or_empty(
            payload.get("original_location_text")
        ),
        nordic_inclusion=inclusion,
        nordic_inclusion_reason=source_text_or_empty(
            payload.get("nordic_inclusion_reason")
        ),
        interpretation_note=source_text_or_empty(payload.get("interpretation_note")),
    )
