"""Preserve source wording for curated chronology conversions."""

# Exact article wording and transcribed Table S1 cell; BP values are derived.
_PALMYRA_CALENDAR_WORDING = {
    "ku605068-ku605080:ku605068": "100 BCE – 300 CE",
    "ku605068-ku605080:ku605069": "100 BCE – 300 CE",
    "ku605068-ku605080:ku605070": "100 BCE – 300 CE",
    "srp073444:samn04631877": "100 BCE- 300 CE",
    "srp073444:samn04631967": "100 BCE- 300 CE",
}


def published_wording(
    sample_id: str, normalized: str, start_bp: int | None, end_bp: int | None
) -> str:
    """Select curated source wording; this does not authenticate source files."""
    calendar = _PALMYRA_CALENDAR_WORDING.get(sample_id)
    if calendar is None:
        return normalized
    if normalized != "1650-2049 BP" or (start_bp, end_bp) != (1650, 2049):
        raise ValueError("Palmyra converted interval does not match its curated source")
    return calendar
