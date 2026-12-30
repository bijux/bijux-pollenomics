from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.context.points import build_external_point_layer
from bijux_pollenomics.reporting.map_document.neotoma_site_context import (
    reconcile_neotoma_site_popups,
)


def _compact() -> dict[str, object]:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [13.4, 55.9]},
                "properties": {
                    "source": "Neotoma",
                    "layer_key": "neotoma-pollen",
                    "layer_label": "Neotoma pollen sites",
                    "country": "Sweden",
                    "record_id": "12",
                    "name": "Example site",
                    "category": "Pollen",
                    "popup_rows": [{"label": "Age coverage", "value": "0 to 9660"}],
                },
            }
        ],
    }


def _retained(compact: dict[str, object]) -> list[dict[str, object]]:
    layer = build_external_point_layer(compact)
    feature = layer["features"][0]
    feature["record_id"] = "neotoma:site:12"
    feature["popup_rows"] = [{"label": "Age coverage", "value": "9660"}]
    return [layer, {"key": "other", "features": [{"record_id": "untouched"}]}]


def test_reconciles_popup_without_mutating_other_input() -> None:
    compact = _compact()
    original = _retained(compact)
    before = deepcopy(original)
    result = reconcile_neotoma_site_popups(
        original, compact, source_path=Path("sites.geojson")
    )
    assert result[0]["features"][0]["popup_rows"] == [
        {"label": "Age coverage", "value": "0 to 9660"}
    ]
    assert result[1] == before[1]
    assert original == before


def test_refuses_stale_embedded_source_record() -> None:
    compact = _compact()
    original = _retained(compact)
    original[0]["features"][0]["source_record"] = {
        "record_id": "12",
        "popup_rows": [{"label": "Age coverage", "value": "9660"}],
    }
    with pytest.raises(ValueError, match="source record differs"):
        reconcile_neotoma_site_popups(
            original, compact, source_path=Path("sites.geojson")
        )


def test_preserves_retained_boundary_evidence_with_explicit_transition() -> None:
    compact = _compact()
    previous = "sha256:" + "1" * 64
    current = "sha256:" + "2" * 64
    compact["features"][0]["properties"]["popup_rows"].append(
        {"label": "Boundary digest", "value": current}
    )
    original = _retained(compact)
    original[0]["features"][0]["popup_rows"].append(
        {"label": "Boundary digest", "value": previous}
    )
    with pytest.raises(ValueError, match="Boundary digest"):
        reconcile_neotoma_site_popups(original, compact, source_path=Path("sites"))
    result = reconcile_neotoma_site_popups(
        original,
        compact,
        source_path=Path("sites"),
        boundary_digest_transition=(previous, current),
    )
    assert result[0]["features"][0]["popup_rows"] == [
        {"label": "Age coverage", "value": "0 to 9660"},
        {"label": "Boundary digest", "value": previous},
    ]
    with pytest.raises(ValueError, match="SHA-256"):
        reconcile_neotoma_site_popups(
            original,
            compact,
            source_path=Path("sites"),
            boundary_digest_transition=("retained", "current"),
        )


def test_refuses_unrelated_popup_changes_and_duplicate_labels() -> None:
    compact = _compact()
    original = _retained(compact)
    original[0]["features"][0]["popup_rows"].append(
        {"label": "Country", "value": "Sweden"}
    )
    compact["features"][0]["properties"]["popup_rows"].append(
        {"label": "Country", "value": "Norway"}
    )
    with pytest.raises(ValueError, match="Country"):
        reconcile_neotoma_site_popups(original, compact, source_path=Path("sites"))
    compact["features"][0]["properties"]["popup_rows"].append(
        {"label": "Country", "value": "Sweden"}
    )
    with pytest.raises(ValueError, match="unique"):
        reconcile_neotoma_site_popups(original, compact, source_path=Path("sites"))


@pytest.mark.parametrize("damage", ["missing", "duplicate", "coordinates", "record"])
def test_refuses_identity_or_non_popup_drift(damage: str) -> None:
    compact = _compact()
    original = _retained(compact)
    if damage == "missing":
        compact["features"][0]["properties"]["record_id"] = "13"
    elif damage == "duplicate":
        compact["features"].append(deepcopy(compact["features"][0]))
    elif damage == "coordinates":
        compact["features"][0]["geometry"]["coordinates"][0] = 14.4
    else:
        original[0]["features"][0]["record_id"] = "neotoma:site:99"
    with pytest.raises(ValueError):
        reconcile_neotoma_site_popups(
            original, compact, source_path=Path("sites.geojson")
        )
