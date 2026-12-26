"""Exercise native time/pixel masks without assuming fill is water."""

import hashlib
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.land_use.native_window_support import (
    _verify_input_hashes,
    count_windows,
)


def test_window_counts_preserve_missing_and_boundary_ownership() -> None:
    bp = np.array([350, 349, 100, 99], dtype=np.int32)
    raw = np.array([[[0, -32768]], [[1, 2]], [[-32768, 3]], [[4, 5]]], dtype=np.int16)
    assert count_windows(bp, raw, ((100, 350), (350, 700), (0, 100))) == [
        (3, 1),
        (1, 1),
        (2, 0),
    ]


def test_native_pixel_and_time_corruption_is_refused() -> None:
    bp = np.array([100, 100], dtype=np.int32)
    raw = np.array([[[1]], [[2]]], dtype=np.int16)
    with pytest.raises(ValueError, match="unique"):
        count_windows(bp, raw, ((100, 350),))
    with pytest.raises(ValueError, match="domain"):
        count_windows(
            np.array([100]), np.array([[[-5]]], dtype=np.int16), ((100, 350),)
        )
    with pytest.raises(ValueError, match="axes"):
        count_windows(np.array([100]), np.array([[1]], dtype=np.int16), ((100, 350),))
    with pytest.raises(ValueError, match="axes"):
        count_windows(
            np.array([100.5]), np.array([[[1]]], dtype=np.int16), ((100, 350),)
        )
    with pytest.raises(ValueError, match="ordered integer"):
        count_windows(np.array([100]), np.array([[[1]]], dtype=np.int16), ((350, 100),))
    with pytest.raises(ValueError, match="ordered integer"):
        count_windows(np.array([100]), np.array([[[1]]], dtype=np.int16), ((100, 100),))
    with pytest.raises(ValueError, match="ordered integer"):
        count_windows(
            np.array([100]),
            np.array([[[1]]], dtype=np.int16),
            ((100, 100.5),),  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("name", ["temporal.py", "grid.geojson"])
def test_changed_temporal_or_grid_input_is_refused(tmp_path: Path, name: str) -> None:
    path = tmp_path / name
    path.write_bytes(b"original")
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest()}
    _verify_input_hashes(tmp_path, hashes)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="input changed"):
        _verify_input_hashes(tmp_path, hashes)
