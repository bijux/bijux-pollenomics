"""Shadow SEAD native ordering with the compiled finite calendar checker."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from fractions import Fraction
import hashlib
import json
from math import lcm
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.normalization.chronology_policy import (
    native_interval_orientation,
    sead_claim_age_policy,
)

RETAINED_SHA256 = "8699d529912a90affd546b6a357fca1015fe2dda81621667286e6e95c537a470"
ROOT = Path(__file__).resolve().parents[5]


def _exact_decimal(value: object) -> Fraction:
    """Mirror the native consumer's decimal interpretation within finite bounds."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("unsupported source endpoint")
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as error:
        raise ValueError("invalid source endpoint") from error
    exponent = number.as_tuple().exponent
    if (
        not number.is_finite()
        or not isinstance(exponent, int)
        or abs(exponent) > 1000
        or len(number.as_tuple().digits) > 1000
    ):
        raise ValueError("source endpoint exceeds checker encoding bounds")
    return Fraction(number)


def _request(row: dict[str, object], system: int) -> dict[str, Any]:
    first, last = (_exact_decimal(row[field]) for field in ("low_value", "high_value"))
    scale = lcm(first.denominator, last.denominator)
    return {
        "system": system,
        "scale": scale,
        "first": int(first * scale),
        "last": int(last * scale),
        "reported": native_interval_orientation("dating_range", row),
    }


def test_decimal_bridge_refuses_unsupported_values_without_narrowing() -> None:
    assert _exact_decimal(2**53 + 1) == Fraction(2**53 + 1)
    assert _exact_decimal("1801.125") == Fraction(14409, 8)
    unsupported: tuple[object, ...] = (
        True,
        None,
        float("inf"),
        "nan",
        "1e-1001",
        [],
        {},
    )
    for value in unsupported:
        with pytest.raises(ValueError):
            _exact_decimal(value)


def test_compiled_calendar_order_matches_sead_consumer() -> None:
    selected = os.environ.get("BIJUX_LRA_NATIVE_CALENDAR_ORDER_CHECKER")
    if selected is None:
        pytest.skip("Compiled native calendar checker was not selected")
    checker = Path(selected)

    def check(payload: dict[str, Any], expected: bool) -> None:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (result.returncode, result.stdout) == (
            (0, b"accepted\n") if expected else (1, b"rejected\n")
        )

    for system, name in ((0, "AD"), (1, "BCE"), (2, "cal BP")):
        for first, last in (
            (1801, 1805),
            (1805, 1801),
            (1801, 1801),
            ("1801.125", "1801.25"),
        ):
            row: dict[str, object] = {
                "age_type": name,
                "low_value": first,
                "high_value": last,
            }
            payload = _request(row, system)
            check(payload, True)
            incorrect = (
                "point" if payload["reported"] != "point" else "older_to_younger"
            )
            check({**payload, "reported": incorrect}, False)
    for label in ("From", "From ca.", "To", ">"):
        row = {
            "age_type": "AD",
            "low_value": 1801,
            "high_value": None,
            "uncertainty_label": label,
        }
        assert native_interval_orientation("dating_range", row) == "unavailable"
        with pytest.raises(ValueError, match="unsupported source endpoint"):
            _request(row, 0)
    check(
        {
            "system": 0,
            "scale": 0,
            "first": 1,
            "last": 2,
            "reported": "older_to_younger",
        },
        False,
    )

    source = Path(
        os.environ.get(
            "BIJUX_SEAD_ORIENTATION_SOURCE",
            ROOT / "data/sead/normalized/chronology_claims.json",
        )
    )
    raw = source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == RETAINED_SHA256
    bundle = json.loads(raw)
    claim = next(
        item
        for item in bundle["claims"]
        if item["claim_type"] == "dating_range" and item["source_record_id"] == "382"
    )
    row = claim["source_age_value"]
    assert (row["low_value"], row["high_value"]) == (1801, 1805)
    assert (claim["younger_bp"], claim["older_bp"]) == (145, 149)
    assert (
        sead_claim_age_policy("dating_range", row, bounded=True, source_limits=True)[
            "comparability_status"
        ]
        == "comparable"
    )
    payload = _request(row, 0)
    assert payload["reported"] == "older_to_younger"
    check(payload, True)
    check({**payload, "reported": "younger_to_older"}, False)
