"""Select the native dataset path without masking malformed present metadata."""

from collections.abc import Mapping


def native_dataset(site: Mapping[str, object]) -> Mapping[str, object] | None:
    """Use the inner dataset if present, or the documented outer-only shape."""
    unit = site.get("collectionunit")
    if not isinstance(unit, Mapping):
        return None
    value = unit.get("dataset") if "dataset" in unit else site.get("dataset")
    return value if isinstance(value, Mapping) else None
