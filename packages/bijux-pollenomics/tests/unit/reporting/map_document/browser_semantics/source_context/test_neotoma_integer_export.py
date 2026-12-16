"""Exercise Neotoma native integer values through the browser export."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma.client import (
    decode_neotoma_json_object,
)

from tests.support.neotoma.relational_shapes import nested, rows

from ...evidence_projection.neotoma_metadata.test_chronology_models import (
    materialized,
    native_source,
)
from ..chronology.test_age_depth_diagram import diagram_script
from ..support import run_node_json
from .test_source_record_export import source_export_script


def source_with_observation(value: int) -> dict[str, object]:
    source = native_source()
    unit = nested(source, "site", "collectionunit")
    sample = rows(nested(unit, "dataset")["samples"])[0]
    rows(sample["datum"])[0]["value"] = value
    return source


def native_json_observation(value: int) -> dict[str, object]:
    """Decode a native integer token before materialization and export."""
    content = json.dumps({"data": [source_with_observation(value)]}).encode("utf-8")
    payload = decode_neotoma_json_object(content)
    return rows(payload["data"])[0]


@pytest.mark.parametrize("value", [-(2**53 - 1), -1, 0, 2**53 - 1])
def test_safe_integer_observations_survive_browser_export(
    tmp_path: Path, value: int
) -> None:
    tabs, _ = materialized(tmp_path, native_json_observation(value))
    result = run_node_json(
        diagram_script()
        + source_export_script()
        + "const tabs="
        + json.dumps(tabs)
        + ";const payload=buildSourcePollenRecordExport({kind:'point',recordId:'neotoma:site:20',detailTabs:tabs},{},decodeDetailTableRow);"
        + "console.log(JSON.stringify(payload.pollen_observations.records.filter(row=>row.sample_id==='neotoma:sample:9202' && row.variable_id==='neotoma:variable:1947').map(row=>({value:row.source_value,type:typeof row.source_value}))));"
    )
    assert result == [{"value": value, "type": "number"}]


@pytest.mark.parametrize("value", [-(2**53), 2**53, 2**53 + 1])
def test_unsafe_integer_observations_are_refused_before_browser_projection(
    tmp_path: Path, value: int
) -> None:
    with pytest.raises(ValueError, match="JavaScript safe integer"):
        materialized(tmp_path, native_json_observation(value))


def test_nested_integer_guard_preserves_boolean_and_float_values() -> None:
    from bijux_pollenomics.reporting.map_document.evidence_projection.neotoma_browser_numbers import (
        require_browser_safe_integers,
    )

    safe: object = {"source_payload": [True, False, None, 2**53 - 1, 1.5]}
    require_browser_safe_integers(safe)
    with pytest.raises(ValueError, match="JavaScript safe integer"):
        require_browser_safe_integers({"source_payload": [{"nested": 2**53}]})


def test_unsafe_nested_native_control_is_refused_before_browser_projection(
    tmp_path: Path,
) -> None:
    source = native_source()
    unit = nested(source, "site", "collectionunit")
    model = nested(rows(unit["chronologies"])[0], "chronology")
    rows(model["chroncontrols"])[0]["native_extension"] = {"count": 2**53 + 1}
    with pytest.raises(ValueError, match="JavaScript safe integer"):
        materialized(tmp_path, source)
