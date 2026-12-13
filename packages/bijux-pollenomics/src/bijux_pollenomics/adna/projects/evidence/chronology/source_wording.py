"""Preserve source wording for curated chronology conversions."""

# The article and supplement use calendar years; the BP text is derived.
_PALMYRA_CALENDAR_WORDING = {
    "ku605068-ku605080:ku605068": "100 BCE-300 CE",
    "ku605068-ku605080:ku605069": "100 BCE-300 CE",
    "ku605068-ku605080:ku605070": "100 BCE-300 CE",
    "srp073444:samn04631877": "100 BCE- 300 CE",
    "srp073444:samn04631967": "100 BCE- 300 CE",
}


def published_wording(sample_id: str, normalized: str, excerpt: str) -> str:
    calendar = _PALMYRA_CALENDAR_WORDING.get(sample_id)
    if calendar is None:
        return normalized
    if calendar not in excerpt:
        raise ValueError("Palmyra source wording changed")
    return calendar
