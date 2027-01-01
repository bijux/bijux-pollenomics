"""Native sample depths must not change when JSON numbers are decoded."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma.client import (
    decode_neotoma_json_object,
)
from bijux_pollenomics.collection.sources.neotoma.production.validation import (
    json_object,
)
from tests.support.neotoma import download_row
from tests.support.neotoma.relational_shapes import nested, rows


def _body(token: str, wrapper: str) -> bytes:
    source = download_row()
    sample = rows(nested(source, "site", "collectionunit", "dataset")["samples"])[0]
    sample["depth"] = "DEPTH_TOKEN"
    payload = source if wrapper == "root" else {wrapper: [source]}
    return json.dumps(payload).replace('"DEPTH_TOKEN"', token).encode()


@pytest.mark.parametrize("wrapper", ["data", "rows", "root"])
@pytest.mark.parametrize("token", ["1.00000000000000001", "1.00000000000000002"])
def test_lossy_depth_is_refused_at_both_source_intakes(
    tmp_path: Path, wrapper: str, token: str
) -> None:
    body = _body(token, wrapper)
    for decode in (
        decode_neotoma_json_object,
        lambda value: json_object(value, tmp_path / "source.json"),
    ):
        with pytest.raises(ValueError, match="depth.*precision"):
            decode(body)


@pytest.mark.parametrize(
    "token", ["1", "1.0", "1.25", "1e-2", '"1.00000000000000001"', "null"]
)
def test_supported_depth_values_remain_accepted(tmp_path: Path, token: str) -> None:
    body = _body(token, "data")
    assert decode_neotoma_json_object(body) == json_object(
        body, tmp_path / "source.json"
    )
