"""Optional observer of hash-pinned upstream native code and curve bytes."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
import io
import math
import os
from pathlib import Path
import subprocess
import tarfile

import pytest

from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.intcal_bracketing import (
    CurveRow,
    load_pinned_intcal20,
)

SOURCE_SHA = "be84e057411fde7bfad86af9f1148285ca10adf64af18331a08703ed8f95aa42"


def test_pinned_native_curve_against_brackets(tmp_path: Path) -> None:
    source_path = os.environ.get("BIJUX_RBACON_SOURCE_ARCHIVE")
    curve_path = os.environ.get("BIJUX_INTCAL20_CURVE")
    if source_path is None or curve_path is None:
        pytest.skip("Pinned public rbacon archive and IntCal20 curve not supplied")
    archive = Path(source_path).read_bytes()
    assert hashlib.sha256(archive).hexdigest() == SOURCE_SHA
    curve = load_pinned_intcal20(Path(curve_path))
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar.getmembers():
            name = Path(member.name)
            if (
                member.isfile()
                and name.parent.as_posix() == "rbacon/src"
                and name.suffix in {".h", ".cpp"}
            ):
                member_file = tar.extractfile(member)
                assert member_file is not None
                (source_dir / name.name).write_bytes(member_file.read())
    source_curve = Path(curve_path).read_bytes()
    original_dir, changed_dir, cache = (
        tmp_path / name for name in ("original", "changed", "cache")
    )
    for directory in (original_dir, changed_dir, cache):
        directory.mkdir()
    (original_dir / "3Col_intcal20.14C").write_bytes(source_curve)
    lines = source_curve.decode("ascii").splitlines()
    matches = [i for i, line in enumerate(lines) if line.split()[0] == "8810"]
    assert len(matches) == 1
    i = matches[0]
    age_token, mean_token, sigma_token = lines[i].split()
    lines[i] = f"{age_token} {int(mean_token) + 100} {sigma_token}"
    (changed_dir / "3Col_intcal20.14C").write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="pinned"):
        load_pinned_intcal20(changed_dir / "3Col_intcal20.14C")
    here = Path(__file__).parent
    result_path = tmp_path / "native.csv"
    env = {**os.environ, "TMPDIR": str(tmp_path)}
    subprocess.run(
        [
            "Rscript",
            str(here / "intcal_native_observer.R"),
            str(source_dir),
            str(here / "intcal_native_observer.cpp"),
            str(cache),
            str(original_dir),
            str(changed_dir),
            str(result_path),
        ],
        env=env,
        check=True,
        capture_output=True,
        timeout=180,
    )
    with result_path.open() as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 4021
    for row in rows[:2001]:
        expected = curve.interpolate(Fraction(row["age"]))
        assert float(row["mean"]) == float(expected.mean)
        assert float(row["sigma"]) == float(expected.uncertainty)
    different = 0
    for row in rows[2001:4001]:
        expected = curve.interpolate(Fraction(row["age"]))
        ratio = expected.student_t_residual_ratio(Fraction(8000), Fraction(35))
        bracket_energy = 3.5 * math.log(4 + 0.5 * float(ratio))
        different += abs(float(row["energy"]) - bracket_energy) > 1e-10
    assert different == 1919
    witness = [
        next(row for row in rows if row["age"] == age) for age in ("8817.5", "8822.5")
    ]

    def exact_native_ratio(row: dict[str, str]) -> Fraction:
        mean, sigma = Fraction(row["mean"]), Fraction(row["sigma"])
        return (Fraction(8000) - mean) ** 2 / (Fraction(35) ** 2 + sigma**2)

    native_ratios = [exact_native_ratio(row) for row in witness]
    bracket_ratios = [
        curve.interpolate(Fraction(row["age"])).student_t_residual_ratio(
            Fraction(8000), Fraction(35)
        )
        for row in witness
    ]
    assert native_ratios == [Fraction(1, 1625), Fraction(1, 1666)]
    assert bracket_ratios == [Fraction(9, 1666), Fraction(25, 1666)]
    assert native_ratios[0] > native_ratios[1] and bracket_ratios[0] < bracket_ratios[1]
    for row in rows[4001:]:
        mean, sigma = _native_boundary_reference(float(row["age"]), curve.rows)
        assert float(row["mean"]) == pytest.approx(mean, abs=1e-9)
        assert float(row["sigma"]) == pytest.approx(sigma, abs=1e-9)
        expected_energy = 3.5 * math.log(
            4 + 0.5 * (8000 - mean) ** 2 / (35**2 + sigma**2)
        )
        assert float(row["energy"]) == pytest.approx(expected_energy, abs=1e-12)
    near = next(
        row for row in rows[4001:] if abs(float(row["age"]) - 14999.999999) < 1e-9
    )
    expected = curve.interpolate(Fraction(near["age"]))
    assert abs(float(near["mean"]) - float(expected.mean)) > 1.99
    assert abs(float(near["sigma"]) - float(expected.uncertainty)) > 0.99


def _native_boundary_reference(
    age: float, rows: tuple[CurveRow, ...]
) -> tuple[float, float]:
    """Independent observer of the source's row selection and branch tolerance."""

    def gt(value: float, boundary: float) -> bool:
        exponent = math.frexp(max(abs(value), abs(boundary)))[1]
        return value - boundary > math.ldexp(1e-11, exponent)

    if not gt(age, 5000):
        index, width = math.floor(age), 1
    elif not gt(age, 15000):
        index, width = 4999 + math.floor((age - 5000) / 5), 5
    elif not gt(age, 25000):
        index, width = 7000 + math.floor((age - 15000) / 10), 10
    elif not gt(age, 50000):
        index, width = 8000 + math.floor((age - 25000) / 20), 20
    else:
        lower = rows[9250]
        weight = (age - float(lower.age)) / (100000 - float(lower.age))
        return (
            float(lower.mean) + weight * (95840 - float(lower.mean)),
            float(lower.uncertainty) + weight * (10000 - float(lower.uncertainty)),
        )
    lower, upper = rows[index : index + 2]
    weight = (age - float(lower.age)) / width
    return (
        float(lower.mean) + weight * (float(upper.mean) - float(lower.mean)),
        float(lower.uncertainty)
        + weight * (float(upper.uncertainty) - float(lower.uncertainty)),
    )
