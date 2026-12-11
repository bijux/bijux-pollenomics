"""Compare retained percentage witnesses with the compiled interval checker."""

from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.rounding_correspondence import (
    inspect,
)

ROOT = Path(__file__).resolve().parents[6]


def test_retained_rounding_and_boundaries() -> None:
    """Check retained axes, exact ties, units and adjacent interval values."""
    selected = os.environ.get("BIJUX_LRA_REVEALS_NEAREST_EVEN_CHECKER")
    if selected is None:
        pytest.skip("Compiled nearest-even checker was not selected")
    checker = Path(selected)

    def check_payload(payload: object) -> bool:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        outcome = (result.returncode, result.stdout)
        assert outcome in ((0, b"nearest-even-accepted\n"), (1, b"rejected\n"))
        return outcome[0] == 0

    def check(value: Fraction, thousandths: int, units: str = "percent") -> bool:
        return check_payload(
            {
                "numerator": value.numerator,
                "denominator": value.denominator,
                "thousandths": thousandths,
                "units": units,
            }
        )

    rows = inspect(ROOT)
    assert [row["taxon"] for row in rows] == ["Betula", "Fraxinus", "Ulmus"]
    for row in rows:
        scaled = row["emitted_percent"] * 1000
        assert scaled.denominator == 1
        for axis in ("ideal_percent", "represented_percent"):
            assert check(row[axis], scaled.numerator)
            assert not check(row[axis], scaled.numerator + 1)
            assert not check(row[axis], scaled.numerator, "fraction")
    assert check(Fraction(1, 2000), 0)
    assert not check(Fraction(1, 2000), 1)
    assert not check(Fraction(3, 2000), 1)
    assert check(Fraction(3, 2000), 2)
    assert check(Fraction(4999, 10000000), 0)
    assert check(Fraction(5001, 10000000), 1)
    assert not check(Fraction(101), 100000)
    assert not check_payload(
        {"numerator": 0, "denominator": 0, "thousandths": 0, "units": "percent"}
    )
    assert not check_payload(
        {"numerator": True, "denominator": 1, "thousandths": 0, "units": "percent"}
    )
    assert not check_payload({"numerator": 0})
