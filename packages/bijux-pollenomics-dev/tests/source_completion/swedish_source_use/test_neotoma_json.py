"""Exact source views preserve native types and reject invalid JSON numbers."""

from decimal import Decimal

import pytest

from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    decode_neotoma_source,
    native_json_text,
)


def test_exact_numbers_keep_native_ids_missingness_and_original_bytes() -> None:
    raw = b'{"id":10,"depth":10.0,"fine":0.100000000000000000001,"null":null}'
    before = bytes(raw)
    value = decode_neotoma_source(raw)
    assert type(value["id"]) is int
    assert value["depth"] == Decimal("10.0")
    assert value["depth"].as_tuple().exponent == -1
    assert value["fine"] == Decimal("0.100000000000000000001")
    assert "missing" not in value and value["null"] is None
    assert raw == before


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_nonfinite_constants_are_rejected_at_every_depth(constant: str) -> None:
    with pytest.raises(ValueError, match="non-finite"):
        decode_neotoma_source('{"rows":[{"depth":' + constant + "}]}")


def test_duplicate_members_and_nonobject_roots_are_not_normalized() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        decode_neotoma_source('{"id":1,"id":2}')
    with pytest.raises(ValueError, match="object"):
        decode_neotoma_source("[]")


def test_support_serialization_keeps_exact_numeric_values_not_strings() -> None:
    value = {
        "depth": Decimal("10.0"),
        "fine": Decimal("0.100000000000000000001"),
        "fields": [None, True, 2, {"reported": False}],
    }
    encoded = native_json_text(value)
    assert '"depth": 10.0' in encoded
    assert '"fine": 0.100000000000000000001' in encoded
    assert decode_neotoma_source(encoded) == value


@pytest.mark.parametrize(
    "value", [float("nan"), float("inf"), Decimal("NaN"), Decimal("Infinity")]
)
def test_support_serialization_refuses_nonfinite_values(value: object) -> None:
    with pytest.raises(ValueError):
        native_json_text({"nested": [value]})


def test_support_serialization_does_not_coerce_native_member_names() -> None:
    with pytest.raises(ValueError, match="text member"):
        native_json_text({1: "unqualified identity"})
