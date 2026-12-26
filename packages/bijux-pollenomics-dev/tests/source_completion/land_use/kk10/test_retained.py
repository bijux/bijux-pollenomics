"""Verify retained native KK10 receipt and bounded evidence."""

import hashlib
import json
from pathlib import Path

import numpy as np


def test_retained_nordic_sample_and_receipts_match() -> None:
    root = Path(__file__).resolve().parents[6]
    report = root / "reports/science/swedish-landscape-history/kk10-native"
    receipt = json.loads((report / "native-receipt.json").read_bytes())
    raster = json.loads((report / "raster-check.json").read_bytes())
    sample = report / "nordic-sample.npz"
    assert hashlib.sha256(sample.read_bytes()).hexdigest() == receipt["sample_sha256"]
    owner = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/kk10/native.py"
    )
    assert (
        hashlib.sha256(owner.read_bytes()).hexdigest()
        == receipt["reader"]["owner_sha256"]
    )
    with np.load(sample, allow_pickle=False) as x:
        assert x["land_use_packed"].shape == (3, 216, 336)
        assert x["time_bp"].tolist() == [8000, 4050, 100]
        assert x["land_use_packed"][:, 108, 168].tolist() == [96, 737, 1136]
        assert x["land_use_packed"][:, 168, 108].tolist() == [126, 127, 127]
        assert not np.array_equal(
            x["land_use_packed"][:, 108, 168],
            x["land_use_packed"].transpose(0, 2, 1)[:, 108, 168],
        )
        assert x["land_use_packed"][:, 0, 0].tolist() == [-32768] * 3
        assert float(x["latitude"][108]) == 63.0416666666667
        assert float(x["longitude"][168]) == 18.0416666666667
    assert raster["values_compared"] == 3 * 216 * 336
    raster_owner = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/kk10/raster.py"
    )
    assert (
        raster["reader_owner_sha256"]
        == hashlib.sha256(raster_owner.read_bytes()).hexdigest()
    )
    assert raster["sample_sha256"] == receipt["sample_sha256"]
    assert raster["source_sha256"] == receipt["source"]["sha256"]
    assert raster["native_owner_sha256"] == receipt["reader"]["owner_sha256"]
    assert raster["native_southwest_center"] != raster["gdal_inferred_southwest_center"]
    assert receipt["coastal_support"]["state"] == "unresolved"


def test_retained_annual_window_receipts_bind_reader_and_support() -> None:
    root = Path(__file__).resolve().parents[6]
    report = root / "reports/science/swedish-landscape-history/kk10-native"
    owner = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/kk10/raster.py"
    )
    owner_hash = hashlib.sha256(owner.read_bytes()).hexdigest()
    native = json.loads((report / "native-receipt.json").read_bytes())
    for name, bounds, size, packed_sum in (
        ("window-100-350.json", [100, 350], 250, 280381),
        ("window-350-700.json", [350, 700], 350, 375579),
    ):
        result = json.loads((report / name).read_bytes())
        assert result["reader_owner_sha256"] == owner_hash
        assert result["source_sha256"] == native["source"]["sha256"]
        assert result["native_owner_sha256"] == native["reader"]["owner_sha256"]
        assert result["window_bp_half_open"] == bounds
        assert result["annual_points"] == size
        assert result["native_index"] == [1836, 2376]
        assert result["packed_sum"] == packed_sum
        assert (
            abs(result["mean_fraction"] - packed_sum / size * float(np.float32(0.0001)))
            < 1e-15
        )
