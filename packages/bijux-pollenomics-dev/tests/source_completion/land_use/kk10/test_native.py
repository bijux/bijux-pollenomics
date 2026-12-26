"""Controls for native KK10 source qualification."""

import os
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.land_use.kk10 import native as kk10


def axes() -> tuple[
    np.ndarray[Any, Any],
    np.ndarray[Any, Any],
    np.ndarray[Any, Any],
    np.ndarray[Any, Any],
]:
    return (
        -90 + (np.arange(2160) + 0.5) / 12,
        -180 + (np.arange(4320) + 0.5) / 12,
        np.arange(8000, 99, -1),
        np.r_[np.arange(-6051, 0), np.arange(1, 1851)],
    )


def test_global_axes_require_full_ordered_centers_and_years() -> None:
    lat, lon, bp, year = axes()
    kk10.validate_axes(lat, lon, bp, year)
    for replacement in (lat[::-1], lat + 1 / 12):
        with pytest.raises(AssertionError):
            kk10.validate_axes(replacement, lon, bp, year)
    bp[100] = bp[99]
    with pytest.raises(AssertionError):
        kk10.validate_axes(lat, lon, bp, year)
    valid_bp = axes()[2]
    with pytest.raises(AssertionError):
        kk10.validate_axes(lat, lon, valid_bp[::-1], year)
    skipped = valid_bp.copy()
    skipped[100:] -= 1
    with pytest.raises(AssertionError):
        kk10.validate_axes(lat, lon, skipped, year)
    year[6050] = 0
    with pytest.raises(AssertionError):
        kk10.validate_axes(lat, lon, *axes()[2:3], year)


def test_wrong_source_identity_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "wrong.nc"
    path.write_bytes(b"OpenLand is not the original KK10 archive")
    with pytest.raises(ValueError, match="size or digest"):
        kk10.inspect_source(path)
    monkeypatch.setattr(kk10, "SOURCE_BYTES", path.stat().st_size)
    with pytest.raises(ValueError, match="size or digest"):
        kk10.inspect_source(path)
    path.write_bytes(b"KK10 with a synthetic post-1850 continuation")
    monkeypatch.setattr(kk10, "SOURCE_BYTES", path.stat().st_size)
    with pytest.raises(ValueError, match="size or digest"):
        kk10.inspect_source(path)


def test_bounded_native_fixture_preserves_fill_and_float32_scale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    nc = pytest.importorskip("netCDF4")
    pytest.importorskip("h5py")
    path = tmp_path / "fixture.nc"
    lat, lon, bp, year = axes()
    with nc.Dataset(path, "w", format="NETCDF4") as ds:
        for name, values in (("lat", lat), ("lon", lon), ("time", bp)):
            ds.createDimension(name, len(values))
            variable = ds.createVariable(
                name, "f8" if name in ("lat", "lon") else "i4", (name,)
            )
            variable[:] = values
        ds.createVariable("year", "i4", ("time",))[:] = year
        v = ds.createVariable(
            "land_use",
            "i2",
            ("time", "lat", "lon"),
            fill_value=-32768,
            chunksizes=(1, 216, 336),
            zlib=True,
        )
        v.units = "fraction"
        v.valid_range = np.array([0, 10000], dtype="i2")
        v.scale_factor = np.float32(0.0001)
        v.add_offset = np.float32(0)
        v.set_auto_maskandscale(False)
        lat_i = np.where((lat >= 54) & (lat <= 72))[0]
        lon_i = np.where((lon >= 4) & (lon <= 32))[0]
        for t in (0, 3950):
            v[t, lat_i[0], lon_i[0]] = 2500
    monkeypatch.setattr(kk10, "SOURCE_BYTES", path.stat().st_size)
    monkeypatch.setattr(kk10, "SOURCE_SHA256", kk10.file_digest(path))
    sample = tmp_path / "sample.npz"
    receipt = cast(dict[str, Any], kk10.inspect_source(path, sample))
    with np.load(sample) as retained:
        assert retained["land_use_packed"].shape == (3, 216, 336)
        assert retained["land_use_packed"][0, 0, 0] == 2500
        assert retained["land_use_packed"][0, 0, 1] == -32768
    assert receipt["sample_sha256"] == kk10.file_digest(sample)
    assert [sample["fill_count"] for sample in receipt["samples"]] == [
        216 * 336 - 1,
        216 * 336 - 1,
        216 * 336,
    ]
    assert [sample["packed_max"] for sample in receipt["samples"]] == [2500, 2500, None]
    assert receipt["samples"][2]["packed_min"] is None
    assert receipt["packing"]["scale_float32"] == float(np.float32(0.0001))
    assert receipt["reader"]["owner_sha256"] == kk10.file_digest(Path(kk10.__file__))
    assert receipt["coastal_support"]["state"] == "unresolved"
    assert receipt["axes"]["latitude_intervals_per_180_degrees"] == 2160
    assert (
        receipt["axes"]["catalogue_latitude_span_arcminutes_at_five_minute_spacing"]
        == 10900
    )
    assert (
        "not classified as open water" in receipt["coastal_support"]["fill_semantics"]
    )


def test_publish_receipt_marks_only_completed_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    def inspect(source: Path, sample: Path) -> dict[str, str]:
        sample.write_bytes(b"sample")
        return {"sample_sha256": kk10.file_digest(sample)}

    monkeypatch.setattr(kk10, "inspect_source", inspect)
    out = tmp_path / "result"
    kk10.publish(tmp_path / "source", out)
    receipt = json.loads((out / "receipt.json").read_text())
    assert receipt["sample_sha256"] == kk10.file_digest(out / "sample.npz")
    with pytest.raises(FileExistsError):
        kk10.publish(tmp_path / "source", out)


def test_publish_removes_owned_files_after_interruption(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupt(source: Path, sample: Path) -> None:
        sample.write_bytes(b"incomplete")
        raise KeyboardInterrupt

    monkeypatch.setattr(kk10, "inspect_source", interrupt)
    out = tmp_path / "result"
    with pytest.raises(KeyboardInterrupt):
        kk10.publish(tmp_path / "source", out)
    assert not out.exists()


def test_failed_receipt_promotion_does_not_publish(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def inspect(source: Path, sample: Path) -> dict[str, str]:
        sample.write_bytes(b"sample")
        return {"sample_sha256": kk10.file_digest(sample)}

    def fail(*args: object) -> None:
        raise OSError("receipt promotion failed")

    monkeypatch.setattr(kk10, "inspect_source", inspect)
    monkeypatch.setattr(os, "replace", fail)
    out = tmp_path / "result"
    with pytest.raises(OSError, match="receipt promotion failed"):
        kk10.publish(tmp_path / "source", out)
    assert not out.exists()


def test_decode_preserves_fill_before_scaling_and_rejects_units() -> None:
    raw = np.array([-32768, 0, 5000, 10000], dtype=np.int16)
    decoded = kk10.decode_packed(raw, "fraction")
    assert np.ma.getmaskarray(decoded).tolist() == [True, False, False, False]
    assert decoded[1] == 0
    assert decoded[2] == np.float32(0.5)
    assert decoded[3] == 1
    with pytest.raises(ValueError, match="fraction units"):
        kk10.decode_packed(raw, "percent")
    with pytest.raises(ValueError, match="admitted source domain"):
        kk10.decode_packed(np.array([10001], dtype=np.int16), "fraction")


def test_coastal_denominators_retain_explicit_investigation() -> None:
    from fractions import Fraction

    assert kk10.coastal_denominator_sensitivity(
        Fraction(100), Fraction(60), Fraction(3, 10)
    ) == (Fraction(30), Fraction(18), False)
    assert kk10.coastal_denominator_sensitivity(
        Fraction(100), Fraction(60), Fraction(4, 5)
    ) == (Fraction(80), Fraction(48), True)
    with pytest.raises(ValueError, match="physical domains"):
        kk10.coastal_denominator_sensitivity(Fraction(100), Fraction(101), Fraction(1))


def test_chunk_order_and_interrupted_reader() -> None:
    data = np.arange(2 * 80 * 5, dtype=np.int16).reshape(2, 80, 5)
    expected = data[1, 7:75, 1:4]
    np.testing.assert_array_equal(
        kk10.read_chunked(data, 1, slice(7, 75), slice(1, 4)), expected
    )
    np.testing.assert_array_equal(
        kk10.read_chunked(data, 1, slice(7, 75), slice(1, 4), reverse=True), expected
    )

    class Interrupted:
        def __getitem__(self, key: tuple[int, slice, slice]) -> np.ndarray[Any, Any]:
            if key[1].start >= 39:
                raise OSError("interrupted source read")
            return np.asarray(data[key])

    with pytest.raises(OSError, match="interrupted"):
        kk10.read_chunked(Interrupted(), 1, slice(7, 75), slice(1, 4))
    with pytest.raises(ValueError, match="Strided"):
        kk10.read_chunked(data, 1, slice(7, 75, 2), slice(1, 4))
