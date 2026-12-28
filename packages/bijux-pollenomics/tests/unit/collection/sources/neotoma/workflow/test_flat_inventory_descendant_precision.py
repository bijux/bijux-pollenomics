"""Flat inventory identity tokens must survive the map materializer."""

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma import collection
from tests.unit.collection.sources.neotoma.workflow.test_flat_site_identity_precision import (
    _capture_outputs,
)


def _raw(data: Path, first: str, second: str, field: str) -> None:
    dataset = {"datasetid": "SECOND"} if field == "datasetid" else {"datasetid": 12}
    units: list[dict[str, object]] = [
        {"collectionunitid": 20, "datasets": [{"datasetid": 1.0}, dataset]}
    ]
    if field == "collectionunitid":
        units.append({"collectionunitid": "SECOND", "datasets": []})
    site = {
        "siteid": 10,
        "sitename": "synthetic site",
        "geopolitical": ["Sweden"],
        "geography": '{"type":"Point","coordinates":[13.6,55.9]}',
        "collectionunits": units,
        "metadata": {"datasetid": "OPAQUE"},
    }
    if field == "datasetid":
        units[0]["datasets"] = [{"datasetid": "FIRST"}, dataset]
    else:
        units[0]["collectionunitid"] = "FIRST"
    content = (
        json.dumps({"rows": [site]})
        .replace('"FIRST"', first)
        .replace('"SECOND"', second)
        .replace('"OPAQUE"', "1.0000000000000001")
    )
    target = data / "neotoma/raw/neotoma_pollen_sites.json"
    target.parent.mkdir(parents=True)
    target.write_text(content, encoding="utf-8")


@pytest.mark.parametrize("field", ["collectionunitid", "datasetid"])
@pytest.mark.parametrize(
    "second",
    ["1.0000000000000001", "9007199254740993.0", "1e-999", "NaN", "Infinity"],
)
def test_lossy_descendant_identity_refused_before_map_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, second: str
) -> None:
    data = tmp_path / "data"
    _raw(data, "1.0", second, field)
    records = _capture_outputs(monkeypatch)
    with pytest.raises(ValueError, match="precision"):
        collection.materialize_neotoma_repository_surfaces(
            data,
            legacy_snapshot_sha256=hashlib.sha256(
                (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
            ).hexdigest(),
        )
    assert records == []


@pytest.mark.parametrize("field", ["collectionunitid", "datasetid"])
@pytest.mark.parametrize(
    "token", ["1e23", "9007199254740992.0", "9007199254740993", '"alpha"', "null"]
)
def test_existing_descendant_forms_and_opaque_metadata_remain_accepted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, token: str
) -> None:
    data = tmp_path / "data"
    _raw(data, "1.0", token, field)
    records = _capture_outputs(monkeypatch)
    report = collection.materialize_neotoma_repository_surfaces(
        data,
        legacy_snapshot_sha256=hashlib.sha256(
            (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
        ).hexdigest(),
    )
    assert report.point_count == 1
    assert len(records) == 1


def test_distinct_exact_datasets_reach_map_consumer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _raw(data, "1.0", "1.0000000000000002", "datasetid")
    records = _capture_outputs(monkeypatch)
    collection.materialize_neotoma_repository_surfaces(
        data,
        legacy_snapshot_sha256=hashlib.sha256(
            (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
        ).hexdigest(),
    )
    assert len(records) == 1
    assert records[0].record_count == 2
    assert ("Datasets", "2") in records[0].popup_rows


def test_distinct_exact_units_reach_map_consumer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _raw(data, "1.0", "1.0000000000000002", "collectionunitid")
    records = _capture_outputs(monkeypatch)
    collection.materialize_neotoma_repository_surfaces(
        data,
        legacy_snapshot_sha256=hashlib.sha256(
            (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
        ).hexdigest(),
    )
    assert len(records) == 1
    assert ("Collection units", "2") in records[0].popup_rows
