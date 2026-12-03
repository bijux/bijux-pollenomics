"""Source decimal values must not acquire false zero, nodata, or valid fractions."""

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.hyde import load_declared_grid
from bijux_pollenomics.collection.sources.quarantine import IntakeRefusal


def _load_literal(
    tmp_path: Path, payload: dict[str, Any], field: str, literal: str
) -> Any:
    payload[field][0][0] = "SOURCE_VALUE"
    content = json.dumps(payload).replace('"SOURCE_VALUE"', literal).encode()
    path = tmp_path / "declared.json"
    path.write_bytes(content)
    return load_declared_grid(
        path.absolute(), expected_sha256=sha256(content).hexdigest()
    )


@pytest.mark.parametrize("field", ["values", "land_fractions"])
@pytest.mark.parametrize("literal", ["1e-400", "1.0000000000000001", "-1e-400"])
def test_fraction_source_domain_and_nonzero_are_preserved(
    tmp_path: Path, declared_payload: dict[str, Any], field: str, literal: str
) -> None:
    with pytest.raises(IntakeRefusal):
        _load_literal(tmp_path, declared_payload, field, literal)


def test_different_negative_source_token_is_not_nodata(
    tmp_path: Path, declared_payload: dict[str, Any]
) -> None:
    with pytest.raises(IntakeRefusal):
        _load_literal(tmp_path, declared_payload, "values", "-9999.0000000000001")


@pytest.mark.parametrize("literal", ["-9999", "-9999.0", "-9.999e3"])
def test_exact_nodata_equivalent_spellings_remain_missing(
    tmp_path: Path, declared_payload: dict[str, Any], literal: str
) -> None:
    layer = _load_literal(tmp_path, declared_payload, "values", literal)
    assert layer.values[0] is None


@pytest.mark.parametrize("literal", ["1e-400", "-1e-400"])
def test_area_underflow_is_not_recorded_as_zero(
    tmp_path: Path, declared_payload: dict[str, Any], literal: str
) -> None:
    declared_payload["variable"].update(quantity="area_km2", units="km2")
    with pytest.raises(IntakeRefusal):
        _load_literal(tmp_path, declared_payload, "values", literal)


def test_negative_population_underflow_is_refused(
    tmp_path: Path, declared_payload: dict[str, Any]
) -> None:
    declared_payload["variable"].update(quantity="population", units="persons")
    with pytest.raises(IntakeRefusal):
        _load_literal(tmp_path, declared_payload, "values", "-1e-400")


@pytest.mark.parametrize("literal", ["0", "0.0", "-0.0", "1.0", "0.1"])
def test_valid_fraction_forms_are_accepted(
    tmp_path: Path, declared_payload: dict[str, Any], literal: str
) -> None:
    layer = _load_literal(tmp_path, declared_payload, "values", literal)
    assert layer.values[0] == float(literal)
