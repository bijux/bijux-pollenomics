"""Native sample identities must not collapse during numeric decoding."""

import copy
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.client import (
    decode_neotoma_json_object,
)
from bijux_pollenomics.collection.sources.neotoma.production.validation import (
    json_object,
)
from tests.support.neotoma import download_row
from tests.support.neotoma.relational_shapes import nested, rows
from tests.unit.collection.sources.neotoma.relational.test_parent_refusals import (
    snapshot,
)


def sample_body(token: str, wrapper: str = "data") -> bytes:
    source = download_row()
    dataset = nested(source, "site", "collectionunit", "dataset")
    sample = rows(dataset["samples"])[0]
    sample["sampleid"] = 1.0
    other = copy.deepcopy(sample)
    other["sampleid"] = "UNIQUE_SAMPLE_TOKEN"
    dataset["samples"] = [sample, other]
    payload: dict[str, Any] = source if wrapper == "root" else {wrapper: [source]}
    return json.dumps(payload).replace('"UNIQUE_SAMPLE_TOKEN"', token).encode()


def decoders(tmp_path: Path) -> tuple[Any, Any]:
    return decode_neotoma_json_object, lambda body: json_object(
        body, tmp_path / "part.json"
    )


@pytest.mark.parametrize("wrapper", ["data", "rows", "root"])
@pytest.mark.parametrize(
    "token",
    ["1.0000000000000001", "1.10000000000000001", "1e-999999", "1e-325", "1e23"],
)
def test_lossy_sample_id_refused_by_both_intakes(
    tmp_path: Path, wrapper: str, token: str
) -> None:
    for decoder in decoders(tmp_path):
        with pytest.raises(ValueError):
            decoder(sample_body(token, wrapper))


def test_distinct_samples_keep_all_descendants(tmp_path: Path) -> None:
    for decoder in decoders(tmp_path):
        with pytest.raises(ValueError, match="sample.*precision"):
            decoder(sample_body("1.0000000000000001"))
        out = snapshot(
            cast(
                list[dict[str, object]],
                decoder(sample_body("1.0000000000000002"))["data"],
            )
        )
        assert len(out["samples"]) == 2
        assert len(out["age_claims"]) == 4
        assert len(out["observations"]) == 4
        assert out["conflicts"] == []


@pytest.mark.parametrize(
    "token",
    [
        "1.0",
        "1e0",
        "1.1000",
        "1.5",
        "5e-324",
        "100000000000000000000000",
        "1.0000000000000002",
        "-0.0",
        "0e-999999999999999999999999",
        "null",
        "true",
        '"1"',
    ],
)
def test_identity_equivalent_or_existing_refusal_values_remain_accepted(
    tmp_path: Path, token: str
) -> None:
    body = sample_body(token)
    assert decode_neotoma_json_object(body) == json_object(body, tmp_path / "part.json")


def test_unrelated_metadata_and_site_fallback_remain_unchanged(tmp_path: Path) -> None:
    body = b'{"data":[{"site":{"metadata":{"sampleid":1.0000000000000001},"dataset":{"samples":[{"sampleid":1.0000000000000001}]}}}]}'
    assert decode_neotoma_json_object(body) == json_object(body, tmp_path / "part.json")


def test_equivalent_sample_id_spellings_preserve_existing_projection(
    tmp_path: Path,
) -> None:
    for decoder in decoders(tmp_path):
        result = snapshot(
            cast(list[dict[str, object]], decoder(sample_body("1e0"))["data"])
        )
        assert len(result["samples"]) == 1
        assert len(result["age_claims"]) == 2
        assert len(result["observations"]) == 2
        assert result["conflicts"] == []


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity"])
def test_archive_refuses_nonfinite_sample_id(tmp_path: Path, token: str) -> None:
    with pytest.raises(ValueError, match="sample.*precision"):
        json_object(sample_body(token), tmp_path / "part.json")
