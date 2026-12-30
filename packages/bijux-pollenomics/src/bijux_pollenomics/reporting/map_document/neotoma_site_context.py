"""Reconcile a retained Neotoma site layer with its current display owner."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from pathlib import Path
from typing import cast

from bijux_pollenomics.core.geospatial.geojson import JsonObject
from bijux_pollenomics.reporting.context.points import build_external_point_layer


def reconcile_neotoma_site_popups(
    point_layers: Sequence[JsonObject],
    compact_geojson: JsonObject,
    *,
    source_path: Path,
    boundary_digest_transition: tuple[str, str] | None = None,
) -> list[JsonObject]:
    """Replace site display rows only after matching the complete source population.

    The compact layer is supplied by its caller; this function does not
    authenticate acquisition, chronology, or source rights.
    """
    if boundary_digest_transition is not None and (
        len(boundary_digest_transition) != 2
        or any(
            not isinstance(digest, str)
            or len(digest) != 71
            or not digest.startswith("sha256:")
            or any(char not in "0123456789abcdef" for char in digest[7:])
            for digest in boundary_digest_transition
        )
    ):
        raise ValueError("Boundary transition requires two SHA-256 identities")
    layers = deepcopy(list(point_layers))
    matches = [layer for layer in layers if layer.get("key") == "neotoma-pollen"]
    if len(matches) != 1:
        raise ValueError("Expected exactly one retained Neotoma site layer")
    old_layer = cast(dict[str, object], matches[0])
    new_layer = build_external_point_layer(
        dict(compact_geojson), source_path=source_path
    )
    if new_layer.get("key") != "neotoma-pollen":
        raise ValueError("Current compact layer is not Neotoma pollen")

    def index(layer: Mapping[str, object]) -> dict[str, dict[str, object]]:
        features = layer.get("features")
        if not isinstance(features, list):
            raise ValueError("Neotoma site features are missing")
        indexed: dict[str, dict[str, object]] = {}
        for value in features:
            if not isinstance(value, dict):
                raise ValueError("Neotoma site feature is invalid")
            identity = value.get("evidence_row_id")
            if not isinstance(identity, str) or not identity or identity in indexed:
                raise ValueError("Neotoma site identity is missing or duplicated")
            indexed[identity] = value
        return indexed

    old, new = index(old_layer), index(new_layer)
    if not old or old.keys() != new.keys():
        raise ValueError("Retained and current Neotoma site populations differ")
    for identity, original in old.items():
        candidate = new[identity]
        if original.get("record_id") != f"neotoma:site:{identity}":
            raise ValueError("Retained Neotoma site record identity differs")
        if "source_record" in original and original["source_record"] != candidate.get(
            "source_record"
        ):
            raise ValueError("Retained Neotoma source record differs")
        ignored = {"popup_rows", "record_id", "source_record"}
        original_fields = {k: v for k, v in original.items() if k not in ignored}
        candidate_fields = {k: v for k, v in candidate.items() if k not in ignored}
        if original_fields != candidate_fields:
            raise ValueError("Neotoma non-popup site fields differ")
        original["popup_rows"] = _reconcile_rows(
            original.get("popup_rows"),
            candidate.get("popup_rows"),
            boundary_digest_transition=boundary_digest_transition,
        )
    return layers


def _reconcile_rows(
    retained: object,
    current: object,
    *,
    boundary_digest_transition: tuple[str, str] | None,
) -> list[dict[str, str]]:
    def indexed(value: object) -> dict[str, str]:
        if not isinstance(value, list):
            raise ValueError("Neotoma popup rows are invalid")
        result: dict[str, str] = {}
        for row in value:
            if not isinstance(row, dict) or set(row) != {"label", "value"}:
                raise ValueError("Neotoma popup rows are invalid")
            label, text = row["label"], row["value"]
            if (
                not isinstance(label, str)
                or not isinstance(text, str)
                or label in result
            ):
                raise ValueError("Neotoma popup labels must be unique strings")
            result[label] = text
        return result

    before, after = indexed(retained), indexed(current)

    def age(label: str) -> bool:
        return label == "Age coverage" or label.startswith(
            ("Age coverage (", "Age coverage reconciliation (")
        )

    for label in before.keys() | after.keys():
        if age(label) or before.get(label) == after.get(label):
            continue
        if label == "Boundary digest" and boundary_digest_transition == (
            before.get(label),
            after.get(label),
        ):
            continue
        raise ValueError(f"Neotoma non-age popup differs: {label}")

    # The retained country decision remains bound to its original boundary;
    # a replay against a different boundary does not replace that evidence.
    rows = [
        {"label": label, "value": after[label] if age(label) else text}
        for label, text in before.items()
        if not age(label) or label in after
    ]
    rows.extend(
        {"label": label, "value": text}
        for label, text in after.items()
        if age(label) and label not in before
    )
    return rows
