"""Native-shaped energy, conditional normalization and source anchor."""

import csv
from hashlib import sha256
import io
import math
import os
from pathlib import Path
import subprocess
import tarfile

import pytest
from scipy.integrate import quad
from scipy.stats import t

from bijux_pollenomics_dev.lra_validation.bacon_energy.energy import (
    PROTOCOL,
    RBACON_SHA256,
    anchor_uniform_conditional_density,
    determination_energy,
    load_surface_anchor,
)


def test_measurement_law_normalization_and_parameter_changes() -> None:
    for a, b, variance in ((3.0, 4.0, 900.0), (0.75, 2.0, 25.0), (2.0, 7.0, 225.0)):
        law = determination_energy(observed=12.0, mean=3.0, variance=variance, a=a, b=b)
        assert law.normalized_log_measurement_density == pytest.approx(
            t.logpdf(12.0, df=2 * a, loc=3.0, scale=math.sqrt(b * variance / a)),
            abs=2e-14,
        )
        integral, error = quad(
            lambda x, variance=variance, a=a, b=b: math.exp(
                determination_energy(
                    observed=x, mean=3.0, variance=variance, a=a, b=b
                ).normalized_log_measurement_density
            ),
            -math.inf,
            math.inf,
        )
        assert integral == pytest.approx(1.0, abs=max(error * 4, 1e-9))
    assert (
        determination_energy(
            observed=0.0, mean=0.0, variance=1.0, a=0.75, b=2.0
        ).variance_years_squared
        is None
    )
    for values in ((0.0, 1.0, 1.0), (1.0, 0.0, 1.0), (1.0, 1.0, -1.0)):
        with pytest.raises(ValueError):
            determination_energy(
                observed=0.0, mean=0.0, variance=values[0], a=values[1], b=values[2]
            )


def test_retained_surface_is_an_assumption_and_not_an_extra_measurement(
    tmp_path: Path,
) -> None:
    root = Path(__file__).resolve().parents[5]
    anchor = load_surface_anchor(root)
    assert (
        anchor.source_version,
        anchor.depth_cm,
        anchor.age_cal_bp,
        anchor.error_argument_years,
    ) == ("4.0.2", 648.0, -52.0, 30.0)
    assert "assumption" in anchor.status and "not seventh" in anchor.status
    assert (
        anchor.radiocarbon_control_count == 6
        and "not measured" in anchor.bottom_pseudo_role
    )
    law = determination_energy(
        observed=anchor.age_cal_bp,
        mean=anchor.age_cal_bp,
        variance=anchor.error_argument_years**2,
        a=anchor.shape_a,
        b=anchor.rate_b,
    )
    assert law.degrees_of_freedom == 6 and law.scale_years == pytest.approx(
        math.sqrt(1200)
    )
    assert law.variance_years_squared == 1800
    center = anchor_uniform_conditional_density(anchor, anchor.age_cal_bp)
    assert center > anchor_uniform_conditional_density(anchor, anchor.age_cal_bp + 30)
    assert center > 0
    with pytest.raises(ValueError, match="support"):
        anchor_uniform_conditional_density(anchor, anchor.lower_cal_bp - 1)
    with pytest.raises(ValueError, match="support"):
        anchor_uniform_conditional_density(anchor, 10**1000)
    with pytest.raises(ValueError, match="numerically unresolved"):
        determination_energy(observed=10**1000, mean=0, variance=1, a=3, b=4)
    changed = tmp_path / PROTOCOL
    changed.parent.mkdir(parents=True)
    changed.write_bytes((root / PROTOCOL).read_bytes() + b" ")
    with pytest.raises(ValueError, match="protocol identity"):
        load_surface_anchor(tmp_path)


def test_varying_variance_changes_the_measurement_normalizer() -> None:
    first = determination_energy(observed=4.0, mean=2.0, variance=9.0, a=3.0, b=4.0)
    second = determination_energy(observed=4.0, mean=2.0, variance=36.0, a=3.0, b=4.0)
    assert (
        second.log_measurement_normalizer - first.log_measurement_normalizer
        == pytest.approx(-math.log(2))
    )
    assert second.energy != first.energy


def test_optional_pinned_native_calendar_energy(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_age_support.abborrtjarnen_bacon.inputs import (
        CURVE_SHA256,
    )

    path = os.environ.get("BIJUX_RBACON_SOURCE_ARCHIVE")
    curve_path = os.environ.get("BIJUX_INTCAL20_CURVE")
    if path is None or curve_path is None:
        pytest.skip("Pinned public rbacon archive and IntCal20 curve not supplied")
    archive = Path(path).read_bytes()
    assert sha256(archive).hexdigest() == RBACON_SHA256
    source = tmp_path / "source"
    source.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar.getmembers():
            member_path = Path(member.name)
            if (
                member.isfile()
                and member_path.parent.as_posix() == "rbacon/src"
                and member_path.suffix in {".h", ".cpp"}
            ):
                member_stream = tar.extractfile(member)
                assert member_stream is not None
                (source / member_path.name).write_bytes(member_stream.read())
    cache = tmp_path / "compile"
    cache.mkdir()
    output = tmp_path / "energy.csv"
    curve_output = tmp_path / "curve-energy.csv"
    curve = tmp_path / "curve"
    curve.mkdir()
    curve_raw = Path(curve_path).read_bytes()
    assert sha256(curve_raw).hexdigest() == CURVE_SHA256
    (curve / "3Col_intcal20.14C").write_bytes(curve_raw)
    here = Path(__file__).parent
    environment = {**os.environ, "TMPDIR": str(tmp_path)}
    subprocess.run(
        [
            "Rscript",
            str(here / "native_energy_observer.R"),
            str(source),
            str(here / "native_energy_observer.cpp"),
            str(cache),
            str(output),
            str(curve),
            str(curve_output),
        ],
        env=environment,
        check=True,
        capture_output=True,
        timeout=180,
    )
    with output.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 4
    for row in rows:
        age = float(row["age"])
        for name, error, a, b in (("base", 30, 3, 4), ("changed", 15, 2, 7)):
            expected = determination_energy(
                observed=-52, mean=age, variance=error**2, a=a, b=b
            ).energy
            assert float(row[name]) == pytest.approx(expected, abs=1e-12)

    with curve_output.open(newline="") as stream:
        curve_rows = list(csv.DictReader(stream))
    assert len(curve_rows) == 3
    normalizers = []
    for row in curve_rows:
        variance = 35**2 + float(row["sigma"]) ** 2
        law = determination_energy(
            observed=8000, mean=float(row["mean"]), variance=variance, a=3, b=4
        )
        assert float(row["energy"]) == pytest.approx(law.energy, abs=1e-12)
        normalizers.append(law.log_measurement_normalizer)
    assert len(set(normalizers)) > 1
