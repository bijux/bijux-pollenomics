"""RAÄ fieldwork density consumes the admitted source snapshot."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork.evidence_richness.inputs import (
    _load_sweden_density_cells,
)
from bijux_pollenomics.analysis.fieldwork.evidence_richness.service import context
from tests.support.repository import REPOSITORY_ROOT


def _collection(count: object = 3) -> dict[str, object]:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[13, 56], [14, 56], [14, 57], [13, 57], [13, 56]]],
                },
                "properties": {"count": count},
            }
        ],
    }


def _bytes(value: object) -> bytes:
    return json.dumps(value).encode()


@pytest.mark.parametrize(
    "case", ["boolean", "nan", "triangle", "third_axis", "missing_count", "duplicate"]
)
def test_density_loader_refuses_bad_source_without_fabricating_zero(
    tmp_path: Path, case: str
) -> None:
    data = _collection()
    feature = data["features"][0]
    if case == "boolean":
        feature["geometry"]["coordinates"][0][1][0] = True
    elif case == "nan":
        feature["geometry"]["coordinates"][0][1][0] = float("nan")
    elif case == "triangle":
        feature["geometry"]["coordinates"] = [[[13, 56], [14, 56], [13, 57], [13, 56]]]
    elif case == "third_axis":
        feature["geometry"]["coordinates"][0][1].append(0)
    elif case == "missing_count":
        del feature["properties"]["count"]
    else:
        data["features"].append(feature)
    path = tmp_path / "density.geojson"
    path.write_bytes(_bytes(data))
    with pytest.raises(ValueError):
        _load_sweden_density_cells(path)
    path.write_bytes(_bytes(_collection(0)))
    assert _load_sweden_density_cells(path)[0].count == 0


def _decision(admitted: bool) -> SimpleNamespace:
    return SimpleNamespace(
        admitted=admitted,
        reason_codes=() if admitted else ("refused",),
        archived_feature_count=1,
        heritage_site_count=1,
        density_site_count=3,
        density_feature_count=1,
        reviewer_id="fixture",
    )


def test_service_uses_admitted_bytes_and_never_reopened_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "raa/normalized/sweden_archaeology_density.geojson"
    source.parent.mkdir(parents=True)
    source.write_bytes(_bytes(_collection(999)))
    snapshot = SimpleNamespace(
        decision=_decision(True), density_bytes=_bytes(_collection(3))
    )
    monkeypatch.setattr(context, "capture_raa_authority_snapshot", lambda _: snapshot)
    monkeypatch.setattr(
        context, "_build_context_temporal_coverage_summary", lambda *a, **k: {}
    )
    result = context._load_report_context(
        context_root=tmp_path, human_localities=(), animal_localities=()
    )
    assert result.raa_cells[0].count == 3
    assert result.raa_authority["admitted"] is True
    snapshot.decision = _decision(False)
    result = context._load_report_context(
        context_root=tmp_path, human_localities=(), animal_localities=()
    )
    assert result.raa_cells == () and result.raa_authority["admitted"] is False
    snapshot.decision = _decision(True)
    snapshot.density_bytes = None
    with pytest.raises(ValueError, match="missing source bytes"):
        context._load_report_context(
            context_root=tmp_path, human_localities=(), animal_localities=()
        )


def test_retained_density_reader_preserves_all_source_cells() -> None:
    path = REPOSITORY_ROOT / "data/raa/normalized/sweden_archaeology_density.geojson"
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "acac7a952dc31be8b988ecb35386c877628e2580fae427f32281310635489d20"
    )
    rows = _load_sweden_density_cells(path)
    assert len(rows) == 106
    assert sum(row.count for row in rows) == sum(
        feature["properties"]["count"]
        for feature in json.loads(path.read_bytes())["features"]
    )
