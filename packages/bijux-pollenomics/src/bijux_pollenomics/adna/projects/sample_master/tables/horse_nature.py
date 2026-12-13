"""Nature horse-study sample projection."""

from __future__ import annotations

from decimal import Decimal
import re

from bijux_pollenomics.adna.domain.chronology_epoch import source_bound_chronology
from bijux_pollenomics.adna.sources.archive import AdnaArchiveProject
from bijux_pollenomics.adna.species.definitions import AdnaSpeciesDefinition

from ..identity import (
    _cell_value,
    _format_horse_age_text,
    _is_missing_source_value,
    _normalize_sample_label,
    _parse_gps_coordinate_pair,
)
from ..models import AdnaProjectSampleMasterRow

_NEW_SEQUENCING_PUBLICATIONS = frozenset(
    {
        "this study",
        "this study + fages et al. (2019)",
        "this study + gaunitz et al. (2018)",
    }
)

_GINNERUP_SOURCE = (
    "data/adna/governance/source_library/papers/10.1038-s41586-021-04018-9/"
    "supplementary/41586_2021_4018_MOESM5_ESM.xlsx"
)
_GINNERUP_ROWS = {252: "DJM130x6_Dan_m3011", 253: "DJM613x1_Dan_m2994"}


def _source_chronology_posture(
    row: tuple[str, ...], header_map: dict[str, int]
) -> tuple[str, str]:
    """Qualify the selected BP estimate using this sample's own source fields."""

    def value(field: str) -> str:
        index = header_map.get(field)
        return "" if index is None else _cell_value(row, index)

    estimate = value("AgeEstimate (BP)")
    context = value("Context")
    death = re.search(r"date of death\s*=\s*([\d,]+)\s*CE\b", context, re.IGNORECASE)
    if (
        death
        and estimate.isdigit()
        and 1950 - int(death.group(1).replace(",", "")) == int(estimate)
    ):
        return "historical_or_recent_date", "sample_precise_point"
    source_fields = [
        value(field) for field in ("UCIAMS", "14C (uncal BP)", "±", "From", "To")
    ]
    negative_method = re.search(
        r"\b(?:not|no)\s+(?:directly?\s+)?(?:radiocarbon|14c|carbon[- ]?14|dated)\b",
        context,
        re.IGNORECASE,
    )
    bounds = source_fields[3:]
    calibrated_contains_estimate = False
    if all(re.fullmatch(r"-?\d{1,8}", item) for item in bounds) and re.fullmatch(
        r"\d{1,8}", estimate
    ):
        first, last = (int(item) for item in bounds)
        if first != 0 and last != 0 and first <= last:

            def calendar_to_bp(year: int) -> int:
                # The table labels signed endpoints BCE/CE; no year zero is assumed.
                return 1950 - year if year > 0 else 1949 - year

            younger = calendar_to_bp(last)
            older = calendar_to_bp(first)
            calibrated_contains_estimate = younger <= int(estimate) <= older
    if (
        negative_method is None
        and calibrated_contains_estimate
        and all(not _is_missing_source_value(item) for item in source_fields)
        and re.fullmatch(r"\d+", source_fields[0])
        and all(re.fullmatch(r"-?\d+(?:\.\d+)?", item) for item in source_fields[1:])
        and Decimal(source_fields[1]) >= 0
        and Decimal(source_fields[2]) >= 0
    ):
        return "direct_radiocarbon_date", "sample_approximate_or_modeled"
    if re.search(r"\b\d+(?:st|nd|rd|th)\s+century\b", context, re.IGNORECASE):
        return "archaeological_context_date", "contextual_interval"
    return "unresolved", "unresolved"


def _build_horse_nature_rows(
    *,
    species: AdnaSpeciesDefinition,
    project: AdnaArchiveProject,
    source_path: str,
    rows: tuple[tuple[str, ...], ...],
    archive_sample_labels: dict[str, str],
) -> tuple[AdnaProjectSampleMasterRow, ...]:
    if len(rows) < 6:
        return ()
    headers = rows[4]
    header_map = {
        value.strip(): index for index, value in enumerate(headers) if value.strip()
    }
    sample_index = header_map.get("SampleName")
    gps_index = header_map.get("GPS Coordinates")
    site_index = header_map.get("Site")
    country_index = header_map.get("Country")
    publication_index = header_map.get("Publication")
    age_index = header_map.get("AgeEstimate (BP)")
    if sample_index is None or publication_index is None:
        return ()

    built_rows: list[AdnaProjectSampleMasterRow] = []
    for row_number, row in enumerate(rows[5:], start=6):
        sample_label = _cell_value(row, sample_index)
        publication = _cell_value(row, publication_index)
        if (
            not sample_label
            or publication.casefold() not in _NEW_SEQUENCING_PUBLICATIONS
        ):
            continue
        sample_accession = archive_sample_labels.get(
            _normalize_sample_label(sample_label), ""
        )
        gps = "" if gps_index is None else _cell_value(row, gps_index)
        ginnerup_exception = (
            project.project_accession == "PRJEB44430"
            and source_path == _GINNERUP_SOURCE
            and _GINNERUP_ROWS.get(row_number) == sample_label
            and site_index is not None
            and _cell_value(row, site_index) == "Ginnerup"
            and gps == "56.41134 N, 10.74481 N"
        )
        latitude_text, longitude_text = _parse_gps_coordinate_pair(
            gps, allow_north_longitude=ginnerup_exception
        )
        stable_anchor = sample_accession or sample_label
        excerpt = " | ".join(value for value in row if value)[:300]
        if ginnerup_exception:
            excerpt += " | source longitude 10.74481 N retained as positive longitude under the Ginnerup coordinate exception"
        evidence_class, precision = (
            _source_chronology_posture(row, header_map)
            if source_bound_chronology()
            else ("", "")
        )
        built_rows.append(
            AdnaProjectSampleMasterRow(
                species_latin_name=species.latin_name,
                species_common_name=species.common_name,
                project_accession=project.project_accession,
                repo_stable_sample_id=f"{project.project_accession}:{stable_anchor}".casefold(),
                archive_native_sample_id=sample_accession,
                paper_native_sample_label=sample_label,
                supplementary_table_sample_label=sample_label,
                preferred_sample_label=sample_label,
                sample_basis="supplementary_table_sample_label_anchor",
                sample_evidence_status="direct_table_extracted",
                sample_lineage_path=source_path,
                sample_lineage_locator=f"SI Table 1!row{row_number}",
                sample_lineage_excerpt=excerpt,
                sample_identity_resolution="final",
                sample_ambiguity_note="",
                locality_text=""
                if site_index is None
                else _cell_value(row, site_index),
                political_entity=""
                if country_index is None
                else _cell_value(row, country_index),
                latitude_text=latitude_text,
                longitude_text=longitude_text,
                chronology_text=""
                if age_index is None
                else _format_horse_age_text(_cell_value(row, age_index)),
                chronology_evidence_class=evidence_class,
                chronology_precision_posture=precision,
            )
        )
    return tuple(built_rows)
