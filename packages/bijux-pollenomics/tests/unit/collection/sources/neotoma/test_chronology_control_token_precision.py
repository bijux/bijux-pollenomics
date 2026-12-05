"""Chronology control identities cannot collide through float-token rounding."""

from copy import deepcopy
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


def native(token: str, position: str = "unit", wrapper: str = "data") -> bytes:
    source = download_row()
    site = nested(source, "site")
    unit = nested(site, "collectionunit")
    model = nested(rows(unit["chronologies"])[0], "chronology")
    controls = rows(model["chroncontrols"])
    first = controls[0]
    first["chroncontrolid"] = 1
    second = deepcopy(first)
    second["chroncontrolid"] = "UNIQUE_TOKEN"
    second["depth"] = 11
    model["chroncontrols"] = [first, second]
    if position == "site":
        site["chronologies"] = unit.pop("chronologies")
    elif position == "inactive_site":
        site["chronologies"] = [{"chronology": {"chroncontrols": [second]}}]
        first["chroncontrolid"] = 1
        model["chroncontrols"] = [first]
    elif position == "unrelated":
        site["metadata"] = {"chroncontrolid": "UNIQUE_TOKEN"}
        model["chroncontrols"] = [first]
    elif position != "unit":
        raise AssertionError(position)
    payload: dict[str, Any] = source if wrapper == "root" else {wrapper: [source]}
    return json.dumps(payload).replace('"UNIQUE_TOKEN"', token).encode()


@pytest.mark.parametrize("position", ["unit", "site"])
@pytest.mark.parametrize("wrapper", ["data", "rows", "root"])
@pytest.mark.parametrize(
    "token",
    [
        "1.0000000000000001",
        "1.10000000000000001",
        "1.5000000000000001",
        "1e23",
        "NaN",
        "Infinity",
    ],
)
def test_lossy_control_identity_refuses_on_both_intake_paths(
    tmp_path: Path, position: str, wrapper: str, token: str
) -> None:
    body = native(token, position, wrapper)
    with pytest.raises(ValueError):
        decode_neotoma_json_object(body)
    with pytest.raises(ValueError, match="chronology.*precision"):
        json_object(body, tmp_path / "download.json")


@pytest.mark.parametrize(
    "token", ["1.5", "1.1", "1e0", "0e-999999999999999999999", "null", "true"]
)
def test_compatible_control_tokens_keep_existing_decoding(
    tmp_path: Path, token: str
) -> None:
    body = native(token)
    assert decode_neotoma_json_object(body) == json_object(
        body, tmp_path / "download.json"
    )


@pytest.mark.parametrize("position", ["inactive_site", "unrelated"])
def test_unconsumed_control_fields_remain_out_of_scope(
    tmp_path: Path, position: str
) -> None:
    body = native("1.0000000000000001", position)
    assert decode_neotoma_json_object(body) == json_object(
        body, tmp_path / "download.json"
    )


def test_decoder_to_relational_preserves_distinct_control_ids() -> None:
    with pytest.raises(ValueError, match="chronology.*precision"):
        decode_neotoma_json_object(native("1.0000000000000001"))
    value = decode_neotoma_json_object(native("1.0000000000000002"))
    output = snapshot(cast(Any, value)["data"])
    controls = [
        row
        for row in output["chronology_controls"]
        if row["chronology_id"].endswith(":7001")
    ]
    assert len(controls) == 2
    assert len({row["chronology_control_id"] for row in controls}) == 2
    assert not any(
        row["conflict_kind"] == "chronology_control_payload_conflict"
        for row in output["conflicts"]
    )
