"""Preserve source wording for curated chronology conversions."""

# Exact article wording and transcribed Table S1 cell; BP values are derived.
_PALMYRA_CALENDAR_WORDING = {
    "ku605068-ku605080:ku605068": "100 BCE – 300 CE",
    "ku605068-ku605080:ku605069": "100 BCE – 300 CE",
    "ku605068-ku605080:ku605070": "100 BCE – 300 CE",
    "srp073444:samn04631877": "100 BCE- 300 CE",
    "srp073444:samn04631967": "100 BCE- 300 CE",
}


def published_wording(sample_id: str, normalized: str) -> str:
    """Select curated source wording; this does not authenticate source files."""
    return _PALMYRA_CALENDAR_WORDING.get(sample_id, normalized)
