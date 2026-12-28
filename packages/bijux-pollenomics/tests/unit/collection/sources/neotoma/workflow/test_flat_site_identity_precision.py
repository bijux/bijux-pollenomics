"""Flat site inventory identities retain their source decimal value."""

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.contracts.models import ContextPointRecord
from bijux_pollenomics.collection.sources.neotoma import collection


def _raw(
    data_root: Path, token: str, *, extra: dict[str, object] | None = None
) -> Path:
    target = data_root / "neotoma/raw/neotoma_pollen_sites.json"
    target.parent.mkdir(parents=True)
    site: dict[str, object] = {
        "siteid": 1.0,
        "sitename": "synthetic site",
        "geopolitical": ["Sweden"],
        "geography": '{"type":"Point","coordinates":[13.6,55.9]}',
        "collectionunits": [],
    }
    other = dict(site, siteid="UNIQUE_TOKEN")
    payload = {"rows": [site, other], "metadata": extra or {}}
    target.write_text(
        json.dumps(payload).replace('"UNIQUE_TOKEN"', token), encoding="utf-8"
    )
    return target


def _boundaries() -> dict[str, object]:
    return {
        "Sweden": {
            "features": [
                {
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[10, 55], [25, 55], [25, 70], [10, 70], [10, 55]]
                        ],
                    }
                }
            ]
        }
    }


def _capture_outputs(monkeypatch: pytest.MonkeyPatch) -> list[ContextPointRecord]:
    records: list[ContextPointRecord] = []
    monkeypatch.setattr(
        collection, "load_repository_country_boundaries", lambda *_: _boundaries()
    )
    monkeypatch.setattr(
        collection,
        "write_context_points_csv",
        lambda _path, values: records.extend(values),
    )
    monkeypatch.setattr(collection, "write_context_points_geojson", lambda *_: None)
    monkeypatch.setattr(
        collection, "write_neotoma_review_outputs", lambda *_args, **_kwargs: None
    )
    return records


def test_lossy_flat_identity_refuses_before_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _raw(data, "1.0000000000000001")
    records = _capture_outputs(monkeypatch)
    with pytest.raises(ValueError, match="site.*precision"):
        collection.materialize_neotoma_repository_surfaces(
            data,
            legacy_snapshot_sha256=hashlib.sha256(
                (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
            ).hexdigest(),
        )
    assert records == []


def test_distinct_flat_ids_survive_actual_materializer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _raw(data, "1.0000000000000002")
    records = _capture_outputs(monkeypatch)
    report = collection.materialize_neotoma_repository_surfaces(
        data,
        legacy_snapshot_sha256=hashlib.sha256(
            (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
        ).hexdigest(),
    )
    assert report.point_count == 2
    assert [row.record_id for row in records] == [
        "1.0",
        "1.0000000000000002",
    ]


@pytest.mark.parametrize(
    "token",
    [
        "1.0",
        "1e0",
        "1.1",
        "1.1000",
        "5e-324",
        "1e23",
        "0e-9999999999999999999999",
        "true",
        '"1"',
    ],
)
def test_accepted_flat_values_and_unrelated_metadata_are_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, token: str
) -> None:
    data = tmp_path / "data"
    _raw(data, token, extra={"siteid": 1.0000000000000001})
    _capture_outputs(monkeypatch)
    collection.materialize_neotoma_repository_surfaces(
        data,
        legacy_snapshot_sha256=hashlib.sha256(
            (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
        ).hexdigest(),
    )


@pytest.mark.parametrize(
    "token", ["1e-325", "9007199254740993.0", "NaN", "Infinity", "-Infinity"]
)
def test_lossy_or_nonfinite_flat_id_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, token: str
) -> None:
    data = tmp_path / "data"
    _raw(data, token)
    records = _capture_outputs(monkeypatch)
    with pytest.raises(ValueError, match="site.*precision"):
        collection.materialize_neotoma_repository_surfaces(
            data,
            legacy_snapshot_sha256=hashlib.sha256(
                (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
            ).hexdigest(),
        )
    assert records == []


def test_null_site_identity_keeps_existing_attribution_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _raw(data, "null")
    _capture_outputs(monkeypatch)
    with pytest.raises(ValueError, match="country attribution requires siteid"):
        collection.materialize_neotoma_repository_surfaces(
            data,
            legacy_snapshot_sha256=hashlib.sha256(
                (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
            ).hexdigest(),
        )
