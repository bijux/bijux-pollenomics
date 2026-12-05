"""Chronology source identities must not be changed by JSON float decoding."""

import json
import math
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.analysis.propagation.source_chronology.indexing import (
    select_source_chronology,
)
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


def native(token: str, field: str, wrapper: str = "data") -> bytes:
    source = download_row()
    site = nested(source, "site")
    unit = nested(site, "collectionunit")
    model = nested(rows(unit["chronologies"])[0], "chronology")
    sample = rows(nested(unit, "dataset")["samples"])[0]
    age = rows(sample["ages"])[0]
    model["chronologyid"] = 1
    unit["defaultchronology"] = 1
    age["chronologyid"] = 1
    sample["ages"] = [age]
    if field == "age":
        age["chronologyid"] = "UNIQUE_TOKEN"
    elif field == "site_dataset_age":
        site["dataset"] = unit.pop("dataset")
        age["chronologyid"] = "UNIQUE_TOKEN"
    elif field == "model":
        model["chronologyid"] = "UNIQUE_TOKEN"
    elif field == "default":
        unit["defaultchronology"] = "UNIQUE_TOKEN"
    elif field == "site_default":
        site["defaultchronology"] = "UNIQUE_TOKEN"
        unit["defaultchronology"] = None
    elif field == "site_model":
        site["chronologies"] = unit.pop("chronologies")
        model["chronologyid"] = "UNIQUE_TOKEN"
    elif field == "flat_model":
        rows(unit["chronologies"])[0]["chronologyid"] = "UNIQUE_TOKEN"
    elif field == "site_flat_model":
        site["chronologies"] = unit.pop("chronologies")
        rows(site["chronologies"])[0]["chronologyid"] = "UNIQUE_TOKEN"
    elif field == "inactive_site":
        site["defaultchronology"] = "UNIQUE_TOKEN"
    elif field == "unrelated_nested":
        site["metadata"] = {"chronologyid": "UNIQUE_TOKEN"}
    elif field == "unrelated":
        site["unrelated"] = "UNIQUE_TOKEN"
    else:
        raise AssertionError(field)
    payload: dict[str, Any] = source if wrapper == "root" else {wrapper: [source]}
    return json.dumps(payload).replace('"UNIQUE_TOKEN"', token).encode()


@pytest.mark.parametrize(
    "field",
    [
        "age",
        "site_dataset_age",
        "model",
        "default",
        "site_default",
        "site_model",
        "flat_model",
        "site_flat_model",
    ],
)
@pytest.mark.parametrize("wrapper", ["data", "rows", "root"])
@pytest.mark.parametrize(
    "token", ["1.0000000000000001", "1.10000000000000001", "1.5000000000000001", "1e23"]
)
def test_lossy_chronology_identifiers_refuse_in_both_decoders(
    tmp_path: Path, field: str, wrapper: str, token: str
) -> None:
    body = native(token, field, wrapper)
    with pytest.raises(ValueError, match="chronology.*precision"):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError, match="chronology.*precision"):
        json_object(body, tmp_path / "download.json")


@pytest.mark.parametrize(
    "token",
    [
        "1.0",
        "1e0",
        "1.1",
        "1.1000",
        "1.5",
        "1.0000000000000002",
        "0e-999999999999999999999999",
        "null",
        "true",
        "9007199254740993",
    ],
)
def test_identity_preserving_chronology_tokens_keep_existing_values(
    tmp_path: Path, token: str
) -> None:
    body = native(token, "age")
    assert decode_neotoma_json_object(body) == json_object(
        body, tmp_path / "download.json"
    )


@pytest.mark.parametrize(
    "token", ["1e-999999", "1e999999", "NaN", "Infinity", "-Infinity"]
)
def test_nonfinite_or_underflowing_chronology_number_refuses(
    tmp_path: Path, token: str
) -> None:
    body = native(token, "age")
    with pytest.raises(ValueError):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError):
        json_object(body, tmp_path / "download.json")


@pytest.mark.parametrize("field", ["unrelated", "unrelated_nested", "inactive_site"])
def test_unrelated_float_is_not_subject_to_identity_check(
    tmp_path: Path, field: str
) -> None:
    body = native("1.0000000000000001", field)
    assert decode_neotoma_json_object(body) == json_object(
        body, tmp_path / "download.json"
    )


def test_incomplete_site_shaped_metadata_checks_declared_default(
    tmp_path: Path,
) -> None:
    body = b'{"data":[{"site":{"collectionunit":{"defaultchronology":1.0000000000000001}}}]}'
    with pytest.raises(ValueError, match="chronology.*precision"):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError, match="chronology.*precision"):
        json_object(body, tmp_path / "metadata.json")


def test_archive_unrelated_nonfinite_field_keeps_existing_behavior(
    tmp_path: Path,
) -> None:
    payload = json_object(native("NaN", "unrelated"), tmp_path / "download.json")
    assert math.isnan(cast(Any, payload)["data"][0]["site"]["unrelated"])


def test_decoded_age_does_not_gain_a_false_default_identity() -> None:
    with pytest.raises(ValueError, match="chronology.*precision"):
        decode_neotoma_json_object(native("1.0000000000000001", "age"))
    value = decode_neotoma_json_object(native("1.0", "age"))
    claim = snapshot(value["data"])["age_claims"][0]
    assert claim["is_default_chronology"] is True
    assert (
        select_source_chronology([claim]).selection_posture == "selected_source_default"
    )
    value = decode_neotoma_json_object(native("1.0000000000000002", "age"))
    claim = snapshot(value["data"])["age_claims"][0]
    assert claim["is_default_chronology"] is False
    assert (
        select_source_chronology([claim]).selection_posture != "selected_source_default"
    )
