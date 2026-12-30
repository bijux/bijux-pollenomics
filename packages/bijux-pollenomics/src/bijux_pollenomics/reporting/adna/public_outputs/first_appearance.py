from __future__ import annotations

from typing import cast

from .chronology_comparisons import _interval_from_row


def _build_first_appearance_by_country(
    country_payloads: list[dict[str, object]],
) -> dict[str, object]:
    """Select the oldest admitted endpoint; ties use a stable source identity order.

    A representative of tied endpoints does not establish the oldest realized age.
    """
    rows: list[dict[str, object]] = []
    input_locality_count = 0
    dated_locality_count = 0
    undated_locality_count = 0
    invalid_interval_count = 0
    for payload in country_payloads:
        country = str(payload.get("country", ""))
        localities = payload.get("localities", [])
        if not isinstance(localities, list):
            continue
        grouped: dict[tuple[str, str], list[dict[str, object]]] = {}
        for row in localities:
            if not isinstance(row, dict):
                continue
            key = (str(row["species_latin_name"]), str(row["animal_scope"]))
            grouped.setdefault(key, []).append(row)
        for (species_name, animal_scope), species_rows in sorted(grouped.items()):
            input_locality_count += len(species_rows)
            dated_rows = [
                (row, first_signal)
                for row in species_rows
                if (first_signal := _first_signal_bp(row)) is not None
            ]
            dated_locality_count += len(dated_rows)
            undated_locality_count += len(species_rows) - len(dated_rows)
            invalid_interval_count += sum(
                1
                for row in species_rows
                if _first_signal_bp(row) is None
                and (
                    row.get("time_start_bp") is not None
                    or row.get("time_end_bp") is not None
                )
            )
            if not dated_rows:
                continue
            oldest_row, first_signal_bp = min(
                dated_rows,
                key=lambda item: (
                    -item[1],
                    *(
                        str(item[0].get(field, ""))
                        for field in (
                            "project_accession",
                            "locality",
                            "time_label",
                            "country_assignment_confidence",
                            "species_common_name",
                        )
                    ),
                ),
            )
            rows.append(
                {
                    "country": country,
                    "species_latin_name": species_name,
                    "species_common_name": str(oldest_row["species_common_name"]),
                    "animal_scope": animal_scope,
                    "first_signal_bp": first_signal_bp,
                    "time_label": str(oldest_row["time_label"]),
                    "project_accession": str(oldest_row["project_accession"]),
                    "locality": str(oldest_row["locality"]),
                    "assignment_confidence": str(
                        oldest_row["country_assignment_confidence"]
                    ),
                }
            )
    rows.sort(
        key=lambda row: (
            row["country"],
            -int(cast(str, row["first_signal_bp"])),
            row["species_latin_name"],
        )
    )
    return {
        "schema_version": "animal-first-appearance-by-country.v1",
        "reconciliation": {
            "input_locality_count": input_locality_count,
            "dated_locality_count": dated_locality_count,
            "undated_locality_count": undated_locality_count,
            "refusal_reason_counts": {
                "chronology_unavailable": undated_locality_count
                - invalid_interval_count,
                **(
                    {"invalid_interval": invalid_interval_count}
                    if invalid_interval_count
                    else {}
                ),
            },
        },
        "rows": rows,
    }


def _first_signal_bp(row: dict[str, object]) -> int | None:
    interval = _interval_from_row(row)
    return interval[1] if interval is not None else None
