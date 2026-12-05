"""Preserve nonzero native sample ages when reading retained archives."""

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


def native_age(
    token: str, field: str = "age", *, site_dataset: bool = False, wrapper: str = "rows"
) -> bytes:
    source = download_row()
    site = nested(source, "site")
    unit = nested(site, "collectionunit")
    dataset = nested(unit, "dataset")
    sample = rows(dataset["samples"])[0]
    age = rows(sample["ages"])[0]
    age.update(
        {
            "agetype": "Calendar years BP",
            "chronologyid": unit["defaultchronology"],
            "age": None,
            "ageyounger": None,
            "ageolder": None,
        }
    )
    age[field] = "AGE_TOKEN"
    sample["ages"] = [age]
    if site_dataset:
        site["dataset"] = unit.pop("dataset")
    payload = source if wrapper == "root" else {wrapper: [source]}
    return json.dumps(payload).replace('"AGE_TOKEN"', token).encode()


@pytest.mark.parametrize("field", ["age", "ageyounger", "ageolder"])
@pytest.mark.parametrize("token", ["-1e-400", "1e-400", "-1e-9999"])
@pytest.mark.parametrize("site_dataset", [False, True])
@pytest.mark.parametrize("wrapper", ["rows", "data", "root"])
def test_archive_refuses_nonzero_ages_lost_to_zero(
    tmp_path: Path, field: str, token: str, site_dataset: bool, wrapper: str
) -> None:
    with pytest.raises(ValueError, match="age.*underflow"):
        json_object(
            native_age(token, field, site_dataset=site_dataset, wrapper=wrapper),
            tmp_path / "part.json",
        )


@pytest.mark.parametrize("token", ["0", "0.0", "-0.0", "0e-9999", "5e-324", "-5e-324"])
def test_exact_zero_and_representable_subnormal_remain_accepted(
    tmp_path: Path, token: str
) -> None:
    body = native_age(token)
    assert json_object(body, tmp_path / "part.json") == decode_neotoma_json_object(body)


def test_unrelated_nonfinite_and_underflow_fields_remain_out_of_scope(
    tmp_path: Path,
) -> None:
    payload = (
        b'{"rows":[{"site":{"note":-1e-400,"other":NaN,'
        b'"collectionunit":{"dataset":{"samples":[{"ages":'
        b'[{"age":0.0,"ageboundyounger":-1e-400}]}]}}}}]}'
    )
    decoded = json_object(payload, tmp_path / "part.json")
    site = cast(list[dict[str, Any]], decoded["rows"])[0]["site"]
    assert site["note"] == 0.0
    assert math.isnan(site["other"])
    assert (
        site["collectionunit"]["dataset"]["samples"][0]["ages"][0]["ageboundyounger"]
        == 0.0
    )


def test_inactive_site_dataset_age_remains_out_of_scope(tmp_path: Path) -> None:
    payload = (
        b'{"rows":[{"site":{"dataset":{"samples":[{"ages":[{"age":-1e-400}]}]},'
        b'"collectionunit":{"dataset":{"samples":[]}}}}]}'
    )
    decoded = json_object(payload, tmp_path / "part.json")
    assert (
        cast(list[dict[str, Any]], decoded["rows"])[0]["site"]["dataset"]["samples"][0][
            "ages"
        ][0]["age"]
        == 0.0
    )


def test_retained_age_cannot_become_a_selected_zero_interval(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="age.*underflow"):
        json_object(native_age("-1e-400"), tmp_path / "part.json")
    valid = json_object(native_age("0.0"), tmp_path / "part.json")
    claim = snapshot(cast(list[dict[str, object]], valid["rows"]))["age_claims"][0]
    assert claim["comparability_status"] == "comparable"
    assert (
        select_source_chronology([claim]).selection_posture == "selected_source_default"
    )
