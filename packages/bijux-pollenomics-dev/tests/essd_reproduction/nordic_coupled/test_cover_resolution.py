"""Exercise the published Nordic counting context and reject substituted evidence."""

from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import pytest

from bijux_pollenomics_dev.essd_reproduction.nordic_coupled.cover_resolution import (
    replay,
)

ROOT = Path(__file__).resolve().parents[5]


def test_retained_nordic_counting_resolution() -> None:
    result = replay(ROOT)
    assert result["total_count"] == 192
    assert (
        Fraction("0.35124920")
        < result["minimum_equal_weight_error"]
        < Fraction("0.35124921")
    )
    assert 0.315781 < result["affinity_error_lower_bound"] < 0.315783
    assert (
        result["absolute_cover_error_lower_bound"]
        == result["minimum_equal_weight_error"] / 20
    )
    p, q = result["pollen_probabilities"]
    with localcontext() as context:
        context.prec = 70
        x, y = (Decimal(f.numerator) / Decimal(f.denominator) for f in (p, q))
        affinity = ((x * y).sqrt() + ((1 - x) * (1 - y)).sqrt()) ** 192
        lower, upper = map(Decimal.from_float, result["affinity_bounds"])
        assert lower <= affinity <= upper


def test_retained_context_cannot_be_replaced(tmp_path: Path) -> None:
    relative = "reports/science/pollen-reconstruction/nordic-coupled-workflow/love-counting-uncertainty.json"
    destination = tmp_path / relative
    destination.parent.mkdir(parents=True)
    destination.write_bytes(
        (ROOT / relative).read_bytes().replace(b'"151"', b'"150"') + b" "
    )
    with pytest.raises(ValueError, match="identity differs"):
        replay(tmp_path)
