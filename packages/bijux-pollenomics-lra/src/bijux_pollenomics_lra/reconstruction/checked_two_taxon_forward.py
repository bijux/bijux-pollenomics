"""Exact binary64 one-ring, two-taxon forward calculation for opt-in studies."""

from fractions import Fraction
import math

import numpy as np

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.results import ForwardResult

PROFILE = "exact-binary64-one-ring-two-taxon-forward.v1"


def _items(value: object, name: str, size: int) -> list[object]:
    if not (type(value) is list or type(value) is tuple) or len(value) != size:
        raise ValidationError(f"{name} requires exactly {size} ordinary values")
    return list(value)


def _number(value: object, name: str) -> float:
    if not (type(value) is int or type(value) is float) or (
        type(value) is int and value.bit_length() > 1024
    ):
        raise ValidationError(f"{name} requires an ordinary binary64-compatible number")
    try:
        converted = float(value)
    except OverflowError as exc:
        raise ValidationError(f"{name} is not representable") from exc
    if not math.isfinite(converted) or (type(value) is int and int(converted) != value):
        raise ValidationError(f"{name} is not representable")
    return converted


def _represented(value: Fraction, name: str) -> float:
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValidationError(
            f"{name} is unrepresentable", reason_code="checked_forward_unrepresentable"
        ) from exc
    if not math.isfinite(result) or (value > 0 and result == 0):
        raise ValidationError(
            f"{name} is unrepresentable", reason_code="checked_forward_unrepresentable"
        )
    return result


def checked_two_taxon_forward(
    local_cover: object,
    regional_deposition: object,
    local_k: object,
    terrestrial_fraction: object,
    ppe: object,
) -> ForwardResult:
    """Round exact nonnegative binary64 products; refuse unrepresentable support.

    This narrow profile admits two taxa and one ring, with bounded ordinary
    float/integer inputs. It certifies neither the inputs nor upstream stages.
    """
    c = [_number(v, "local_cover") for v in _items(local_cover, "local_cover", 2)]
    r = [
        _number(v, "regional_deposition")
        for v in _items(regional_deposition, "regional_deposition", 2)
    ]
    rows = _items(local_k, "local_k", 1)
    k = [_number(v, "local_k") for v in _items(rows[0], "local_k row", 2)]
    f = _number(
        _items(terrestrial_fraction, "terrestrial_fraction", 1)[0],
        "terrestrial_fraction",
    )
    p = [_number(v, "ppe") for v in _items(ppe, "ppe", 2)]
    if any(v < 0 for v in (*c, *r, *k, f)) or any(v <= 0 for v in p) or f > 1:
        raise ValidationError("Forward inputs violate nonnegative or PPE bounds")
    if not math.isclose(sum(c), 1.0, rel_tol=0, abs_tol=1e-12):
        raise ValidationError("local_cover must sum to one")
    cf, rf, kf, pf = ([Fraction.from_float(v) for v in axis] for axis in (c, r, k, p))
    ff = Fraction.from_float(f)
    local = [cf[i] * kf[i] * ff * pf[i] for i in range(2)]
    total = [local[i] + rf[i] for i in range(2)]
    mass = sum(total)
    if mass <= 0:
        raise ValidationError("Forward deposition has zero total mass")
    local_float = [_represented(v, "local deposition") for v in local]
    total_float = [_represented(v, "total deposition") for v in total]
    pollen = [_represented(v / mass, "pollen fraction") for v in total]
    return ForwardResult(
        pollen_fraction=np.array(pollen),
        local_deposition=np.array(local_float),
        regional_deposition=np.array(r),
        total_deposition=np.array(total_float),
        method_profile=PROFILE,
    )
