"""Project retained publication context claims without merging edition identities."""

from __future__ import annotations

from collections.abc import Mapping
import re
from typing import Any

from .roles import ContextRole, checked_roles, context_role


def _window_columns(headers: dict[str, dict[str, str]]) -> list[str]:
    first, second = headers.get("1", {}), headers.get("2", {})
    columns = set(first) | set(second)
    if any(re.fullmatch(r"[A-Z]+", column) is None for column in columns):
        raise ValueError("Native header column address is invalid")

    def order(column: str) -> int:
        number = 0
        for letter in column:
            number = number * 26 + ord(letter) - ord("A") + 1
        return number

    owner = ""
    output = []
    for column in sorted(columns, key=order):
        owner = first.get(column, "").strip() or owner
        if owner == "Basin type (ie. Lake or Bog)":
            if not second.get(column, "").strip():
                raise ValueError("LandClim I context window has no source label")
            output.append(column)
    if not output:
        raise ValueError("LandClim I context window headers are missing")
    return output


def publication_roles(rows: list[dict[str, Any]]) -> tuple[ContextRole, ...]:
    """Keep Swedish metadata rows and each explicit LandClim I context cell.

    Source country and normalized point assignment remain distinct from grid
    centre membership. Native publication rows are not independent pollen sites.
    """
    output = []
    seen = set()
    for row in rows:
        identity = row["source_id"]
        if not isinstance(identity, str) or not identity or identity in seen:
            raise ValueError("Publication row identity is missing or repeated")
        seen.add(identity)
        country = row["reported_country"] or row["normalized_country_projection"]
        if country != "Sweden":
            continue
        values, headers = row["native_cells"], row["native_header_cells"]
        cells_ = [values, *headers.values()] if isinstance(headers, Mapping) else [None]
        if any(
            not isinstance(cells, Mapping)
            or any(
                not isinstance(k, str) or not isinstance(v, str)
                for k, v in cells.items()
            )
            for cells in cells_
        ):
            raise ValueError("Native context cells and headers must retain text")
        edition, workbook = row["edition"], row["workbook"]
        partition = f"landclim:{edition}:{workbook}"
        base = {
            "partition": partition,
            "site_id": identity,
            "country_status": row["country_basis"],
        }
        if edition == "897303":
            columns = _window_columns(headers)
            for column in columns:
                output.append(
                    context_role(
                        **base,
                        record_id=f"{identity}:{column}",
                        locator=f"{identity}:{column}",
                        literal=values.get(column),
                        source_period=headers["2"][column],
                        vocabulary="landclim_i_window",
                        owner_id=identity,
                    )
                )
        elif edition in {"937075", "900966"}:
            column, heading = (
                ("C", "siteType") if edition == "937075" else ("H", "Basin type")
            )
            if headers.get("1", {}).get(column) != heading:
                raise ValueError(
                    "Publication context column differs from its native header"
                )
            output.append(
                context_role(
                    **base,
                    record_id=identity,
                    locator=f"{identity}:{column}",
                    literal=values.get(column),
                    publication_sample_claim_raw=values.get("L")
                    if edition == "937075"
                    else None,
                )
            )
        else:
            raise ValueError("Publication context edition is unsupported")
    return checked_roles(output)
