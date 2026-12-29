"""Native site and collection-unit identities retain their decimal value."""

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.client import (
    decode_neotoma_json_object,
)
from bijux_pollenomics.collection.sources.neotoma.collection import (
    validate_neotoma_download_coverage,
)
from bijux_pollenomics.collection.sources.neotoma.production import (
    load_validated_neotoma_raw_archive,
)
from bijux_pollenomics.collection.sources.neotoma.production.validation import (
    json_object,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory.merging import (
    merge_neotoma_site_rows,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory.source_projection import (
    build_neotoma_site_row_from_download,
)
from tests.support.neotoma import download_row
from tests.support.neotoma.relational_shapes import nested, rows
from tests.unit.collection.sources.neotoma.relational.test_parent_refusals import (
    snapshot,
)
from tests.unit.collection.sources.neotoma.test_neotoma_production import _raw_archive


def body(token: str, level: str, wrapper: str = "data") -> bytes:
    first = download_row()
    second = copy.deepcopy(first)
    for index, record in enumerate((first, second)):
        site = nested(record, "site")
        unit = nested(site, "collectionunit")
        dataset = nested(unit, "dataset")
        dataset["datasetid"] = 201 + index
        nested(site, "dataset")["datasetid"] = 201 + index
        rows(dataset["samples"])[0]["sampleid"] = 9202 + index
        site["siteid"] = 20
        unit["collectionunitid"] = 301 + index
        target, key = (
            (site, "siteid") if level == "site" else (unit, "collectionunitid")
        )
        target[key] = 1.0 if index == 0 else "UNIQUE_TOKEN"
    if wrapper == "root":
        # The root form is a single download row.
        payload: dict[str, Any] = second
    else:
        payload = {wrapper: [first, second]}
    return json.dumps(payload).replace('"UNIQUE_TOKEN"', token).encode()


def decoders(tmp_path: Path) -> tuple[Any, Any]:
    return decode_neotoma_json_object, lambda raw: json_object(
        raw, tmp_path / "part.json"
    )


@pytest.mark.parametrize("level", ["site", "unit"])
@pytest.mark.parametrize("wrapper", ["data", "rows", "root"])
@pytest.mark.parametrize(
    "token", ["1.0000000000000001", "1.10000000000000001", "1e-325", "1e23"]
)
def test_changed_source_identity_refuses_at_both_raw_intakes(
    tmp_path: Path, level: str, wrapper: str, token: str
) -> None:
    for decoder in decoders(tmp_path):
        with pytest.raises(ValueError):
            decoder(body(token, level, wrapper))


@pytest.mark.parametrize("level", ["site", "unit"])
def test_coverage_and_projection_preserve_distinct_parent_rows(
    tmp_path: Path, level: str
) -> None:
    for decoder in decoders(tmp_path):
        with pytest.raises(ValueError, match="identity.*precision"):
            decoder(body("1.0000000000000001", level))
        rows_ = cast(
            list[dict[str, object]], decoder(body("1.0000000000000002", level))["data"]
        )
        validate_neotoma_download_coverage([201, 202], rows_)
        result = snapshot(rows_)
        assert len(result["sites" if level == "site" else "collection_units"]) == 2
        assert len(result["datasets"]) == 2
        assert len(result["samples"]) == 2
        assert result["conflicts"] == []


@pytest.mark.parametrize("level", ["site", "unit"])
@pytest.mark.parametrize(
    "token",
    [
        "1.0",
        "1e0",
        "1.1000",
        "1.5",
        "5e-324",
        "100000000000000000000000",
        "-0.0",
        "0e-999999999999999999999999",
        "null",
        "true",
        '"1"',
    ],
)
def test_preserved_id_forms_keep_existing_decode(
    tmp_path: Path, level: str, token: str
) -> None:
    raw = body(token, level)
    assert decode_neotoma_json_object(raw) == json_object(raw, tmp_path / "part.json")


def test_unrelated_metadata_is_not_guarded(tmp_path: Path) -> None:
    raw = b'{"data":[{"site":{"metadata":{"siteid":1.0000000000000001},"collectionunit":{"dataset":{"datasetid":1.0}}}}]}'
    assert decode_neotoma_json_object(raw) == json_object(raw, tmp_path / "part.json")


def test_flat_site_is_outside_nested_download_guard(tmp_path: Path) -> None:
    raw = b'{"data":[{"siteid":1.0000000000000001}]}'
    assert decode_neotoma_json_object(raw) == json_object(raw, tmp_path / "part.json")


@pytest.mark.parametrize("level", ["site", "unit"])
def test_site_inventory_strictly_rejects_float_parent_ids(level: str) -> None:
    records = cast(list[dict[str, object]], json.loads(body("1.0", level))["data"])
    with pytest.raises(ValueError, match="identity"):
        build_neotoma_site_row_from_download(records[0])


def _archive_with_parent_ids(root: Path, level: str, token: str) -> None:
    _raw_archive(root)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    records = json.loads(body('"PARENT_TOKEN"', level))["data"]
    for index, record in enumerate(records):
        site = nested(record, "site")
        nested(site, "dataset")["datasetid"] = index + 1
        nested(site, "collectionunit", "dataset")["datasetid"] = index + 1
        part = root / f"part-{index + 1:03}.json"
        payload = json.loads(part.read_bytes())
        payload["rows"] = [record]
        content = json.dumps(payload).replace('"PARENT_TOKEN"', token).encode()
        part.write_bytes(content)
        manifest["parts"][index]["sha256"] = hashlib.sha256(content).hexdigest()
    manifest_path.write_text(json.dumps(manifest))


@pytest.mark.parametrize("level", ["site", "unit"])
def test_full_archive_refuses_lossy_parent_ids_before_projection(
    tmp_path: Path, level: str
) -> None:
    bad = tmp_path / "bad"
    _archive_with_parent_ids(bad, level, "1.0000000000000001")
    with pytest.raises(ValueError, match="identity.*precision"):
        load_validated_neotoma_raw_archive(bad)
    good = tmp_path / "good"
    _archive_with_parent_ids(good, level, "1.0000000000000002")
    records, _ = load_validated_neotoma_raw_archive(good)
    result = snapshot(records[:2])
    assert len(result["sites" if level == "site" else "collection_units"]) == 2
    assert result["conflicts"] == []


@pytest.mark.parametrize("level", ["site", "unit"])
def test_equivalent_parent_spellings_keep_existing_projection(
    tmp_path: Path, level: str
) -> None:
    for decoder in decoders(tmp_path):
        records = cast(list[dict[str, object]], decoder(body("1e0", level))["data"])
        validate_neotoma_download_coverage([201, 202], records)
        result = snapshot(records)
        assert len(result["sites" if level == "site" else "collection_units"]) == 1
        assert len(result["datasets"]) == 2
        assert result["conflicts"] == []


@pytest.mark.parametrize("level", ["site", "unit"])
@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity"])
def test_archive_refuses_nonfinite_identity(
    tmp_path: Path, level: str, token: str
) -> None:
    with pytest.raises(ValueError, match="identity.*precision"):
        json_object(body(token, level), tmp_path / "part.json")


def _inventory_site(identity: object, unit: int, name: str = "Lake") -> dict[str, Any]:
    return {
        "siteid": identity,
        "sitename": name,
        "geopolitical": None,
        "collectionunits": [
            {"collectionunitid": unit, "datasets": [{"datasetid": unit + 100}]}
        ],
    }


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "",
        " ",
        True,
        False,
        0,
        -1,
        1.0,
        float("nan"),
        float("inf"),
        "1.0",
        "-1",
        "١",
    ],
)
def test_invalid_site_identity_refuses_without_losing_source(bad: object) -> None:
    rows = [_inventory_site(bad, 11), _inventory_site(bad, 22)]
    before = copy.deepcopy(rows)
    with pytest.raises(ValueError, match="site row 0 has invalid site identity"):
        merge_neotoma_site_rows(rows)
    assert rows == before
    assert [row["collectionunits"][0]["collectionunitid"] for row in rows] == [11, 22]


def test_invalid_site_owners_refuse_even_when_names_conflict() -> None:
    with pytest.raises(ValueError, match="invalid site identity"):
        merge_neotoma_site_rows(
            [_inventory_site(None, 11, "First"), _inventory_site(None, 22, "Second")]
        )


def test_text_and_integer_representations_share_a_native_identity() -> None:
    rows = [_inventory_site(" 0012 ", 11), _inventory_site(12, 22)]
    expected = [
        {
            "siteid": 12,
            "sitename": "Lake",
            "geopolitical": None,
            "collectionunits": [
                {"collectionunitid": 11, "datasets": [{"datasetid": 111}]},
                {"collectionunitid": 22, "datasets": [{"datasetid": 122}]},
            ],
        }
    ]
    assert merge_neotoma_site_rows(rows) == expected
    assert merge_neotoma_site_rows(reversed(rows)) == expected


def test_valid_sites_sort_numerically_and_unassigned_geography_survives() -> None:
    result = merge_neotoma_site_rows(
        [_inventory_site("20", 22), _inventory_site(3, 11)]
    )
    assert [row["siteid"] for row in result] == [3, 20]
    assert all(row["geopolitical"] is None for row in result)


def test_conflicting_names_for_valid_shared_owner_refuse() -> None:
    with pytest.raises(ValueError, match="conflicting"):
        merge_neotoma_site_rows(
            [_inventory_site(12, 11, "First"), _inventory_site("12", 22, "Second")]
        )


def test_late_missing_identity_does_not_mutate_valid_predecessor() -> None:
    rows = [_inventory_site(12, 11), _inventory_site(None, 22)]
    before = copy.deepcopy(rows)
    with pytest.raises(ValueError, match="site row 1 has invalid site identity"):
        merge_neotoma_site_rows(rows)
    assert rows == before
