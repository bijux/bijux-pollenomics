"""Native model age bounds cannot acquire a false ordering through decoding."""

import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.chronology.quality import (
    assess_neotoma_chronology_quality,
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


def native(
    younger: str, older: str, position: str = "unit", wrapper: str = "data"
) -> bytes:
    source = download_row()
    site = nested(source, "site")
    unit = nested(site, "collectionunit")
    model = nested(rows(unit["chronologies"])[0], "chronology", "chronology")
    model["agerange"] = {
        "ageboundyounger": "YOUNGER_TOKEN",
        "ageboundolder": "OLDER_TOKEN",
    }
    sample = rows(nested(unit, "dataset")["samples"])[0]
    age = rows(sample["ages"])[0]
    age.update(age=1, ageyounger=1, ageolder=1)
    sample["ages"] = [age]
    if position == "site":
        site["chronologies"] = unit.pop("chronologies")
    elif position == "inactive_site":
        site["chronologies"] = unit["chronologies"]
        unit["chronologies"] = []
    elif position == "unrelated":
        model["agerange"] = {"ageboundyounger": 0, "ageboundolder": 10}
        site["metadata"] = {
            "ageboundyounger": "YOUNGER_TOKEN",
            "ageboundolder": "OLDER_TOKEN",
        }
    elif position != "unit":
        raise AssertionError(position)
    payload = source if wrapper == "root" else {wrapper: [source]}
    return (
        json.dumps(payload)
        .replace('"YOUNGER_TOKEN"', younger)
        .replace('"OLDER_TOKEN"', older)
        .encode()
    )


def status(payload: dict[str, Any]) -> str:
    result = snapshot(payload["data"])
    quality = assess_neotoma_chronology_quality(
        **{
            key: result[key]
            for key in (
                "samples",
                "age_claims",
                "chronologies",
                "chronology_controls",
                "conflicts",
            )
        }
    )
    return str(quality["profiles"][0]["reliable_age_bounds_status"])


@pytest.mark.parametrize("position", ["unit", "site"])
@pytest.mark.parametrize("wrapper", ["data", "rows", "root"])
@pytest.mark.parametrize(
    "younger,older",
    [
        ("1.0000000000000001", "1.0"),
        ("1.0", "0.99999999999999999"),
        ("9007199254740992.9", "9007199254740992"),
    ],
)
def test_collapsed_reversed_bounds_refuse_before_quality_projection(
    tmp_path: Path, position: str, wrapper: str, younger: str, older: str
) -> None:
    body = native(younger, older, position, wrapper)
    with pytest.raises(ValueError, match="age.bound.*precision"):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError, match="age.bound.*precision"):
        json_object(body, tmp_path / "download.json")


def test_existing_representable_reversal_reaches_quality_refusal(
    tmp_path: Path,
) -> None:
    body = native("1.0000000000000002", "1.0")
    parsed = decode_neotoma_json_object(body)
    assert parsed == json_object(body, tmp_path / "download.json")
    assert status(parsed) == "unavailable_reversed_reliable_age_bounds"


def test_genuinely_equal_bounds_remain_source_declared(tmp_path: Path) -> None:
    body = native("1.0", "1e0")
    parsed = decode_neotoma_json_object(body)
    assert parsed == json_object(body, tmp_path / "download.json")
    assert status(parsed) == "source_declared_reliable_age_bounds"


@pytest.mark.parametrize(
    "younger,older",
    [("1.0", "1.0000000000000001"), ("0.99999999999999999", "1.0")],
)
def test_distinct_source_bounds_cannot_collapse_to_one_value(
    tmp_path: Path, younger: str, older: str
) -> None:
    body = native(younger, older)
    with pytest.raises(ValueError, match="age.bound.*precision"):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError, match="age.bound.*precision"):
        json_object(body, tmp_path / "download.json")


def test_inexact_but_distinct_bounds_remain_source_declared(tmp_path: Path) -> None:
    body = native("1.0000000000000001", "2.0")
    parsed = decode_neotoma_json_object(body)
    assert parsed == json_object(body, tmp_path / "download.json")
    assert status(parsed) == "source_declared_reliable_age_bounds"


@pytest.mark.parametrize(
    "younger,older",
    [("1e-400", "1e-400"), ("0", "1e-400"), ("-1e-400", "0"), ("1e-400", "null")],
)
def test_nonzero_bound_underflow_refuses_in_both_raw_paths(
    tmp_path: Path, younger: str, older: str
) -> None:
    body = native(younger, older)
    with pytest.raises(ValueError):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError, match="age.bound.*precision"):
        json_object(body, tmp_path / "download.json")


@pytest.mark.parametrize(
    "younger,older",
    [
        ("0e-999999999999999999", "0"),
        ("5e-324", "5e-324"),
        ("null", "1.0"),
        ('"invalid"', "1.0"),
        ("true", "1.0"),
    ],
)
def test_other_bound_cases_keep_existing_decoder_behavior(
    tmp_path: Path, younger: str, older: str
) -> None:
    body = native(younger, older)
    assert decode_neotoma_json_object(body) == json_object(
        body, tmp_path / "download.json"
    )


@pytest.mark.parametrize("position", ["inactive_site", "unrelated"])
def test_unconsumed_model_metadata_is_not_guarded(
    tmp_path: Path, position: str
) -> None:
    body = native("1.0000000000000001", "1.0", position)
    assert decode_neotoma_json_object(body) == json_object(
        body, tmp_path / "download.json"
    )
