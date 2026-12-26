"""Bind projected sample support and model to scoped native source fields."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id

from .authorized_claims import same_native_value


def reconcile_authorized_support(
    selected: Mapping[str, Any],
    samples: Sequence[Mapping[str, Any]],
    model: Mapping[str, Any] | None,
) -> None:
    """Refuse mismatched depth, owner or model fields before calculation.

    The selected fields must come directly from the current source-use
    transaction. This comparison does not itself grant a use or select a model.
    """
    site, unit, dataset = (
        selected.get(key) for key in ("site_id", "collection_unit_id", "dataset_id")
    )
    if any(type(value) is not int or value <= 0 for value in (site, unit, dataset)):
        raise ValueError("Authorized native owners are invalid")
    owner = {
        "site_id": f"neotoma:site:{site}",
        "collection_unit_id": f"neotoma:collection-unit:{unit}",
        "dataset_id": f"neotoma:dataset:{dataset}",
    }
    support = selected.get("sample_support")
    if not isinstance(support, dict) or not support:
        raise ValueError("Authorized sample support is unavailable")
    for key in support:
        try:
            number = positive_native_id(key, allow_decimal_text=True)
        except (TypeError, ValueError) as error:
            raise ValueError("Authorized sample support key is invalid") from error
        if not isinstance(key, str) or str(number) != key:
            raise ValueError("Authorized sample support key is invalid")
    expected = {f"neotoma:sample:{key}" for key in support}
    seen: set[str] = set()
    for sample in samples:
        sid = sample.get("sample_id")
        payload = sample.get("source_payload")
        if (
            not isinstance(sid, str)
            or sid not in expected
            or sid in seen
            or any(sample.get(key) != value for key, value in owner.items())
            or not isinstance(payload, dict)
        ):
            raise ValueError("Projected sample identity or owner differs")
        seen.add(sid)
        fields = support[sid.removeprefix("neotoma:sample:")]
        if not isinstance(fields, dict) or set(fields) != {
            "depth",
            "thickness",
            "analysisunitid",
        }:
            raise ValueError("Authorized sample support fields are invalid")
        for field, source_name in (
            ("depth", "source_depth"),
            ("thickness", "source_thickness"),
            ("analysisunitid", "source_analysis_unit_id"),
        ):
            native = fields[field]
            if (
                not isinstance(native, dict)
                or set(native) != {"present", "value"}
                or type(native["present"]) is not bool
                or native["present"] != (field in payload)
                or (not native["present"] and native["value"] is not None)
                or not same_native_value(native["value"], payload.get(field))
                or not same_native_value(native["value"], sample.get(source_name))
            ):
                raise ValueError("Projected sample support differs from native fields")
    if seen != expected:
        raise ValueError("Projected sample roster differs from authorized support")

    if model is None:
        return

    chronologies = selected.get("chronologies")
    native_model = model.get("source_payload")
    if (
        not isinstance(chronologies, dict)
        or chronologies.get("present") is not True
        or not isinstance(chronologies.get("value"), list)
        or not isinstance(native_model, dict)
        or type(native_model.get("chronologyid")) is not int
        or native_model["chronologyid"] <= 0
        or model.get("site_id") != owner["site_id"]
        or model.get("collection_unit_id") != owner["collection_unit_id"]
        or model.get("chronology_id")
        != f"neotoma:chronology:{unit}:{native_model['chronologyid']}"
    ):
        raise ValueError("Authorized model identity is invalid")
    wrapped = chronologies["value"]
    if any(
        not isinstance(row, dict) or not isinstance(row.get("chronology"), dict)
        for row in wrapped
    ):
        raise ValueError("Authorized chronology wrapper is invalid")
    native_rows = [row["chronology"] for row in wrapped]
    if any(
        row.get("chronologyid") is not None
        and (type(row["chronologyid"]) is not int or row["chronologyid"] <= 0)
        for row in native_rows
    ):
        raise ValueError("Authorized chronology identity is invalid")
    matching = [
        {key: value for key, value in row.items() if key != "chroncontrols"}
        for row in native_rows
        if type(row.get("chronologyid")) is int
        and row["chronologyid"] == native_model["chronologyid"]
    ]
    if not matching or any(
        not same_native_value(row, native_model) for row in matching
    ):
        raise ValueError("Projected model differs from authorized native models")
