"""SEAD chronology normalization and interval semantics."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
import re

from bijux_pollenomics.core.bp_time import normalize_bp_interval
from bijux_pollenomics.core.text import clean_optional_text

from .values import parse_optional_int

RELATIVE_AGE_BOUND_FIELDS = (
    "cal_age_younger",
    "cal_age_older",
    "c14_age_younger",
    "c14_age_older",
)


def relative_age_bounds_status(bounds: Mapping[str, object]) -> str:
    """Distinguish native calendar and C14 bounds without converting scales."""
    if set(bounds) - set(RELATIVE_AGE_BOUND_FIELDS):
        return "invalid"
    values = {name: bounds.get(name) for name in RELATIVE_AGE_BOUND_FIELDS}
    if any(
        value is not None and parse_optional_int(value) is None
        for value in values.values()
    ):
        return "invalid"
    calendar = [values["cal_age_younger"], values["cal_age_older"]]
    radiocarbon = [values["c14_age_younger"], values["c14_age_older"]]
    if any(
        sead_rounding_hides_negative_bp(value, age_type="cal bp") for value in calendar
    ):
        return "negative_calendar_precision_loss"
    has_calendar = any(value is not None for value in calendar)
    has_radiocarbon = any(value is not None for value in radiocarbon)
    if has_calendar and has_radiocarbon and any(value is None for value in calendar):
        return "mixed_incomplete_calendar"
    if has_calendar:
        if any(value is None for value in calendar):
            return "calendar_partial"
        if Decimal(str(calendar[0])) > Decimal(str(calendar[1])):
            return "calendar_order_conflict"
        return "calendar"
    if has_radiocarbon:
        return "radiocarbon_only"
    return "missing"


BP_REFERENCE_YEAR = 1950
_CALIBRATED_BP_AGE_TYPES = frozenset(
    {"cal bp", "calibrated years bp", "calendar years before present"}
)
_COMMON_ERA_AGE_TYPES = frozenset({"ad", "ce", "anno domini", "common era"})
_BEFORE_COMMON_ERA_AGE_TYPES = frozenset(
    {"bc", "bce", "before christ", "before common era"}
)


_PERIOD_LABEL_PATTERNS = (
    (re.compile(r"\bquaternary\b", re.IGNORECASE), "quaternary"),
    (re.compile(r"\bholocene\b", re.IGNORECASE), "holocene"),
    (re.compile(r"\bmesolithic\b", re.IGNORECASE), "mesolithic"),
    (re.compile(r"\bneolithic\b", re.IGNORECASE), "neolithic"),
    (re.compile(r"\bbronze\b", re.IGNORECASE), "bronze_age"),
    (re.compile(r"\biron\b", re.IGNORECASE), "iron_age"),
    (re.compile(r"\broman\b", re.IGNORECASE), "roman_period"),
    (re.compile(r"\bviking\b", re.IGNORECASE), "viking_age"),
    (re.compile(r"\bmedieval\b", re.IGNORECASE), "medieval"),
    (
        re.compile(r"\b(?:historic|historical|modern|present)\b", re.IGNORECASE),
        "historic_or_modern",
    ),
)


def require_source_limit_epoch(*, bounded: bool, source_limits: bool) -> None:
    """The source-limit policy includes every bounded-epoch rule."""
    if source_limits and not bounded:
        raise ValueError("source-limit policy requires bounded chronology")


def sead_dendro_is_open_ended(uncertainty_label: object) -> bool:
    """Recognize one-sided source qualifiers without rewriting their labels."""
    return clean_optional_text(uncertainty_label).casefold() in {
        "from",
        "from ca.",
        "to",
        ">",
    }


def sead_dendro_unknown_single_bound(row: Mapping[str, object]) -> bool:
    """Refuse an unrecognized qualifier on a lone source endpoint."""
    label = clean_optional_text(row.get("uncertainty_label")).casefold()
    single = (row.get("age_younger") is None) != (row.get("age_older") is None)
    return (
        single
        and bool(label)
        and label not in {"from", "from ca.", "to", ">", "?", "ca."}
    )


def sead_dendro_uncertainty_reference_reason(row: Mapping[str, object]) -> str | None:
    """Preserve unmarked legacy rows while refusing every explicit unknown status."""
    if "uncertainty_reference_status" not in row:
        return None
    if row["uncertainty_reference_status"] == "source_reference_not_found":
        return "dating_uncertainty_reference_not_found"
    return "invalid_dating_uncertainty_reference_status"


def sead_dating_uncertainty_reason(row: Mapping[str, object]) -> str | None:
    """Keep missing source references and source-described limits distinct."""
    status = row.get("uncertainty_reference_status")
    if status == "source_reference_not_found":
        return "dating_uncertainty_reference_not_found"
    if row.get("dating_uncertainty_id") is not None and (
        status != "source_reference_resolved"
        or not clean_optional_text(row.get("uncertainty_label"))
    ):
        return "dating_uncertainty_reference_unverified"
    if status is not None and status != "source_reference_resolved":
        return "dating_uncertainty_reference_unverified"
    label = clean_optional_text(row.get("uncertainty_label")).casefold()
    if label not in {"", "ca.", "?", "from", "to", "from ca.", ">"}:
        return "dating_uncertainty_label_unrecognized"
    if (row.get("low_value") is None) != (row.get("high_value") is None) and label in {
        "from",
        "to",
        "from ca.",
        ">",
    }:
        return "qualified_one_sided_interval"
    return None


def sead_dating_has_qualified_single_bound(dating_range: Mapping[str, object]) -> bool:
    """Keep an ungoverned qualified bound from becoming a finite point."""
    return (dating_range.get("low_value") is None) != (
        dating_range.get("high_value") is None
    ) and any(
        clean_optional_text(dating_range.get(field))
        for field in ("low_qualifier", "high_qualifier")
    )


def sead_dating_interval(
    dating_range: dict[str, object],
    *,
    age_type: str,
    bounded: bool = False,
    legacy_historical_years: bool = False,
) -> tuple[int, int] | None:
    """Normalize one SEAD dating range into the shared BP interval convention."""
    if bounded and sead_dating_has_qualified_single_bound(dating_range):
        return None
    low_value = parse_optional_int(dating_range.get("low_value"))
    high_value = parse_optional_int(dating_range.get("high_value"))
    if bounded and any(
        dating_range.get(field) is not None and parsed is None
        for field, parsed in (("low_value", low_value), ("high_value", high_value))
    ):
        return None
    if bounded and any(
        sead_year_loses_integer_precision(dating_range.get(field))
        for field in ("low_value", "high_value")
    ):
        return None
    age_type_text = " ".join(age_type.casefold().split())
    if not legacy_historical_years and any(
        sead_invalid_historical_year(dating_range.get(field), age_type=age_type_text)
        for field in ("low_value", "high_value")
    ):
        return None
    if any(
        sead_rounding_hides_negative_bp(dating_range.get(field), age_type=age_type_text)
        for field in ("low_value", "high_value")
    ):
        return None
    if age_type_text in _CALIBRATED_BP_AGE_TYPES:
        return _normalize_optional_interval(low_value, high_value)
    if _is_before_common_era_age_type(age_type_text):
        return _calendar_year_interval_to_bp(
            low_value,
            high_value,
            treat_as_bce=True,
            legacy_historical_years=legacy_historical_years,
        )
    if _is_common_era_age_type(age_type_text):
        return _calendar_year_interval_to_bp(
            low_value,
            high_value,
            treat_as_bce=False,
            legacy_historical_years=legacy_historical_years,
        )
    return None


def merge_sead_intervals(intervals: list[tuple[int, int]]) -> tuple[int, int] | None:
    """Merge canonical SEAD BP intervals into one site span."""
    canonical_intervals = [
        interval for interval in intervals if sead_interval_is_canonical(interval)
    ]
    if not canonical_intervals:
        return None
    return (
        min(start for start, _ in canonical_intervals),
        max(end for _, end in canonical_intervals),
    )


def sead_interval_is_canonical(interval: tuple[int, int]) -> bool:
    """Return whether an interval can enter canonical BP site projections."""
    return 0 <= interval[0] <= interval[1]


def _relative_interval_from_range(
    dating_range: dict[str, object],
    *,
    age_type: str,
    bounded: bool = False,
) -> tuple[int, int] | None:
    text = " ".join(age_type.casefold().split())
    if text not in _CALIBRATED_BP_AGE_TYPES:
        return None
    return sead_dating_interval(dating_range, age_type=age_type, bounded=bounded)


def sead_rounding_hides_negative_bp(value: object, *, age_type: str) -> bool:
    """Detect source years that would lose a negative BP sign by rounding."""
    rounded = parse_optional_int(value)
    if rounded is None or isinstance(value, bool):
        return False
    try:
        exact = Decimal(str(value).strip())
    except InvalidOperation:
        return False
    if not exact.is_finite():
        return False
    age_type_text = " ".join(age_type.casefold().split())
    if age_type_text in _CALIBRATED_BP_AGE_TYPES:
        return rounded == 0 and exact < 0
    if age_type_text in _COMMON_ERA_AGE_TYPES:
        return rounded == BP_REFERENCE_YEAR and exact > BP_REFERENCE_YEAR
    return False


def sead_year_loses_integer_precision(value: object) -> bool:
    """Identify a finite source year changed by the legacy integer conversion."""
    parsed = parse_optional_int(value)
    if parsed is None:
        return False
    try:
        exact = Decimal(str(value).strip())
    except InvalidOperation:
        return False
    return exact.is_finite() and exact != parsed


_RELATIVE_BP_LABEL_PATTERN = re.compile(
    r"^CAL_PERIOD_(?P<older>\d+)[_-](?P<younger>\d+)_BP$",
    re.IGNORECASE,
)
_RELATIVE_CALENDAR_LABEL_PATTERN = re.compile(
    r"^CAL_(?P<start>-?\d+)(?:-(?P<end>-?\d+))?_(?P<era>AD|BC)(?P<open>-)?$",
    re.IGNORECASE,
)
_HISTORICAL_ERA_LABEL_PATTERN = re.compile(
    r"^CAL_(?P<start>[+-]?\d+)(?:-(?P<end>[+-]?\d+))?_(?:AD|BC|CE|BCE)-?$",
    re.IGNORECASE,
)
_HISTORICAL_ERA_LABEL_SUFFIX = re.compile(r"^CAL_.*_(?:AD|BC|CE|BCE).*$", re.IGNORECASE)


def sead_relative_label_has_trailing_marker(label: str) -> bool:
    """Recognize a trailing marker without inferring its precise direction."""
    match = _RELATIVE_CALENDAR_LABEL_PATTERN.fullmatch(label.strip())
    return bool(match and match.group("open"))


def _interval_from_relative_age_label(
    label: str, *, legacy_historical_years: bool = False
) -> tuple[int, int] | None:
    bp_match = _RELATIVE_BP_LABEL_PATTERN.fullmatch(label.strip())
    if bp_match:
        return normalize_bp_interval(
            int(bp_match.group("younger")),
            int(bp_match.group("older")),
        )
    calendar_match = _RELATIVE_CALENDAR_LABEL_PATTERN.fullmatch(label.strip())
    if not calendar_match:
        return None
    if calendar_match.group("open"):
        return None
    era = calendar_match.group("era").upper()
    start_year = int(calendar_match.group("start"))
    end_text = calendar_match.group("end")
    end_year = int(end_text) if end_text is not None else start_year
    if (
        start_year == 0
        or end_year == 0
        or (not legacy_historical_years and (start_year < 0 or end_year < 0))
    ):
        return None
    return normalize_bp_interval(
        _historical_year_to_bp(start_year, era=era, legacy=legacy_historical_years),
        _historical_year_to_bp(end_year, era=era, legacy=legacy_historical_years),
    )


def _historical_year_to_bp(year: int, *, era: str, legacy: bool = False) -> int | None:
    if legacy:
        return (
            _bce_year_to_bp(abs(year))
            if era == "BC" or year < 0
            else _ce_year_to_bp(year)
        )
    if year <= 0:
        return None
    if era == "BC":
        return _bce_year_to_bp(year)
    if era == "AD":
        return _ce_year_to_bp(year)
    return None


def sead_historical_label_is_unsupported(label: str) -> bool:
    """Reject unsupported historical-era encodings without inventing a sign convention."""
    stripped_label = label.strip()
    if _HISTORICAL_ERA_LABEL_SUFFIX.fullmatch(stripped_label):
        calendar_label = _HISTORICAL_ERA_LABEL_PATTERN.fullmatch(stripped_label)
        return (
            calendar_label is None
            or stripped_label.endswith("-")
            or any(
                year.startswith(("+", "-")) or int(year) == 0
                for year in (calendar_label.group("start"), calendar_label.group("end"))
                if year is not None
            )
        )
    return False


def relative_period_source_interval(
    bounds: Mapping[str, object],
    status: str,
    label: str,
    *,
    bounded: bool = False,
    legacy_historical_years: bool = False,
) -> tuple[tuple[int, int] | None, str]:
    """Project only source-supported complete calendar intervals."""
    if bounded and any(
        sead_year_loses_integer_precision(bounds.get(field))
        for field in ("cal_age_younger", "cal_age_older")
    ):
        return None, "unresolved"
    if not legacy_historical_years and sead_historical_label_is_unsupported(label):
        return None, "unresolved"
    if sead_relative_label_has_trailing_marker(label) or status in {
        "radiocarbon_only",
        "mixed_incomplete_calendar",
        "invalid",
        "negative_calendar_precision_loss",
        "calendar_order_conflict",
    }:
        return None, "unresolved"
    if status == "calendar":
        interval = _normalize_optional_interval(
            parse_optional_int(bounds.get("cal_age_younger")),
            parse_optional_int(bounds.get("cal_age_older")),
        )
        if interval is not None:
            return interval, "relative_age_bounds"
    encoded = _interval_from_relative_age_label(
        label, legacy_historical_years=legacy_historical_years
    )
    if encoded is None:
        return None, "unresolved"
    if status == "calendar_partial":
        # An encoded label can independently provide both endpoints only when
        # its corresponding known native endpoint agrees exactly.
        for field, endpoint in (
            ("cal_age_younger", encoded[0]),
            ("cal_age_older", encoded[1]),
        ):
            value = bounds.get(field)
            if value is not None:
                try:
                    if Decimal(str(value)) != Decimal(endpoint):
                        return None, "unresolved"
                except (InvalidOperation, ValueError):
                    return None, "unresolved"
    return encoded, "encoded_relative_age_label"


def _normalize_optional_interval(
    start_value: int | None,
    end_value: int | None,
) -> tuple[int, int] | None:
    if start_value is None and end_value is None:
        return None
    if start_value is None:
        start_value = end_value
    if end_value is None:
        end_value = start_value
    return normalize_bp_interval(start_value, end_value)


def _calendar_year_interval_to_bp(
    start_year: int | None,
    end_year: int | None,
    *,
    treat_as_bce: bool,
    legacy_historical_years: bool = False,
) -> tuple[int, int] | None:
    # A reported invalid year cannot become an absent endpoint and then inherit
    # the other bound under the source point-date convention. BP zero is valid.
    if (
        start_year == 0
        or end_year == 0
        or (
            not legacy_historical_years
            and (
                (start_year is not None and start_year < 0)
                or (end_year is not None and end_year < 0)
            )
        )
    ):
        return None
    if treat_as_bce:
        return _normalize_optional_interval(
            _bce_year_to_bp(start_year),
            _bce_year_to_bp(end_year),
        )
    return _normalize_optional_interval(
        _ce_year_to_bp(start_year),
        _ce_year_to_bp(end_year),
    )


def _ce_year_to_bp(year_ce: int | None) -> int | None:
    if year_ce is None or year_ce == 0:
        return None
    return BP_REFERENCE_YEAR - year_ce


def _bce_year_to_bp(year_bce: int | None) -> int | None:
    if year_bce is None or year_bce == 0:
        return None
    return year_bce + (BP_REFERENCE_YEAR - 1)


def _is_common_era_age_type(age_type_text: str) -> bool:
    return " ".join(age_type_text.split()) in _COMMON_ERA_AGE_TYPES


def _is_before_common_era_age_type(age_type_text: str) -> bool:
    return " ".join(age_type_text.split()) in _BEFORE_COMMON_ERA_AGE_TYPES


def sead_invalid_historical_year(value: object, *, age_type: str) -> bool:
    """Refuse nonpositive numbered historical years before rounding their literal."""
    text = " ".join(age_type.casefold().split())
    if value is None or not (
        _is_common_era_age_type(text) or _is_before_common_era_age_type(text)
    ):
        return False
    if isinstance(value, str) and value.strip().startswith(("+", "-")):
        return True
    try:
        year = Decimal(str(value).strip())
    except InvalidOperation:
        return True
    return not year.is_finite() or year <= 0


def _normalized_period_label(label: str, description: str) -> str:
    """Classify the source period name without promoting descriptive prose."""
    _ = description
    text = label.strip()
    matches = [
        normalized
        for pattern, normalized in _PERIOD_LABEL_PATTERNS
        if pattern.search(text)
    ]
    if len(matches) > 1:
        return "multiple_period_labels_unresolved"
    return matches[0] if matches else "unmapped_period_label"


def _reconciled_period_label(row: Mapping[str, object]) -> str:
    """Recompute compound status without retaining a stale prose-derived conflict."""
    previous = clean_optional_text(row.get("normalized_period_label"))
    original = clean_optional_text(row.get("relative_age_label"))
    description = clean_optional_text(row.get("relative_age_description"))
    current = _normalized_period_label(original, description)
    if "relative_age_label" not in row and not description:
        return previous
    return current


def _normalized_period_labels(rows: list[dict[str, object]]) -> list[str]:
    labels: list[str] = []
    for row in rows:
        label = _reconciled_period_label(row)
        if label and label not in labels:
            labels.append(label)
    return labels


def _uncertainty_labels(
    *row_groups: list[dict[str, object]],
) -> list[str]:
    labels: list[str] = []
    for rows in row_groups:
        for row in rows:
            label = str(row.get("uncertainty_label", "")).strip()
            if label and label not in labels:
                labels.append(label)
    return labels


__all__ = [
    "merge_sead_intervals",
    "sead_dating_interval",
    "sead_dendro_is_open_ended",
    "sead_interval_is_canonical",
]
