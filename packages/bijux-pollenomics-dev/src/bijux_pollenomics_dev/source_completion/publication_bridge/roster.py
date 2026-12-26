"""Project all native edition rows without filtering on selected grid centres."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from typing import Any

from bijux_pollenomics.collection.sources.landclim.publication_rows import (
    PublicationRow,
)
from bijux_pollenomics.collection.sources.landclim.sites import (
    normalize_landclim_country_hint,
    parse_coordinate,
)


def _coordinates(latitude: str, longitude: str) -> tuple[float | None, float | None]:
    try:
        return parse_coordinate(latitude, axis="latitude"), parse_coordinate(
            longitude, axis="longitude"
        )
    except ValueError:
        return None, None


def bridge_rows(
    native: tuple[PublicationRow, ...],
    normalized: list[dict[str, str]],
    grid_points: Mapping[int, tuple[float, float]],
    centre_countries: Mapping[tuple[float, float], str],
) -> list[dict[str, Any]]:
    """Keep original rows, all join failures and both geographic anti-joins."""
    index = {row["record_id"]: row for row in normalized}
    if len(index) != len(normalized) or len({r.source_id for r in native}) != len(
        native
    ):
        raise ValueError("Publication or normalized source identity repeats")
    output = []
    seen: set[str] = set()
    group = ""
    workbook = ""
    for row in native:
        values = dict(row.cells)
        if workbook != row.workbook:
            workbook, group = row.workbook, ""
        if row.edition == "900966" and values.get("A"):
            group = values["A"].replace("-", "").strip()
        if row.edition == "937075":
            name, sequence = values.get("A", ""), values.get("B", "")
            latitude, longitude = values.get("F", ""), values.get("E", "")
            reported, count, assigned = (
                values.get("I", ""),
                values.get("L", ""),
                values.get("H", ""),
            )
            identity = f"937075:{sequence.strip()}"
        else:
            name = sequence = values.get("B", "")
            latitude, longitude = values.get("D", ""), values.get("E", "")
            reported = values.get("A", "") if row.edition == "897303" else ""
            count, assigned = "", group if row.edition == "900966" else ""
            y, x = _coordinates(latitude, longitude)
            identity = (
                f"900966:{group}:{name.strip()}"
                if row.edition == "900966"
                else (
                    f"897303:{name.strip()}:{y:.6f}:{x:.6f}"
                    if y is not None and x is not None
                    else ""
                )
            )
        normalized_row = index.get(identity)
        if normalized_row is not None:
            seen.add(identity)
        reported_country = normalize_landclim_country_hint(reported)
        projected_country = normalized_row["country"] if normalized_row else ""
        country = reported_country or projected_country
        point = (
            grid_points.get(int(assigned))
            if row.edition == "937075" and assigned.isdigit()
            else None
        )
        centre = centre_countries.get(point, "") if point else ""
        member = centre == "Sweden" if point else None
        relation = "not_assessed"
        if row.edition == "937075" and country == "Sweden" and member is False:
            relation = "swedish_outside_selected_centres"
        elif (
            row.edition == "937075"
            and country in {"Denmark", "Finland", "Norway"}
            and member is True
        ):
            relation = "external_inside_selected_centres"
        output.append(
            {
                "source_id": row.source_id,
                "edition": row.edition,
                "publication_vintage": {
                    "897303": "Gaillard-Lemdahl2019",
                    "900966": "Marquer2017-publication-2019-deposit",
                    "937075": "Fyfe2021-June2021-results",
                }[row.edition],
                "workbook": row.workbook,
                "workbook_sha256": row.workbook_sha256,
                "worksheet": row.worksheet,
                "worksheet_row": row.worksheet_row,
                "native_cells": values,
                "native_header_cells": {
                    str(number): dict(cells) for number, cells in row.header_cells
                },
                "source_name_status": "reported" if name else "missing_name_retained",
                "source_name": name,
                "source_sequence": sequence,
                "reported_country_raw": reported,
                "reported_country": reported_country,
                "normalized_source_id": identity if normalized_row else None,
                "normalized_country_projection": projected_country,
                "country_basis": "native_reported_country"
                if reported_country
                else "retained_normalized_point_projection"
                if projected_country
                else "unresolved",
                "nordic_member": country in {"Sweden", "Norway", "Finland", "Denmark"},
                "source_join_status": "matched_normalized_roster"
                if normalized_row
                else "retained_native_row_not_in_normalized_roster",
                "assigned_cell_raw": assigned,
                "cell_assignment_basis": "native_LCGRID_ID"
                if row.edition == "937075"
                else "native_grid_group_no_native_LCGRID_ID"
                if assigned
                else "no_assignment_in_site_metadata",
                "grid_longitude": point[0] if point else None,
                "grid_latitude": point[1] if point else None,
                "centre_country": centre or "not_in_retained_centre_frame",
                "swedish_centre_member": member,
                "geography_relation": relation,
                "assessment_effect": "geography_changes;independence_not_established"
                if relation != "not_assessed"
                else "not_assessed",
                "reported_sample_count_raw": count,
                "reported_sample_claim": int(count) if count.isdigit() else None,
                "reported_sample_claim_status": "reported"
                if count.isdigit()
                else "missing"
                if not count.strip()
                else "unsupported_native_claim",
                "sample_count_scope": "publication_claim_not_native_observation_count",
                "latitude_raw": latitude,
                "longitude_raw": longitude,
                "coordinate_display_formats": dict(row.formats),
                "coordinate_accuracy": "not_authenticated",
                "coordinate_precision_basis": "native_spelling_and_display_only_no_survey_accuracy",
                "publication_membership": True,
                "verified_released_estimate_contribution": False,
                "individual_window_contribution": "unresolved",
                "historical_primary_input_authentication": "not_authenticated",
                "rights": "per_sequence_unresolved",
            }
        )
    if seen != set(index):
        raise ValueError(
            f"Normalized publication identities lost: {sorted(set(index) - seen)}"
        )
    return output


def country_table(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Count original rows by asset, keeping duplicate edition representations separate."""
    counts = Counter(
        (
            r["edition"],
            r["workbook"],
            r["reported_country_raw"],
            r["normalized_country_projection"],
            r["centre_country"],
        )
        for r in rows
        if r["nordic_member"]
    )
    return [
        dict(
            zip(
                (
                    "edition",
                    "workbook",
                    "reported_country_raw",
                    "normalized_country_projection",
                    "centre_country",
                    "source_rows",
                ),
                (*key, value),
                strict=True,
            )
        )
        for key, value in sorted(counts.items())
    ]
