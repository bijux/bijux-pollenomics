"""Models validation for the LRA engine."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence, Set
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, cast

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.source_scalars import (
    _snapshot_scalar_arrays as _snapshot_scalar_arrays,
)

DEFAULT_FALL_SPEED_PROFILE = "disqover-0.9.14-wrapper-v1"
LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE = (
    "landclimii-2016-gpm-neutral-analytical-v1"
)


def fall_speed_bounds(profile: str, distance_weighting: str) -> tuple[float, float]:
    """Return method-scoped fall-speed bounds without changing DISQOVER defaults."""
    if profile == DEFAULT_FALL_SPEED_PROFILE:
        return 0.01, 0.15
    if profile == LANDCLIM_II_GPM_ANALYTICAL_FALL_SPEED_PROFILE:
        if distance_weighting != "gpm neutral":
            raise ValidationError(
                "The LandClim II analytical fall-speed profile requires gpm neutral"
            )
        return 0.006, 0.15
    raise ValidationError("Unsupported fall-speed profile")


def validate_fall_speeds(
    values: object, profile: str, distance_weighting: str
) -> np.ndarray:
    """Validate source fall speeds in m/s without rounding or clamping."""
    speeds = vector(values, "fallspeed")
    minimum, maximum = fall_speed_bounds(profile, distance_weighting)
    if np.any((speeds < minimum) | (speeds > maximum)):
        raise ValidationError(f"fallspeed must be between {minimum} and {maximum} m/s")
    return speeds


def _reject_masked_values(value: Any, name: str) -> None:
    """Reject unresolved masks before coercion invents observed backing values."""
    pending = [value]
    visited: set[int] = set()
    while pending:
        item = pending.pop()
        if np.ma.isMaskedArray(item) and np.ma.is_masked(item):
            raise ValidationError(f"{name} contains masked, unresolved missing values")
        children: Iterable[Any]
        if isinstance(item, np.ndarray):
            if item.dtype.kind != "O":
                continue
            children = item.flat
        elif isinstance(item, (list, tuple)):
            children = iter(item)
        else:
            continue
        identity = id(item)
        if identity not in visited:
            visited.add(identity)
            pending.extend(children)


def scalar(value: Any, name: str = "value") -> Any:
    """Return a scalar, rejecting multi-element containers."""
    _reject_masked_values(value, name)
    if isinstance(value, (list, tuple, np.ndarray, pd.Series)):
        array = np.asarray(value)
        if array.size != 1:
            raise ValidationError(f"{name} must be scalar")
        item = array.reshape(-1)[0]
        return item.item() if isinstance(item, np.generic) else item
    return value


def parameter_value(params: Mapping[str, Any], key: str, default: Any = None) -> Any:
    """Read an R-list-shaped scalar parameter."""
    return scalar(params[key], key) if key in params else default


def integer(value: Any, name: str, minimum: int = 1) -> int:
    """Validate an exact integer scalar without a binary64 rounding step."""
    value = scalar(value, name)
    if isinstance(value, (bool, np.bool_)):
        raise ValidationError(f"{name} must be an integer >= {minimum}")
    _reject_complex_values(value, name)
    try:
        if isinstance(value, np.integer):
            if type(value) is not value.dtype.type:
                raise TypeError("unsupported integer subtype")
            value = int(value)
        if isinstance(value, (np.str_, np.bytes_)):
            value = value.item()
        if type(value) is bytes:
            value = value.decode("ascii")
        if type(value) is str:
            value = Decimal(value)
        if isinstance(value, int):
            numeric = int.__int__(value)
        elif type(value) is Decimal:
            if not value.is_finite() or (
                not value.is_zero() and value.adjusted() > 308
            ):
                raise ValueError("integer magnitude exceeds supported conversion")
            if value != value.to_integral_value():
                raise ValueError("fractional value")
            numeric = int(value)
        elif type(value) is Fraction:
            if value.denominator != 1:
                raise ValueError("fractional value")
            numeric = value.numerator
        elif type(value) is float or (
            isinstance(value, np.floating) and type(value) is value.dtype.type
        ):
            if not np.isfinite(value):
                raise ValueError("nonfinite value")
            numerator, denominator = value.as_integer_ratio()
            if denominator != 1:
                raise ValueError("fractional value")
            numeric = numerator
        else:
            raise TypeError("unsupported integer type")
    except (InvalidOperation, TypeError, ValueError, OverflowError) as exc:
        raise ValidationError(f"{name} must be an integer >= {minimum}") from exc
    if numeric < minimum or numeric.bit_length() > 1024:
        raise ValidationError(f"{name} must be an integer >= {minimum}")
    return numeric


def finite_number(
    value: Any,
    name: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
    strict_minimum: bool = False,
) -> float:
    """Validate a finite scalar and reject known nonzero values rounded to zero.

    Numeric text, Decimal, Fraction and native Python/NumPy scalars retain
    their zero/nonzero distinction. Unknown custom float-convertible objects
    cannot be assessed for source precision by this check.
    """
    value = scalar(value, name)
    if isinstance(value, (bool, np.bool_)):
        raise ValidationError(f"{name} must be a finite number, excluding booleans")
    _reject_complex_values(value, name)
    try:
        numeric = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValidationError(f"{name} must be a finite number") from exc
    if not np.isfinite(numeric):
        raise ValidationError(f"{name} must be a finite number")
    if numeric == 0.0:
        nonzero = False
        if isinstance(value, (str, bytes)):
            text = value.decode("ascii") if isinstance(value, bytes) else value
            mantissa = text.strip().split("e", 1)[0].split("E", 1)[0]
            nonzero = any(
                character.isdecimal() and int(character) != 0 for character in mantissa
            )
        elif type(value) in (Decimal, Fraction, int, float) or isinstance(
            value, (np.integer, np.floating)
        ):
            nonzero = bool(value != 0)
        if nonzero:
            raise ValidationError(f"{name} nonzero value rounded to zero")
    if minimum is not None:
        invalid = numeric <= minimum if strict_minimum else numeric < minimum
        if invalid:
            operator = ">" if strict_minimum else ">="
            raise ValidationError(f"{name} must be {operator} {minimum}")
    if maximum is not None and numeric > maximum:
        raise ValidationError(f"{name} must be <= {maximum}")
    return numeric


def exact_partition_diameter(value: Any, name: str) -> float:
    """Retain an exact source diameter and shore in the binary64 kernel inputs."""
    value = scalar(value, name)
    if isinstance(value, (bool, np.bool_)):
        raise ValidationError(f"{name} requires an exact numeric diameter")
    try:
        if type(value) in (str, bytes):
            if len(value) > 1024:
                raise ValueError("source precision limit")
            value = Decimal(value.decode("ascii") if type(value) is bytes else value)
        if type(value) is Decimal:
            exponent = value.as_tuple().exponent
            if (
                not value.is_finite()
                or not isinstance(exponent, int)
                or abs(exponent) > 1024
                or len(value.as_tuple().digits) > 1024
            ):
                raise ValueError("source precision limit")
            exact = Fraction(value)
        elif type(value) is Fraction:
            exact = value
        elif type(value) in (int, float) or (
            isinstance(value, (np.integer, np.floating))
            and type(value) is value.dtype.type
        ):
            numerator, denominator = (
                value.as_integer_ratio()
                if isinstance(value, (float, np.floating))
                else (int(value), 1)
            )
            exact = Fraction(numerator, denominator)
        else:
            raise TypeError("unsupported diameter type")
        if max(exact.numerator.bit_length(), exact.denominator.bit_length()) > 4096:
            raise ValueError("source precision limit")
        result = float(exact)
        if (
            not np.isfinite(result)
            or result <= 0
            or Fraction.from_float(result) != exact
            or Fraction.from_float(result / 2) != exact / 2
        ):
            raise ValueError("binary64 changes source diameter or shore")
        return result
    except (
        ValueError,
        TypeError,
        OverflowError,
        InvalidOperation,
        UnicodeError,
    ) as error:
        raise ValidationError(
            f"{name} and shore must be exactly representable in binary64"
        ) from error


def _reject_complex_values(value: Any, name: str) -> None:
    """Require real measurements before NumPy can discard imaginary components."""
    pending = [value]
    visited: set[int] = set()
    while pending:
        item = pending.pop()
        if isinstance(item, (complex, np.complexfloating)):
            raise ValidationError(f"{name} cannot contain complex measurements")
        children: Iterable[Any]
        if isinstance(item, np.ndarray):
            if item.dtype.kind == "c":
                raise ValidationError(f"{name} cannot contain complex measurements")
            if item.dtype.kind != "O":
                continue
            children = item.flat
        elif isinstance(item, (list, tuple)):
            children = iter(item)
        else:
            continue
        identity = id(item)
        if identity not in visited:
            visited.add(identity)
            pending.extend(children)


def _float_array(value: Any, name: str) -> np.ndarray:
    """Refuse masked, boolean or complex values before real float conversion."""
    _reject_masked_values(value, name)
    try:
        raw = np.asarray(value)
        if raw.dtype.kind == "b":
            raise ValidationError(f"{name} must contain numbers, excluding booleans")
        # A native non-object array has already declared its scalar types.
        # Python sequences need object inspection before NumPy promotes a
        # mixed boolean/numeric sequence into an indistinguishable numeric one.
        original = (
            raw
            if isinstance(value, (np.ndarray, pd.Series, pd.DataFrame))
            else np.asarray(value, dtype=object)
        )
        if original.dtype.kind == "O" and any(
            isinstance(item, (bool, np.bool_)) for item in original.flat
        ):
            raise ValidationError(f"{name} must contain numbers, excluding booleans")
        _reject_complex_values(raw, name)
        return np.asarray(raw, dtype=float)
    except (TypeError, ValueError, OverflowError) as error:
        if isinstance(error, ValidationError):
            raise
        raise ValidationError(
            f"{name} must contain numeric values representable as floats"
        ) from error


def _validate_draw_taxa(value: object, taxa: list[str] | None, name: str) -> None:
    """Check labelled draw axes before numeric conversion discards their labels."""
    labels = (
        value.columns
        if isinstance(value, pd.DataFrame)
        else value.index
        if isinstance(value, pd.Series)
        else None
    )
    if labels is None:
        return
    if taxa is None:
        raise ValidationError(f"{name} labelled input requires a known taxon axis")
    try:
        normalized = _taxon_labels(labels)
    except ValidationError as error:
        raise ValidationError(
            f"{name} taxon labels must be present and unique"
        ) from error
    if normalized != taxa:
        raise ValidationError(f"{name} taxon labels must match pollen taxa in order")


def _reject_nested_taxon_labels(
    value: object, name: str, *, allow_top_level: bool = False
) -> None:
    """Refuse labels hidden in containers before NumPy can discard them."""
    if allow_top_level and isinstance(value, (pd.Series, pd.DataFrame)):
        pending = list(value.to_numpy(dtype=object, copy=False).flat)
    else:
        pending = [value]
    visited: set[int] = set()
    while pending:
        item = pending.pop()
        if isinstance(item, (pd.Series, pd.DataFrame)):
            raise ValidationError(
                f"{name} nested or unbound taxon labels are unsupported"
            )
        if id(item) in visited:
            continue
        visited.add(id(item))
        if isinstance(item, np.ndarray) and item.dtype.kind == "O":
            pending.extend(item.flat)
        elif isinstance(item, (list, tuple)):
            pending.extend(item)


def vector(
    value: Any,
    name: str,
    *,
    finite: bool = True,
    nonnegative: bool = False,
    positive: bool = False,
) -> np.ndarray:
    """Return a validated non-empty one-dimensional float vector."""
    array = _float_array(value, name)
    if array.ndim != 1 or array.size == 0:
        raise ValidationError(f"{name} must be a non-empty one-dimensional vector")
    if finite and not np.isfinite(array).all():
        raise ValidationError(f"{name} must contain only finite values")
    if nonnegative and np.any(array < 0):
        raise ValidationError(f"{name} cannot contain negative values")
    if positive and np.any(array <= 0):
        raise ValidationError(f"{name} must contain strictly positive values")
    return array


def matrix(
    value: Any,
    name: str,
    *,
    finite: bool = True,
    nonnegative: bool = False,
) -> np.ndarray:
    """Return a validated non-empty two-dimensional float matrix."""
    array = _float_array(value, name)
    if array.ndim != 2 or 0 in array.shape:
        raise ValidationError(f"{name} must be a non-empty two-dimensional matrix")
    if finite and not np.isfinite(array).all():
        raise ValidationError(f"{name} must contain only finite values")
    if nonnegative and np.any(array < 0):
        raise ValidationError(f"{name} cannot contain negative values")
    return array


def frame(value: Any, name: str) -> pd.DataFrame:
    """Return a deep copy of a labelled, non-empty data frame."""
    if not isinstance(value, pd.DataFrame):
        raise ValidationError(f"{name} must be a pandas DataFrame")
    if value.empty:
        raise ValidationError(f"{name} cannot be empty")
    if value.columns.has_duplicates:
        raise ValidationError(f"{name} has duplicate column names")
    return value.copy(deep=True)


def _require_present_taxon_labels(values: Iterable[object]) -> None:
    """Refuse missing identifiers before string normalization invents labels."""
    pending = list(values)
    visited: set[int] = set()
    while pending:
        value = pending.pop()
        if isinstance(value, tuple):
            if not value:
                raise ValidationError("Pollen contains a blank taxon identity")
            if id(value) not in visited:
                visited.add(id(value))
                pending.extend(value)
        elif (isinstance(value, str) and not str.strip(value)) or (
            isinstance(value, bytes) and not bytes.strip(value)
        ):
            raise ValidationError("Pollen contains a blank taxon identity")
        elif (
            np.ma.is_masked(value)
            or (type(value) is Decimal and value.is_nan())
            or (pd.api.types.is_scalar(value) and bool(pd.isna(cast(Any, value))))
        ):
            raise ValidationError("Pollen contains a missing taxon identity")


def _taxon_labels(values: Iterable[object]) -> list[str]:
    """Keep string-normalized taxon identities one-to-one and ordered."""
    source = list(values)
    _require_present_taxon_labels(source)
    labels = list(map(str, source))
    _require_present_taxon_labels(labels)
    if len(labels) != len(set(labels)):
        raise ValidationError("Pollen taxon labels collide after string normalization")
    return labels


def normalise_parameters(
    params: pd.DataFrame,
    taxa: Sequence[object] | None = None,
    *,
    fall_speed_profile: str = DEFAULT_FALL_SPEED_PROFILE,
    distance_weighting: str = "lsm unstable",
) -> pd.DataFrame:
    """Normalise a DISQOVER-style taxon parameter table.

    Accepted layouts use an explicit ``species`` or ``taxon`` column or
    a named taxon index. If both axes are supplied, they must identify the
    same taxa in the same row order. An unnamed permutation of zero-based
    integer positions, including decimal-string positions, and an unnamed
    RangeIndex are treated as row indexes when an explicit taxon column is
    present. Returned columns
    are lower-case and rows are aligned to ``taxa`` when supplied.
    """
    table = frame(params, "params")
    table.columns = [str(column).strip().lower() for column in table.columns]
    if table.columns.has_duplicates:
        raise ValidationError("params contains duplicate normalized column names")
    required = {"fallspeed", "ppe", "ppe.error"}
    taxon_columns = [column for column in ("species", "taxon") if column in table]
    if len(taxon_columns) > 1:
        raise ValidationError("params contains multiple taxon identity columns")
    index_values = table.index.tolist()
    default_index = table.index.name is None and (
        isinstance(table.index, pd.RangeIndex)
        or (
            all(type(value) is int for value in index_values)
            and set(index_values) == set(range(len(table)))
        )
        or (
            all(type(value) is str for value in index_values)
            and set(index_values) == {str(i) for i in range(len(table))}
        )
    )
    if not taxon_columns and table.index.name is None:
        raise ValidationError(
            "params taxon identity is ambiguous: use a species or taxon column or a named index"
        )
    if taxon_columns:
        column = taxon_columns[0]
        if not default_index and _taxon_labels(table.index) != _taxon_labels(
            table[column]
        ):
            raise ValidationError("params taxon column conflicts with its index")
        table = table.set_index(column)
    _require_present_taxon_labels(table.index)
    table.index = table.index.map(str)
    _require_present_taxon_labels(table.index)
    if table.index.has_duplicates:
        raise ValidationError("params contains duplicate taxon names")

    missing_columns = required - set(table.columns)
    if missing_columns:
        raise ValidationError(
            f"params is missing required columns: {sorted(missing_columns)}"
        )

    if taxa is not None:
        requested = _taxon_labels(taxa)
        missing_taxa = sorted(set(requested) - set(table.index))
        if missing_taxa:
            raise ValidationError(f"params is missing taxa: {missing_taxa}")
        table = table.loc[requested]

    validate_fall_speeds(
        table["fallspeed"].to_numpy(),
        fall_speed_profile,
        distance_weighting,
    )
    vector(table["ppe"], "ppe", positive=True)
    vector(table["ppe.error"], "ppe.error", nonnegative=True)
    return table


def _refuse_lost_pollen_support(values: object, name: str) -> None:
    """Inspect known source scalars without reconverting opaque numeric objects."""
    pending: list[Iterator[object]] = [iter((values,))]
    while pending:
        try:
            value = next(pending[-1])
        except StopIteration:
            pending.pop()
            continue
        if isinstance(value, (list, tuple)) and type(value) in (list, tuple):
            pending.append(iter(value))
            continue
        if isinstance(value, np.ndarray) and type(value) is np.ndarray:
            pending.append(iter(value.flat))
            continue
        if isinstance(value, np.ma.MaskedArray) and type(value) is np.ma.MaskedArray:
            pending.append(iter(value.data.flat))
            continue
        if isinstance(value, (pd.Series, pd.DataFrame)) and type(value) in (
            pd.Series,
            pd.DataFrame,
        ):
            pending.append(iter(value.to_numpy(dtype=object).flat))
            continue
        if (
            isinstance(value, (str, bytes, Decimal, Fraction, np.floating))
            and (
                type(value) in (str, bytes, np.str_, np.bytes_, Decimal, Fraction)
                or isinstance(value, np.floating)
                and type(value) is value.dtype.type
            )
            and float(value) == 0
        ):
            finite_number(value, name)


def _refuse_inexact_integer_counts(
    values: Iterable[object], name: str, *, kind: str = "count"
) -> None:
    """Refuse integer sample values changed by binary64 conversion."""
    for value in values:
        if type(value) in (str, bytes, np.str_, np.bytes_, Decimal):
            try:
                if isinstance(value, Decimal):
                    decimal_value = value
                elif isinstance(value, bytes):
                    decimal_value = Decimal(value.decode("ascii"))
                else:
                    assert isinstance(value, str)
                    decimal_value = Decimal(value)
                if (
                    decimal_value.is_finite()
                    and decimal_value == decimal_value.to_integral_value()
                    and (decimal_value.is_zero() or decimal_value.adjusted() <= 308)
                ):
                    value = int(decimal_value)
            except (InvalidOperation, TypeError, ValueError, UnicodeDecodeError):
                pass
        elif type(value) is Fraction and value.denominator == 1:
            value = value.numerator
        if (isinstance(value, int) and not isinstance(value, bool)) or (
            isinstance(value, np.integer) and type(value) is value.dtype.type
        ):
            number = int.__int__(value) if isinstance(value, int) else int(value)
            try:
                trusted_conversion = not isinstance(value, int) or (
                    type(value).__float__ is int.__float__
                )
                exact = trusted_conversion and int(float(number)) == number
            except (OverflowError, ValueError):
                exact = False
            if not exact:
                raise ValidationError(
                    f"{name} integer {kind} is not exactly representable as a float"
                )


def _admit_sample_scalars(values: Iterable[object], name: str) -> None:
    """Require scalar types whose original numeric value can be inspected."""
    for value in values:
        if isinstance(value, (bool, np.bool_)):
            raise ValidationError(f"{name} must contain numbers, excluding booleans")
        if type(value) in (int, float, str, bytes, Decimal, Fraction):
            continue
        if (
            isinstance(value, (np.integer, np.floating, np.str_, np.bytes_))
            and type(value) is value.dtype.type
        ):
            continue
        if isinstance(value, int):
            raise ValidationError(f"{name} integer is not exactly representable")
        raise ValidationError(f"{name} contains an unsupported numeric scalar type")


def sample_counts(
    frame_or_vector: pd.DataFrame | pd.Series | Sequence[object] | np.ndarray,
    name: str = "pollen",
) -> tuple[np.ndarray, list[str], float]:
    """Extract one age/depth-prefixed pollen sample.

    Data frames preserve taxon column labels; series and other ordered
    iterables use positional taxon identities. Text and mappings are not
    sample containers, even when their characters or keys are numeric.
    Scalars may be built-in integers, floats, numeric text or bytes, Decimal,
    Fraction, or native NumPy integer, floating and text scalars. Opaque
    float-convertible objects are refused because their source precision and
    sign cannot be established. Nonzero values lost to binary64 zero and
    integer counts changed by conversion are refused. Boolean, complex,
    nonfinite and negative count values are not admitted.
    Returns ``(counts, taxa, sample_coordinate)``.
    """
    if isinstance(frame_or_vector, pd.DataFrame):
        _require_present_taxon_labels(frame_or_vector.columns[1:])
        table = frame(frame_or_vector, name)
        if len(table) != 1 or len(table.columns) < 2:
            raise ValidationError(
                f"{name} must contain exactly one row, one coordinate column, "
                "and at least one taxon"
            )
        source_counts = _snapshot_scalar_arrays(
            table.iloc[:, 1:].to_numpy(dtype=object).reshape(-1).tolist(), name
        )
        source_coordinate = _snapshot_scalar_arrays([table.iat[0, 0]], name)[0]
        _admit_sample_scalars(source_counts, name)
        _admit_sample_scalars([source_coordinate], f"{name} coordinate")
        _refuse_inexact_integer_counts(source_counts, name)
        _refuse_inexact_integer_counts(
            [source_coordinate], f"{name} coordinate", kind="coordinate"
        )
        taxa = _taxon_labels(table.columns[1:])
        coordinate = finite_number(source_coordinate, f"{name} coordinate")
        counts = vector(source_counts, name, nonnegative=True)
        if np.any(counts == 0):
            _refuse_lost_pollen_support(source_counts, name)
    else:
        if isinstance(
            frame_or_vector, (str, bytes, bytearray, memoryview, Mapping, Set)
        ):
            raise ValidationError(
                f"{name} must be an ordered sample, not text, bytes, a mapping or a set"
            )
        source_vector: Any
        if isinstance(frame_or_vector, np.ndarray):
            source_vector = frame_or_vector.copy()
            if source_vector.ndim == 1 and source_vector.dtype.kind == "O":
                _reject_masked_values(source_vector, name)
                source_vector = _snapshot_scalar_arrays(source_vector.tolist(), name)
        elif isinstance(frame_or_vector, pd.Series):
            source_vector = _snapshot_scalar_arrays(frame_or_vector.tolist(), name)
        else:
            try:
                source_vector = _snapshot_scalar_arrays(list(frame_or_vector), name)
            except TypeError:
                raise ValidationError(
                    f"{name} must be a non-empty one-dimensional vector"
                ) from None
        if not isinstance(source_vector, np.ndarray) or source_vector.ndim == 1:
            _admit_sample_scalars(source_vector, name)
            _refuse_inexact_integer_counts(
                source_vector[:1], f"{name} coordinate", kind="coordinate"
            )
            _refuse_inexact_integer_counts(source_vector[1:], name)
        values = vector(source_vector, name)
        if len(values) < 2:
            raise ValidationError(
                f"{name} must contain a coordinate and at least one taxon"
            )
        coordinate = finite_number(values[0], f"{name} coordinate")
        if coordinate == 0:
            _refuse_lost_pollen_support(source_vector[:1], f"{name} coordinate")
        counts = vector(values[1:], name, nonnegative=True)
        if np.any(counts == 0):
            _refuse_lost_pollen_support(source_vector[1:], name)
        taxa = [f"taxon_{index + 1}" for index in range(len(counts))]
    if not np.any(counts > 0):
        raise ValidationError(f"{name} has zero total pollen")
    return counts, taxa, coordinate


def rng_from(
    rng: None | int | np.integer | np.random.Generator = None,
) -> np.random.Generator:
    """Return an explicit NumPy random generator."""
    if isinstance(rng, np.random.Generator):
        return rng
    return np.random.default_rng(rng)


def ensure_same_taxa(*tables: pd.DataFrame) -> list[str]:
    """Require identical taxon columns after the first metadata column."""
    if not tables:
        raise ValidationError("At least one pollen table is required")
    taxa = _taxon_labels(tables[0].columns[1:])
    for table in tables[1:]:
        other = _taxon_labels(table.columns[1:])
        if other != taxa:
            raise ValidationError(
                "Pollen tables must contain the same taxa in the same order"
            )
    return taxa
