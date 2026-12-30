"""Reconcile identifiable SEAD sites and chronology in a publication scope."""

from collections import Counter
from collections.abc import Iterable, Mapping

from ...constants import _NORDIC_COUNTRY_CODES, CountryCoverageError
from ...decoding import _country_code, _features, _object, _required_text, _rows


def _native_id(value: object) -> str:
    if not isinstance(value, str) or not (
        value.isascii() and value.isdecimal() and value[0] != "0"
    ):
        raise CountryCoverageError("SEAD public site requires a canonical native ID")
    return value


def sead_site_roster(document: Mapping[str, object]) -> dict[str, tuple[str, str]]:
    """Index one feature per native SEAD site ID with its UUID and country."""
    if document.get("type") != "FeatureCollection":
        raise CountryCoverageError("SEAD sites must be a FeatureCollection")
    sites: dict[str, tuple[str, str]] = {}
    uuids: set[str] = set()
    for feature in _features(document, "SEAD site publication"):
        props = _object(feature.get("properties"), "SEAD site properties")
        site_id = _native_id(props.get("record_id"))
        uuid = _required_text(props, "site_uuid")
        country = _country_code(props.get("country"))
        if site_id in sites or uuid in uuids:
            raise CountryCoverageError(f"SEAD publication duplicates site {site_id}")
        if props.get("source") != "SEAD" or country not in _NORDIC_COUNTRY_CODES:
            raise CountryCoverageError(
                f"SEAD publication has unassigned site {site_id}"
            )
        sites[site_id] = (uuid, country)
        uuids.add(uuid)
    return sites


def sead_site_difference(
    expected: Mapping[str, tuple[str, str]],
    actual: Mapping[str, tuple[str, str]],
    *,
    subset: bool,
) -> str | None:
    """Describe unexpected owners and mismatches, requiring full membership if asked."""
    missing = set() if subset else expected.keys() - actual.keys()
    extra = actual.keys() - expected.keys()
    changed = {
        key for key in expected.keys() & actual.keys() if expected[key] != actual[key]
    }
    if missing or extra or changed:
        return (
            f"missing={len(missing)} {sorted(missing)[:8]}, "
            f"extra={len(extra)} {sorted(extra)[:8]}, "
            f"UUID or country mismatches={len(changed)} {sorted(changed)[:8]}"
        )
    return None


def sead_publication_counts(
    document: Mapping[str, object],
    decisions: Iterable[Mapping[str, object]],
    claims: Mapping[str, object],
) -> tuple[Counter[str], Counter[str]]:
    """Count the admitted publication subset and only its site-owned age claims."""
    admitted = {
        str(row["site_id"]): (
            _required_text(row, "site_uuid"),
            _required_text(row, "governed_country_code"),
        )
        for row in decisions
        if row.get("governed_country_code") in _NORDIC_COUNTRY_CODES
    }
    published = sead_site_roster(document)
    difference = sead_site_difference(admitted, published, subset=True)
    if difference is not None:
        raise CountryCoverageError(
            f"SEAD publication site ownership differs: {difference}"
        )

    count_by_country: Counter[str] = Counter()
    for claim in _rows(claims, "SEAD chronology claims", key="claims"):
        site_id = _native_id(claim.get("source_site_id"))
        identity = (
            _required_text(claim, "site_uuid"),
            _required_text(claim, "country_code"),
        )
        if admitted.get(site_id) != identity:
            raise CountryCoverageError(
                f"SEAD chronology has a different owner for site {site_id}"
            )
        if site_id in published:
            count_by_country[identity[1]] += 1
    return Counter(country for _, country in published.values()), count_by_country
