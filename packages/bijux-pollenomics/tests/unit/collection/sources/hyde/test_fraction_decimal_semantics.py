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


@pytest.mark.parametrize(
    ("field", "literal", "reason"),
    [
        ("values", "1e-400", "hyde_source_numeric_precision_loss"),
        ("values", "1.0000000000000001", "hyde_value_out_of_range"),
        ("values", "-1e-400", "hyde_value_out_of_range"),
        ("land_fractions", "1e-400", "hyde_fraction_precision_loss"),
        ("land_fractions", "1.0000000000000001", "hyde_land_fraction_invalid"),
        ("land_fractions", "-1e-400", "hyde_land_fraction_invalid"),
    ],
)
def test_fraction_source_domain_and_nonzero_are_preserved(
    tmp_path: Path,
    declared_payload: dict[str, Any],
    field: str,
    literal: str,
    reason: str,
) -> None:
    with pytest.raises(IntakeRefusal, match=reason):
        _load_literal(tmp_path, declared_payload, field, literal)


def test_different_negative_source_token_is_not_nodata(
    tmp_path: Path, declared_payload: dict[str, Any]
) -> None:
    with pytest.raises(IntakeRefusal, match="hyde_nodata_precision_loss"):
        _load_literal(tmp_path, declared_payload, "values", "-9999.0000000000001")


@pytest.mark.parametrize("literal", ["-9999", "-9999.0", "-9.999e3"])
def test_exact_nodata_equivalent_spellings_remain_missing(
    tmp_path: Path, declared_payload: dict[str, Any], literal: str
) -> None:
    layer = _load_literal(tmp_path, declared_payload, "values", literal)
    assert layer.values[0] is None


@pytest.mark.parametrize(
    ("literal", "reason"),
    [
        ("1e-400", "hyde_source_numeric_precision_loss"),
        ("-1e-400", "hyde_value_out_of_range"),
    ],
)
def test_area_underflow_is_not_recorded_as_zero(
    tmp_path: Path, declared_payload: dict[str, Any], literal: str, reason: str
) -> None:
    declared_payload["variable"].update(quantity="area_km2", units="km2")
    with pytest.raises(IntakeRefusal, match=reason):
        _load_literal(tmp_path, declared_payload, "values", literal)


def test_negative_population_underflow_is_refused(
    tmp_path: Path, declared_payload: dict[str, Any]
) -> None:
    declared_payload["variable"].update(quantity="population", units="persons")
    with pytest.raises(IntakeRefusal, match="hyde_value_out_of_range"):
        _load_literal(tmp_path, declared_payload, "values", "-1e-400")


@pytest.mark.parametrize("literal", ["0", "0.0", "-0.0", "1.0", "0.1"])
def test_valid_fraction_forms_are_accepted(
    tmp_path: Path, declared_payload: dict[str, Any], literal: str
) -> None:
    layer = _load_literal(tmp_path, declared_payload, "values", literal)
    assert layer.values[0] == float(literal)
