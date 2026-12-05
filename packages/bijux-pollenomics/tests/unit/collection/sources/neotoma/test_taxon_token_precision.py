"""Native taxon identities retain their source decimal value."""

import copy
import json
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.sources.neotoma.client import (
    decode_neotoma_json_object,
)
from bijux_pollenomics.collection.sources.neotoma.materialization import (
    materialize_neotoma_relational_snapshot,
)
from bijux_pollenomics.collection.sources.neotoma.production.validation import (
    json_object,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory.source_projection import (
    build_neotoma_dataset_from_download,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory.summaries import (
    count_neotoma_dataset_taxa,
)
from bijux_pollenomics.collection.sources.neotoma.taxon_precision import (
    check_native_taxon_tokens,
)
from bijux_pollenomics.evidence.sources.neotoma import (
    validate_neotoma_relational_materialization,
)
from tests.support.neotoma import download_row
from tests.support.neotoma.relational_shapes import nested, rows
from tests.unit.collection.sources.neotoma.relational.test_parent_refusals import (
    snapshot,
)


def native(token: str, wrapper: str = "data") -> bytes:
    source = download_row()
    sample = rows(nested(source, "site", "collectionunit", "dataset")["samples"])[0]
    rows(sample["datum"])[0]["taxonid"] = "UNIQUE_TOKEN"
    payload: dict[str, Any] = source if wrapper == "root" else {wrapper: [source]}
    return json.dumps(payload).replace('"UNIQUE_TOKEN"', token).encode()


@pytest.mark.parametrize("wrapper", ["data", "rows", "root"])
@pytest.mark.parametrize(
    "token", ["1947.00000000000001", "1.10000000000000001", "1e-999999"]
)
def test_lossy_taxon_identity_refused_by_both_decoders(
    tmp_path: Path, wrapper: str, token: str
) -> None:
    body = native(token, wrapper)
    with pytest.raises(ValueError):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError, match="taxon.*precision"):
        json_object(body, tmp_path / "download.json")


@pytest.mark.parametrize(
    "token",
    [
        "1947.0",
        "1947e0",
        "1.1",
        "1.1000",
        "1.5",
        "1.0000000000000002",
        "0e-999999999999999999999999",
        "null",
        "true",
        '"1947"',
    ],
)
def test_preserved_taxon_identity_retains_projection(
    tmp_path: Path, token: str
) -> None:
    body = native(token)
    result = decode_neotoma_json_object(body)
    assert result == json_object(body, tmp_path / "download.json")
    assert len(snapshot(result["data"])["observations"]) == 2


def test_distinct_source_taxa_do_not_silently_merge(tmp_path: Path) -> None:
    source = download_row()
    sample = rows(nested(source, "site", "collectionunit", "dataset")["samples"])[0]
    first = rows(sample["datum"])[0]
    first["taxonid"] = "FIRST_TOKEN"
    second = copy.deepcopy(first)
    second["taxonid"] = "SECOND_TOKEN"
    second["value"] = 17
    sample["datum"] = [first, second]
    template = json.dumps({"data": [source]}).replace('"FIRST_TOKEN"', "1947.0")

    def decode_archive(body: bytes) -> dict[str, object]:
        return json_object(body, tmp_path / "download.json")

    for index, decoder in enumerate((decode_neotoma_json_object, decode_archive)):
        collapsed = template.replace('"SECOND_TOKEN"', "1947.00000000000001").encode()
        with pytest.raises(ValueError, match="taxon.*precision"):
            decoder(collapsed)
        distinct = template.replace('"SECOND_TOKEN"', "1947.0000000000002").encode()
        result = snapshot(cast(list[dict[str, object]], decoder(distinct)["data"]))
        assert len(result["variables"]) == 2
        assert len({row["variable_id"] for row in result["observations"]}) == 2
        output = tmp_path / f"materialization-{index}"
        materialize_neotoma_relational_snapshot(output, result, rows_per_part=1)
        validate_neotoma_relational_materialization(output)


def test_unrelated_taxon_named_metadata_is_not_refused(tmp_path: Path) -> None:
    body = b'{"data":[{"site":{"metadata":{"taxonid":1.0000000000000001}}}]}'
    assert decode_neotoma_json_object(body) == json_object(
        body, tmp_path / "download.json"
    )


@pytest.mark.parametrize("fallback_active", [True, False])
def test_site_dataset_fallback_float_is_not_promoted(
    tmp_path: Path, fallback_active: bool
) -> None:
    source = download_row()
    site = nested(source, "site")
    unit = nested(site, "collectionunit")
    site["dataset"] = copy.deepcopy(unit["dataset"])
    fallback = cast(dict[str, object], site["dataset"])
    sample = rows(fallback["samples"])[0]
    rows(sample["datum"])[0]["taxonid"] = "UNIQUE_TOKEN"
    if fallback_active:
        del unit["dataset"]
    body = (
        json.dumps({"data": [source]})
        .replace('"UNIQUE_TOKEN"', "1947.00000000000001")
        .encode()
    )
    decoded = decode_neotoma_json_object(body)
    assert decoded == json_object(body, tmp_path / "download.json")
    decoded_site = nested(rows(decoded["data"])[0], "site")
    dataset = build_neotoma_dataset_from_download(decoded_site)
    assert dataset is not None
    if fallback_active:
        assert count_neotoma_dataset_taxa(dataset) is None
        assert snapshot(rows(decoded["data"]))["observations"] == []
    else:
        assert count_neotoma_dataset_taxa(dataset) == 2


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity", "1e999999"])
def test_nonfinite_taxon_identity_refused(tmp_path: Path, token: str) -> None:
    body = native(token)
    with pytest.raises(ValueError):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError, match="taxon.*precision"):
        json_object(body, tmp_path / "download.json")


def test_no_token_reparse_when_taxon_ids_are_not_floats() -> None:
    body = native("1947")
    parsed = json.loads(body)
    with patch(
        "bijux_pollenomics.collection.sources.neotoma.taxon_precision.json.loads",
        side_effect=AssertionError("unexpected reparse"),
    ):
        check_native_taxon_tokens(body, parsed)
