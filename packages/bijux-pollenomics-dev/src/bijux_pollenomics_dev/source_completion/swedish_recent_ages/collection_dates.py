"""Compare a source BP point with collection year without assigning a date."""

from __future__ import annotations

from datetime import date
from decimal import Context, Decimal, InvalidOperation, localcontext
from typing import Any


def collection_year_relation(
    point_bp: object, collection_date: object
) -> dict[str, Any]:
    """Use year-level comparisons only; same-year ordering stays unresolved.

    The Neotoma BP datum is AD 1950. A point is a reported chronology claim,
    not a sample date, calibration interval, accepted chronology or admission.
    """
    if isinstance(point_bp, bool) or not isinstance(point_bp, (int, float)):
        raise ValueError("A finite source age point is required")
    try:
        point = Decimal(str(point_bp))
    except InvalidOperation as error:
        raise ValueError("A finite source age point is required") from error
    if not point.is_finite():
        raise ValueError("A finite source age point is required")
    with localcontext(Context(prec=28)):
        source_year = Decimal(1950) - point
    if collection_date is None:
        relation = "collection_date_unavailable"
    elif not isinstance(collection_date, str):
        relation = "collection_date_invalid"
    else:
        try:
            parsed = date.fromisoformat(collection_date)
            if parsed.isoformat() != collection_date:
                raise ValueError("Collection date is not canonical")
        except ValueError:
            relation = "collection_date_invalid_or_incomplete"
        else:
            if point <= 1949 - parsed.year:
                relation = "source_point_after_collection_year"
            elif point > 1950 - parsed.year:
                relation = "source_point_before_collection_year"
            else:
                relation = "same_calendar_year_order_unresolved"
    return {
        "source_calendar_year_approximate": str(source_year),
        "collection_date": collection_date,
        "relation": relation,
        "chronology_selected": False,
        "scientific_admission": False,
    }
