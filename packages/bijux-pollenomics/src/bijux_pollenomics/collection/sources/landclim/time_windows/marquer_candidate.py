"""Compare unlocated Marquer cells with a separately pinned PFT candidate."""

from __future__ import annotations

import hashlib
from typing import Any

from ....intake.workbooks import CapturedWorkbook

_PFT_SHA256 = "49146055ab0244bb77967304f39161392dbec0b70e7f8ec6f35776b73b4daee8"
_SINGLETONS = (
    ("Picea", "TBE1"),
    ("Abies", "TBE2"),
    ("Pinus", "IBE"),
    ("Juniperus", "TSE"),
    ("Salix", "TSD"),
    ("Calluna vulgaris", "LSE"),
)


def compare_gc17_candidate(
    inventory: dict[str, Any], pft: CapturedWorkbook
) -> dict[str, Any] | None:
    """Screen the separately pinned PFT workbook without assigning a polygon."""
    from ....intake.workbooks import read_xlsx_sheet_rows
    from . import _landclim_i_header_index, clean_optional_text, parse_float

    if hashlib.sha256(pft.payload).hexdigest() != _PFT_SHA256:
        return None
    source = {row["record_id"]: row for row in inventory["records"]}
    comparisons: list[dict[str, Any]] = []
    for record_id, window in (
        ("GC17-3", "350-700"),
        ("GC17-8", "2700-3200"),
        ("GC17-14", "5700-6200"),
    ):
        mean_rows = read_xlsx_sheet_rows(pft, window + "BPmeanLC")
        error_rows = read_xlsx_sheet_rows(pft, window + "BPSE")
        header_index = _landclim_i_header_index(mean_rows)
        if _landclim_i_header_index(error_rows) != header_index:
            raise ValueError("LandClim I candidate headers differ")
        headers = mean_rows[header_index]
        if error_rows[header_index] != headers or len(headers) != len(set(headers)):
            raise ValueError("LandClim I candidate headers differ")
        grid_index = headers.index("LCGRID_ID")
        columns = {target: headers.index(target) for _, target in _SINGLETONS}
        target_means = [
            row
            for row in mean_rows[header_index + 1 :]
            if len(row) > grid_index and clean_optional_text(row[grid_index]) == "787"
        ]
        target_errors = [
            row
            for row in error_rows[header_index + 1 :]
            if len(row) > grid_index and clean_optional_text(row[grid_index]) == "787"
        ]
        if len(target_means) != 1 or len(target_errors) != 1:
            raise ValueError("LandClim I candidate row is not unique")

        def values(
            row: list[str], indices: dict[str, int] = columns
        ) -> dict[str, float]:
            result = {
                name: parse_float(row[column]) if column < len(row) else None
                for name, column in indices.items()
            }
            if any(value is None for value in result.values()):
                raise ValueError("LandClim I candidate values are incomplete")
            return {
                name: float(value)
                for name, value in result.items()
                if value is not None
            }

        target = values(target_means[0])
        errors = values(target_errors[0])
        native = source[record_id]
        source_means = {
            name: native["means"][name]
            for name, _ in _SINGLETONS
            if name in native["means"]
        }
        source_errors = {
            name: native["standard_errors"][name]
            for name, _ in _SINGLETONS
            if name in native["standard_errors"]
        }
        if source_means:
            if len(source_means) != len(_SINGLETONS) or len(source_errors) != len(
                _SINGLETONS
            ):
                raise ValueError("Marquer candidate values are incomplete")
            matches = []
            complete_candidate_count = 0
            for row in mean_rows[header_index + 1 :]:
                if (
                    len(row) <= grid_index
                    or not clean_optional_text(row[grid_index]).isdigit()
                ):
                    continue
                try:
                    other = values(row)
                except ValueError:
                    continue
                complete_candidate_count += 1
                if all(
                    source_means[name] == other[target_name]
                    for name, target_name in _SINGLETONS
                ):
                    matches.append(clean_optional_text(row[grid_index]))
            if matches != ["787"]:
                raise ValueError("LandClim I six-mean candidate is not unique")
            status = "unique_six_mean_match"
        else:
            if source_errors:
                raise ValueError("Marquer missing means have source errors")
            complete_candidate_count = None
            status = "source_missing_target_present"
        comparisons.append(
            {
                "source_record_id": record_id,
                "time_window": window + " BP",
                "status": status,
                "complete_candidate_count": complete_candidate_count,
                "matched_means": source_means,
                "target_means": target,
                "source_errors": source_errors,
                "target_errors": errors,
            }
        )
    return {
        "candidate_grid_id": "787",
        "dataset_id": "897303",
        "source_sha256": _PFT_SHA256,
        "source_doi": "https://doi.org/10.1594/PANGAEA.897303",
        "license": "CC BY 4.0",
        "attribution": "Gaillard, Marie-José (2019), PANGAEA, doi:10.1594/PANGAEA.897303",
        "value_unit": "proportion_of_grid_cell",
        "pollen_input_rights": "not_established",
        "status": "numeric_candidate_not_identity_or_geometry",
        "windows": comparisons,
    }
