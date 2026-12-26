"""Outer-only source datasets receive the same numeric custody checks."""

import pytest

from bijux_pollenomics.collection.sources.neotoma.client import (
    decode_neotoma_json_object,
)


def source(sample_id: str, count: str, age: str = "100") -> bytes:
    return (
        '{"data":[{"site":{"siteid":1,"collectionunit":{"collectionunitid":2},'
        '"dataset":{"datasetid":201,"samples":[{"sampleid":'
        + sample_id
        + ',"ages":[{"age":'
        + age
        + '}],"datum":[{"units":"NISP","value":'
        + count
        + "}] }]}}}]}"
    ).encode()


def test_outer_only_valid_native_numbers_are_accepted():
    assert decode_neotoma_json_object(source("5", "6"))["data"]


@pytest.mark.parametrize("sample_id", ["1e-400", "9007199254740993.0"])
def test_outer_only_lossy_sample_identity_is_refused(sample_id):
    with pytest.raises(ValueError, match="precision|underflow"):
        decode_neotoma_json_object(source(sample_id, "6"))


def test_outer_only_lossy_count_is_refused():
    with pytest.raises(ValueError, match="count token loses precision"):
        decode_neotoma_json_object(source("5", "1.00000000000000001"))


def test_outer_only_lossy_chronology_age_is_refused():
    with pytest.raises(ValueError, match="precision|underflow"):
        decode_neotoma_json_object(source("5", "6", "1e-400"))
