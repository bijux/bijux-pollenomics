"""Reject native sample age comparisons changed by float decoding."""

import json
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


def native_age(point: str, younger: str, older: str, wrapper: str = "rows") -> bytes:
    source = download_row()
    unit = nested(nested(source, "site"), "collectionunit")
    sample = rows(nested(unit, "dataset")["samples"])[0]
    age = rows(sample["ages"])[0]
    age.update(
        {
            "age": "POINT_TOKEN",
            "ageyounger": "YOUNGER_TOKEN",
            "ageolder": "OLDER_TOKEN",
            "agetype": "Calendar years BP",
            "chronologyid": unit["defaultchronology"],
        }
    )
    sample["ages"] = [age]
    value: dict[str, Any] = source if wrapper == "root" else {wrapper: [source]}
    payload = json.dumps(value)
    for key, number in (
        ("POINT_TOKEN", point),
        ("YOUNGER_TOKEN", younger),
        ("OLDER_TOKEN", older),
    ):
        payload = payload.replace('"' + key + '"', number)
    return payload.encode()


@pytest.mark.parametrize("wrapper", ["rows", "data", "root"])
@pytest.mark.parametrize(
    ("point", "younger", "older"),
    [
        ("1.0000000000000001", "0", "1"),
        ("0.1", "0.10000000000000001", "1"),
        ("1.0", "1.0000000000000001", "1.0"),
        ("1e23", "0", "99999999999999991611392"),
    ],
)
def test_collapsed_sample_interval_refused_by_both_native_decoders(
    tmp_path: Path, point: str, younger: str, older: str, wrapper: str
) -> None:
    body = native_age(point, younger, older, wrapper)
    with pytest.raises(ValueError, match="sample.*precision"):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError, match="sample.*precision"):
        json_object(body, tmp_path / "part.json")


@pytest.mark.parametrize(
    ("point", "younger", "older"),
    [
        ("1.0", "0", "1"),
        ("0.1", "0.1", "1"),
        ("1.0000000000000002", "0", "1"),
        ("0.5", "0", "1"),
        ("0e-999999999999999999999", "0", "1"),
    ],
)
def test_unambiguous_sample_intervals_keep_existing_values(
    tmp_path: Path, point: str, younger: str, older: str
) -> None:
    body = native_age(point, younger, older)
    assert decode_neotoma_json_object(body) == json_object(body, tmp_path / "part.json")


def test_context_only_age_basis_does_not_trigger_calendar_interval_guard(
    tmp_path: Path,
) -> None:
    body = native_age("1.0000000000000001", "0", "1").replace(
        b"Calendar years BP", b"Radiocarbon years BP"
    )
    assert decode_neotoma_json_object(body) == json_object(body, tmp_path / "part.json")


def test_ambiguous_long_number_refuses_with_work_limit(tmp_path: Path) -> None:
    body = native_age("1." + "0" * 4096, "0", "1")
    with pytest.raises(ValueError, match="work limit"):
        json_object(body, tmp_path / "part.json")


def test_no_false_default_selection_from_collapsed_point(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="sample.*precision"):
        json_object(native_age("1.0000000000000001", "0", "1"), tmp_path / "part.json")
    good = json_object(native_age("1.0", "0", "1"), tmp_path / "part.json")
    claim = snapshot(cast(list[dict[str, object]], good["rows"]))["age_claims"][0]
    assert (
        select_source_chronology([claim]).selection_posture == "selected_source_default"
    )
    out = json_object(
        native_age("1.0000000000000002", "0", "1"), tmp_path / "part.json"
    )
    claim = snapshot(cast(list[dict[str, object]], out["rows"]))["age_claims"][0]
    assert claim["admission_reason"] == "point_outside_interval"
    assert (
        select_source_chronology([claim]).selection_posture
        == "refused_no_comparable_chronology"
    )
