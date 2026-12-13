"""Preserve source-owned coordinate pairs when sample rows are reconciled."""

from __future__ import annotations

from decimal import Decimal, DecimalException

from .models import AdnaProjectSampleMasterRow

_WITHHELD = "Coordinate claims withheld;"


def _coordinate_key(value: str) -> tuple[str, object] | None:
    text = value.strip()
    if text.casefold() in {"", "-", "n/a", "na", "not available"}:
        return None
    try:
        numeric = Decimal(text)
        if numeric.is_finite():
            return ("number", numeric)
    except DecimalException:
        pass
    return ("text", text)


def reconcile_coordinate_claims(
    rows: list[AdnaProjectSampleMasterRow],
) -> tuple[str, str, str]:
    """Select only a source-complete pair compatible with every reported component.

    The returned note describes newly withheld raw components and their sources.
    The caller must also retain each original note verbatim: on regrouping this
    helper does not repeat earlier notes. Numeric variants compare exactly without
    binary floating-point narrowing. A prior withholding note prevents later
    readmission; a literal matching that marker also causes conservative refusal.
    """
    claims = [
        (
            row.latitude_text,
            row.longitude_text,
            row.sample_lineage_path,
            row.sample_lineage_locator,
        )
        for row in rows
        if _coordinate_key(row.latitude_text) is not None
        or _coordinate_key(row.longitude_text) is not None
    ]
    previous = sorted(
        {
            row.sample_ambiguity_note
            for row in rows
            if _WITHHELD in row.sample_ambiguity_note
        }
    )
    if previous:
        return (
            "",
            "",
            _WITHHELD
            + " prior source claims remain withheld; additional source claims: "
            + repr(sorted(set(claims))),
        )
    if not claims:
        return "", "", ""
    latitudes = {
        _coordinate_key(lat)
        for lat, _, _, _ in claims
        if _coordinate_key(lat) is not None
    }
    longitudes = {
        _coordinate_key(lon)
        for _, lon, _, _ in claims
        if _coordinate_key(lon) is not None
    }
    complete = [
        (lat, lon)
        for lat, lon, _, _ in claims
        if _coordinate_key(lat) is not None and _coordinate_key(lon) is not None
    ]
    if len(latitudes) == 1 and len(longitudes) == 1 and complete:
        latitude, longitude = min(complete)
        return latitude, longitude, ""
    note = (
        "Coordinate claims withheld; no single source-complete pair agrees with all reported components: "
        + repr(sorted(set(claims)))
    )
    return "", "", note
