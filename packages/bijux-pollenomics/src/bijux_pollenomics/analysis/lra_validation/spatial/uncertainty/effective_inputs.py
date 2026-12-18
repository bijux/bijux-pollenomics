"""Compare represented spatial inputs without assigning upstream causes."""

from __future__ import annotations

from typing import Any

from ...contracts import canonical_json, manifest_sha256
from .contracts import JointSpatialDraw


def effective_input_observations(draws: tuple[JointSpatialDraw, ...]) -> dict[str, Any]:
    """Bind each comparison to its available atom and exact represented values.

    These comparisons do not authenticate source products or attribute a
    difference to counts, chronology, geometry or another scientific cause.
    Refused atoms have no represented numerical values and are not compared.
    """
    components: dict[str, list[tuple[str, object]]] = {
        "training_compositions": [],
        "training_coordinates": [],
        "regional_deposition": [],
        "local_kernels": [],
        "terrestrial_fractions": [],
        "ppe": [],
    }
    for draw in draws:
        values = {
            "training_compositions": draw.compositions,
            "training_coordinates": tuple(
                (name, point.as_dict()) for name, point in draw.coordinates
            ),
            "regional_deposition": draw.forward.regional_deposition,
            "local_kernels": draw.forward.local_k,
            "terrestrial_fractions": draw.forward.terrestrial_fraction,
            "ppe": draw.forward.ppe,
        }
        for name, value in values.items():
            components[name].append((draw.draw_id, value))
    result = {}
    for name, entries in components.items():
        encoded = [canonical_json(value) for _, value in entries]
        result[name] = {
            "comparison": (
                "not_assessed_no_available_atoms"
                if not entries
                else "observed_variation_among_available_atoms"
                if any(value != encoded[0] for value in encoded[1:])
                else "no_observed_variation_among_available_atoms"
            ),
            "per_draw": [
                {"draw_id": draw_id, "represented_value_sha256": manifest_sha256(value)}
                for draw_id, value in entries
            ],
        }
    return result
