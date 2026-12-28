"""Flat site counts must not be silently truncated before publication."""

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma import collection
from bijux_pollenomics.collection.sources.neotoma.context_points.projection import (
    normalize_neotoma_rows,
)
from bijux_pollenomics.collection.sources.neotoma.review import (
    build_neotoma_temporal_review,
)
from tests.unit.collection.sources.neotoma.workflow.test_flat_site_identity_precision import (
    _capture_outputs,
)


def _source(root: Path, field: str | None, token: str = "0") -> None:
    row: dict[str, object] = {
        "siteid": 10,
        "sitename": "synthetic site",
        "geopolitical": ["Sweden"],
        "geography": '{"type":"Point","coordinates":[13.6,55.9]}',
        "collectionunits": [
            {"collectionunitid": 20, "datasets": [{"datasetid": 1}, {"datasetid": 2}]}
        ],
    }
    if field is not None:
        row[field] = "COUNT_TOKEN"
    path = root / "neotoma/raw/neotoma_pollen_sites.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({"rows": [row], "metadata": {"sample_count": "OPAQUE"}})
        .replace('"COUNT_TOKEN"', token)
        .replace('"OPAQUE"', "1.0000000000000001"),
        encoding="utf-8",
    )


def _capture_review(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    reviews: list[dict[str, object]] = []
    monkeypatch.setattr(
        collection,
        "write_neotoma_review_outputs",
        lambda _root, *, rows, records: reviews.append(
            build_neotoma_temporal_review(rows, records)
        ),
    )
    return reviews


@pytest.mark.parametrize(
    "field", ["dataset_count", "sample_count", "chronology_count", "taxon_count"]
)
@pytest.mark.parametrize(
    "token",
    [
        "1.9",
        "1.0000000000000001",
        "1e-999",
        "9007199254740993.0",
        "1e23",
        "NaN",
        "Infinity",
    ],
)
def test_lossy_raw_count_refused_before_map_or_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, token: str
) -> None:
    data = tmp_path / "data"
    _source(data, field, token)
    records = _capture_outputs(monkeypatch)
    reviews = _capture_review(monkeypatch)
    with pytest.raises(ValueError, match="count"):
        collection.materialize_neotoma_repository_surfaces(
            data,
            legacy_snapshot_sha256=hashlib.sha256(
                (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
            ).hexdigest(),
        )
    assert records == []
    assert reviews == []


@pytest.mark.parametrize("token", ["2", "2.0", '"2"'])
def test_exact_legacy_count_reaches_map_and_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, token: str
) -> None:
    data = tmp_path / "data"
    _source(data, "dataset_count", token)
    records = _capture_outputs(monkeypatch)
    reviews = _capture_review(monkeypatch)
    collection.materialize_neotoma_repository_surfaces(
        data,
        legacy_snapshot_sha256=hashlib.sha256(
            (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
        ).hexdigest(),
    )
    assert records[0].record_count == 2
    review_rows = reviews[0]["rows"]
    assert isinstance(review_rows, list)
    assert review_rows[0]["dataset_count"] == 2


def test_absent_dataset_count_is_unavailable_in_review_but_map_retains_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _source(data, None)
    records = _capture_outputs(monkeypatch)
    reviews = _capture_review(monkeypatch)
    collection.materialize_neotoma_repository_surfaces(
        data,
        legacy_snapshot_sha256=hashlib.sha256(
            (data / "neotoma/raw/neotoma_pollen_sites.json").read_bytes()
        ).hexdigest(),
    )
    assert records[0].record_count == 2
    review_rows = reviews[0]["rows"]
    assert isinstance(review_rows, list)
    assert review_rows[0]["dataset_count"] is None
    assert reviews[0]["schema_version"] == "neotoma-temporal-review.v6"


@pytest.mark.parametrize(
    "field", ["dataset_count", "sample_count", "chronology_count", "taxon_count"]
)
def test_direct_map_and_review_refuse_fractional_object_count(field: str) -> None:
    row: dict[str, object] = {"siteid": 10, field: 1.9}
    with pytest.raises(ValueError, match="count"):
        normalize_neotoma_rows([row], (4, 54, 35, 72), {}, country_decisions={})
    with pytest.raises(ValueError, match="count"):
        build_neotoma_temporal_review([row], [])


def test_already_decoded_integral_float_keeps_existing_semantics() -> None:
    # Source spelling cannot be recovered from an already-decoded Python object.
    review = build_neotoma_temporal_review([{"siteid": 10, "sample_count": 1e23}], [])
    rows = review["rows"]
    assert isinstance(rows, list)
    assert rows[0]["sample_count"] == int(1e23)
