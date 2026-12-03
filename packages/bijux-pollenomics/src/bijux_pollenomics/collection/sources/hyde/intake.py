"""Strict repository interchange parser; the native HYDE 3.5 format is unverified."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from ....core.filesystem import read_regular_file
from ..quarantine import IntakeRefusal
from .grid import GridSpec, finite_number
from .models import DeclaredGridLayer, VariableSpec
from .time import CalendarYear, TimeSupport


def _object(value: object, keys: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != keys:
        raise IntakeRefusal("hyde_interchange_fields_invalid", label)
    return value


def _optional_text(value: object, field: str) -> str | None:
    if value is None or (isinstance(value, str) and value.strip()):
        return value
    raise IntakeRefusal("hyde_metadata_text_invalid", field)


def _calendar(value: object) -> CalendarYear:
    payload = _object(value, {"year", "era"}, "calendar_year")
    return CalendarYear(**payload)


def load_declared_grid(
    path: Path, *, expected_sha256: str, maximum_bytes: int = 16_000_000
) -> DeclaredGridLayer:
    """Inspect an explicitly declared small interchange bound to an external digest.

    Native provider raster/NetCDF/ASCII conventions are deliberately not inferred.
    Neither local digest agreement nor a 3.5 release label confers source approval.
    """
    if (
        not isinstance(expected_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is None
    ):
        raise IntakeRefusal("hyde_expected_digest_invalid", repr(expected_sha256))
    if type(maximum_bytes) is not int or maximum_bytes <= 0:
        raise IntakeRefusal("hyde_intake_limit_invalid", repr(maximum_bytes))
    if path.is_symlink() or not path.is_file():
        raise IntakeRefusal("hyde_local_asset_missing_or_symlink", str(path))
    if path.stat().st_size > maximum_bytes:
        raise IntakeRefusal("hyde_interchange_size_limit", str(path))
    try:
        content = read_regular_file(path, max_bytes=maximum_bytes)
    except (OSError, ValueError) as exc:
        raise IntakeRefusal("hyde_local_asset_changed_or_aliased", str(path)) from exc
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected_sha256:
        raise IntakeRefusal("hyde_interchange_digest_mismatch", str(path))
    try:
        payload = json.loads(content, object_pairs_hook=_unique_object)
    except (ValueError, UnicodeDecodeError) as exc:
        raise IntakeRefusal("hyde_native_format_unverified", str(path)) from exc
    document = _object(
        payload,
        {
            "schema_version",
            "source",
            "grid",
            "time",
            "variable",
            "values",
            "land_fractions",
            "nodata_value",
        },
        "document",
    )
    if document["schema_version"] != "hyde-declared-grid.v1":
        raise IntakeRefusal(
            "hyde_native_format_unverified", str(document["schema_version"])
        )
    source = _object(
        document["source"],
        {"kind", "release_claim", "url", "citation", "license_claim"},
        "source",
    )
    grid = GridSpec(
        **_object(
            document["grid"],
            {
                "columns",
                "rows",
                "west",
                "south",
                "longitude_step",
                "latitude_step",
                "row_order",
                "crs",
            },
            "grid",
        )
    )
    time = _object(document["time"], {"start", "end", "kind", "convention"}, "time")
    variable = VariableSpec(
        **_object(
            document["variable"],
            {"source_label", "category_key", "scenario", "quantity", "units"},
            "variable",
        )
    )
    nodata = document["nodata_value"]
    if nodata is not None:
        nodata = finite_number(nodata, "nodata_value")
        if nodata >= 0:
            raise IntakeRefusal("hyde_nodata_overlaps_valid_domain", str(nodata))
    raw_values = _matrix(document["values"], grid, "values", allow_null=True)
    land = _matrix(document["land_fractions"], grid, "land_fractions", allow_null=False)
    lexical = json.loads(
        content, object_pairs_hook=_unique_object, parse_float=_FloatLexeme
    )
    value_tokens = tuple(item for row in lexical["values"] for item in row)
    land_tokens = tuple(item for row in lexical["land_fractions"] for item in row)
    if variable.quantity == "population":
        _check_population_integral(nodata, lexical["nodata_value"])
    _validate_source_numbers(
        raw_values,
        value_tokens,
        land,
        land_tokens,
        nodata,
        lexical["nodata_value"],
        variable.quantity,
    )
    population_integral_cells = None
    if variable.quantity == "population":
        population_integral_cells = tuple(
            _check_population_integral(value, token)
            for value, token in zip(raw_values, value_tokens, strict=True)
        )
    return DeclaredGridLayer(
        interchange_sha256=actual,
        source_kind=source["kind"],
        release_claim=source["release_claim"],
        source_url=_optional_text(source["url"], "source.url"),
        citation=_optional_text(source["citation"], "citation"),
        license_claim=_optional_text(source["license_claim"], "license_claim"),
        grid=grid,
        time=TimeSupport(
            _calendar(time["start"]),
            _calendar(time["end"]),
            time["kind"],
            time["convention"],
        ),
        variable=variable,
        values=tuple(
            None if value is None or value == nodata else float(value)
            for value in raw_values
        ),
        land_fractions=tuple(float(value) for value in land if value is not None),
        source_values=raw_values,
        nodata_value=nodata,
        population_integral_cells=population_integral_cells,
    )


def _matrix(
    value: object, grid: GridSpec, label: str, *, allow_null: bool
) -> tuple[int | float | None, ...]:
    if not isinstance(value, list) or len(value) != grid.rows:
        raise IntakeRefusal("hyde_grid_row_count_mismatch", label)
    result: list[int | float | None] = []
    for row in value:
        if not isinstance(row, list) or len(row) != grid.columns:
            raise IntakeRefusal("hyde_grid_column_count_mismatch", label)
        for item in row:
            if item is None and allow_null:
                result.append(None)
            else:
                finite_number(item, label)
                result.append(item)
    return tuple(result)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


class _FloatLexeme:
    """Retain a JSON decimal token solely for population precision checks."""

    def __init__(self, text: str) -> None:
        self.text = text


def _exact_number(token: object) -> Decimal:
    try:
        if type(token) is int:
            return Decimal(token)
        if isinstance(token, _FloatLexeme):
            return Decimal(token.text)
    except InvalidOperation as exc:
        raise IntakeRefusal("hyde_source_numeric_precision_loss", "decimal") from exc
    raise IntakeRefusal("hyde_source_numeric_precision_loss", "numeric token")


def _validate_source_numbers(
    values: tuple[int | float | None, ...],
    value_tokens: tuple[object, ...],
    land: tuple[int | float | None, ...],
    land_tokens: tuple[object, ...],
    nodata: float | None,
    nodata_token: object,
    quantity: str,
) -> None:
    for index, (value, token) in enumerate(zip(values, value_tokens, strict=True)):
        if value is None:
            continue
        if nodata is not None and value == nodata:
            if _exact_number(token) != _exact_number(nodata_token):
                raise IntakeRefusal("hyde_nodata_precision_loss", str(index))
            continue
        if quantity == "population" and value == 0 and isinstance(token, _FloatLexeme):
            mantissa = token.text.lower().split("e", 1)[0]
            if any(digit in "123456789" for digit in mantissa):
                if mantissa.startswith("-"):
                    raise IntakeRefusal("hyde_value_out_of_range", str(index))
                raise IntakeRefusal("hyde_population_precision_loss", str(index))
        if quantity in {"land_fraction", "area_km2"}:
            exact = _exact_number(token)
            if exact < 0 or (quantity == "land_fraction" and exact > 1):
                raise IntakeRefusal("hyde_value_out_of_range", str(index))
            if value == 0 and exact != 0:
                raise IntakeRefusal("hyde_source_numeric_precision_loss", str(index))
    for index, (value, token) in enumerate(zip(land, land_tokens, strict=True)):
        exact = _exact_number(token)
        if exact < 0 or exact > 1:
            raise IntakeRefusal("hyde_land_fraction_invalid", str(index))
        if value == 0 and exact != 0:
            raise IntakeRefusal("hyde_fraction_precision_loss", str(index))


def _check_population_integral(value: int | float | None, token: object) -> bool:
    if value is None:
        return False
    if type(token) is int:
        if float(value) != token:
            raise IntakeRefusal("hyde_population_precision_loss", str(token))
        return True
    if not isinstance(token, _FloatLexeme):
        return False
    try:
        exact = Decimal(token.text)
    except InvalidOperation:
        # Finite nonzero values have bounded decimal exponents. A token rounded
        # to zero is either zero or a fractional value.
        if value == 0:
            mantissa = token.text.lower().split("e", 1)[0]
            return not any(digit in "123456789" for digit in mantissa)
        raise IntakeRefusal("hyde_population_precision_loss", token.text) from None
    integral = exact == exact.to_integral_value()
    if integral and exact != Decimal.from_float(float(value)):
        raise IntakeRefusal("hyde_population_precision_loss", token.text)
    return integral
