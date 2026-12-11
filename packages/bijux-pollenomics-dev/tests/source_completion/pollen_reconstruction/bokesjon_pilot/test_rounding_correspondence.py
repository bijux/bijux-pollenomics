"""Check exact rounding witnesses against retained and current consumers."""

from fractions import Fraction
from pathlib import Path
import shutil

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.rounding_correspondence import (
    PINS,
    inspect,
    nearest_even_thousandth,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

ROOT = Path(__file__).resolve().parents[6]


def test_retained_serialization_matches_both_witnesses() -> None:
    result = inspect(ROOT)
    assert [row["taxon"] for row in result] == ["Betula", "Fraxinus", "Ulmus"]
    for row in result:
        assert row["emitted_percent"] == row["ideal_nearest_even"]
        assert row["emitted_percent"] == row["represented_nearest_even"]
        assert row["emitted_percent"] == row["current_source_rounding"]


def test_exact_ties_boundaries_and_source_binary64_difference() -> None:
    tie = Fraction(1, 2000)
    assert nearest_even_thousandth(tie) == 0
    assert nearest_even_thousandth(Fraction(3, 2000)) == Fraction(2, 1000)
    assert nearest_even_thousandth(tie - Fraction(1, 10**20)) == 0
    assert nearest_even_thousandth(tie + Fraction(1, 10**20)) == Fraction(1, 1000)
    raw = reveals_cover([1, 199999], [1, 1], [1, 1], round_digits=None)
    rounded = reveals_cover([1, 199999], [1, 1], [1, 1])
    assert Fraction.from_float(float(raw[0])) > tie
    assert nearest_even_thousandth(Fraction.from_float(float(raw[0]))) == Fraction(
        1, 1000
    )
    assert rounded[0] == 0.0
    assert np.isfinite(raw).all()


@pytest.mark.parametrize("value", [Fraction(-1), Fraction(101)])
def test_percentage_units_refuse_invalid_range(value: Fraction) -> None:
    with pytest.raises(ValueError, match="0–100"):
        nearest_even_thousandth(value)


@pytest.mark.parametrize("name", list(PINS))
def test_changed_saved_input_or_serialized_result_is_refused(
    tmp_path: Path, name: str
) -> None:
    relative = Path(
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals"
    )
    for filename in PINS:
        source = ROOT / relative / filename
        target = tmp_path / relative / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    damaged = tmp_path / relative / name
    damaged.write_bytes(damaged.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="source identity differs"):
        inspect(tmp_path)
