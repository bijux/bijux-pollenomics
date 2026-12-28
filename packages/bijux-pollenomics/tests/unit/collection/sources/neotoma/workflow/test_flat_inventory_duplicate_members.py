"""The flat inventory materializer refuses ambiguous object members."""

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma import collection
from tests.unit.collection.sources.neotoma.workflow.test_flat_site_identity_precision import (
    _capture_outputs,
)


def _write(data_root: Path, payload: str) -> None:
    path = data_root / "neotoma/raw/neotoma_pollen_sites.json"
    path.parent.mkdir(parents=True)
    path.write_text(payload, encoding="utf-8")


def _site() -> str:
    return json.dumps(
        {
            "siteid": 7,
            "sitename": "synthetic",
            "geopolitical": ["Sweden"],
            "geography": '{"type":"Point","coordinates":[13.6,55.9]}',
            "collectionunits": [],
        }
    )


@pytest.mark.parametrize(
    "pair",
    [
        '"siteid": 7, "siteid": 8',
        '"siteid": 8, "siteid": 7',
        '"siteid": 1.0000000000000001, "siteid": 1.0',
        '"siteid": 7, "site\\u0069d": 8',
    ],
)
def test_duplicate_site_ids_refuse_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pair: str
) -> None:
    data = tmp_path / "data"
    _write(data, '{"rows": [' + _site().replace('"siteid": 7', pair) + "]}")
    captured = _capture_outputs(monkeypatch)
    with pytest.raises(ValueError, match="duplicate member"):
        collection.materialize_neotoma_repository_surfaces(
            data,
            legacy_snapshot_sha256=hashlib.sha256(
                (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
            ).hexdigest(),
        )
    assert captured == []
    assert not (data / "neotoma/normalized").exists()


@pytest.mark.parametrize("kind", ["rows", "metadata"])
def test_duplicate_members_anywhere_in_flat_document_refuse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    data = tmp_path / "data"
    raw = (
        ('{"rows": [], "rows": [' + _site() + "]}")
        if kind == "rows"
        else ('{"metadata": {"label": 1, "label": 2}, "rows": [' + _site() + "]}")
    )
    _write(data, raw)
    _capture_outputs(monkeypatch)
    with pytest.raises(ValueError, match="duplicate member"):
        collection.materialize_neotoma_repository_surfaces(
            data,
            legacy_snapshot_sha256=hashlib.sha256(
                (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
            ).hexdigest(),
        )


def test_unique_object_with_unrelated_nan_retains_existing_behavior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _write(data, '{"metadata": {"unknown": NaN}, "rows": [' + _site() + "]}")
    records = _capture_outputs(monkeypatch)
    report = collection.materialize_neotoma_repository_surfaces(
        data,
        legacy_snapshot_sha256=hashlib.sha256(
            (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
        ).hexdigest(),
    )
    assert report.point_count == 1
    assert [row.record_id for row in records] == ["7"]


def test_same_key_in_distinct_objects_remains_accepted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _write(
        data,
        '{"rows": ['
        + _site()
        + ", "
        + _site().replace('"siteid": 7', '"siteid": 8')
        + "]}",
    )
    records = _capture_outputs(monkeypatch)
    report = collection.materialize_neotoma_repository_surfaces(
        data,
        legacy_snapshot_sha256=hashlib.sha256(
            (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
        ).hexdigest(),
    )
    assert report.point_count == 2
    assert [row.record_id for row in records] == ["7", "8"]
