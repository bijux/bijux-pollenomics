"""Native dataset identities must survive decoding before relational projection."""

from pathlib import Path
from typing import cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.client import (
    decode_neotoma_json_object,
)
from bijux_pollenomics.collection.sources.neotoma.production.validation import (
    json_object,
)
from bijux_pollenomics.collection.sources.neotoma.relational import (
    build_neotoma_relational_snapshot,
)


def _body(token: str, wrapper: str = "data") -> bytes:
    row = (
        '{"site":{"siteid":1,"collectionunit":{"collectionunitid":2,'
        '"dataset":{"datasetid":' + token + ',"samples":[]}}}}'
    )
    return (row if wrapper == "root" else '{"' + wrapper + '":[' + row + "]}").encode()


@pytest.mark.parametrize("wrapper", ["data", "rows", "root"])
@pytest.mark.parametrize("token", ["1.0000000000000001", "9007199254740993.0", "1e23"])
def test_lossy_native_dataset_id_is_refused_by_both_intakes(
    tmp_path: Path, wrapper: str, token: str
) -> None:
    content = _body(token, wrapper)
    with pytest.raises(ValueError, match="dataset.*precision"):
        decode_neotoma_json_object(content)
    with pytest.raises(ValueError, match="dataset.*precision"):
        json_object(content, tmp_path / "part.json")


@pytest.mark.parametrize(
    "token",
    [
        "1.0",
        "1e0",
        "1.5",
        "1.0000000000000002",
        "-0.0",
        "9007199254740992.0",
        "9007199254740993",
        '"1"',
        "null",
        "true",
    ],
)
def test_existing_dataset_id_semantics_remain_unchanged(
    tmp_path: Path, token: str
) -> None:
    content = _body(token)
    assert decode_neotoma_json_object(content) == json_object(
        content, tmp_path / "part.json"
    )


@pytest.mark.parametrize("token", ["1e-999", "1e999", "NaN", "Infinity", "-Infinity"])
def test_nonfinite_or_underflowing_dataset_token_is_refused(
    tmp_path: Path, token: str
) -> None:
    content = _body(token)
    with pytest.raises(ValueError):
        decode_neotoma_json_object(content)
    with pytest.raises(ValueError):
        json_object(content, tmp_path / "part.json")


def test_exact_dataset_id_reaches_relational_owner(tmp_path: Path) -> None:
    content = _body("1e0")
    for decoded in (
        decode_neotoma_json_object(content),
        json_object(content, tmp_path / "part.json"),
    ):
        row = cast(list[dict[str, object]], decoded["data"])[0]
        result = build_neotoma_relational_snapshot(
            [row], source_snapshot_id="fixture", build_id="fixture"
        )
        datasets = cast(list[dict[str, object]], result["datasets"])
        assert datasets[0]["dataset_id"] == "neotoma:dataset:1"


def test_unrelated_dataset_metadata_is_not_promoted_as_an_id(tmp_path: Path) -> None:
    content = b'{"data":[{"site":{"metadata":{"datasetid":1.0000000000000001}}}]}'
    assert decode_neotoma_json_object(content) == json_object(
        content, tmp_path / "part.json"
    )
