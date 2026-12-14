"""Checked planar radial bounds with captured and synthetic anchors."""

from fractions import Fraction as F
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_anchor_geometry import (
    checked_planar_radial_bounds,
)
from bijux_pollenomics_lra.dispersal.two_anchor_receiver import (
    two_anchor_inverse_square_angular_mean,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
SOURCE = (
    ROOT / "reports/science/pollen-reconstruction/spatial-field-forward/result.json"
)


def test_checked_planar_radial_bounds() -> None:
    root_binary = os.environ.get("BIJUX_LRA_RADIAL_ROOT_CHECKER")
    geometry_binary = os.environ.get("BIJUX_LRA_RADIAL_GEOMETRY_CHECKER")
    if root_binary is None or geometry_binary is None:
        pytest.skip("governed radial geometry checkers were not selected")
    root_checker, geometry_checker = Path(root_binary), Path(geometry_binary)
    synthetic = checked_planar_radial_bounds(
        (1, 0), (2, 0), 0, 2, 100, root_checker, geometry_checker
    )
    assert synthetic == (F(-400, 501), F(400, 501))
    assert (
        checked_planar_radial_bounds(
            (2, 0), (1, 0), 0, 2, 100, root_checker, geometry_checker
        )
        == synthetic
    )
    raw = SOURCE.read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "012b5fdaa1a918c8a88858ada5b8d1f2a09cd512cb3e27ef513aeb52cb063e69"
    )
    report = json.loads(raw, parse_float=F)
    for core, order in (
        ("BOKE", ["BUS", "SOLSOE83"]),
        ("BUS", ["BOKE", "SOLSOE83"]),
        ("SOLSOE83", ["BOKE", "BUS"]),
    ):
        row = next(
            item
            for item in report["geometry"]
            if item["core"] == core and item["taxon"] == "Betula"
        )
        assert row["anchor_order"] == order
        a, b = row["anchor_xy_m"]
        unit = math.lcm(*(value.denominator for value in (*a, *b)))
        first = (int(a[0] * unit), int(a[1] * unit))
        second = (int(b[0] * unit), int(b[1] * unit))
        upper, lower = checked_planar_radial_bounds(
            first, second, 0, 100000 * unit, 1, root_checker, geometry_checker
        )
        assert upper < lower
        assert sum(x * x for x in second) > sum(x * x for x in first)
        actual_first = two_anchor_inverse_square_angular_mean(
            0, (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))
        )
        actual_second = two_anchor_inverse_square_angular_mean(
            100000, (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))
        )
        assert actual_first > actual_second
    for first, second in (((1, 0), (1, 0)), ((1, 0), (-1, 0))):
        with pytest.raises(ValueError):
            checked_planar_radial_bounds(
                first, second, 0, 2, 100, root_checker, geometry_checker
            )
    valid = {
        "ax": 1,
        "ay": 0,
        "bx": 2,
        "by_": 0,
        "r1": 0,
        "r2": 2,
        "scale": 100,
        "lo1": 500,
        "hi1": 501,
        "lo2": 500,
        "hi2": 501,
        "un": -400,
        "ud": 501,
        "ln": 400,
        "ld": 501,
    }
    for changed in ({"ax": 2}, {"r1": 2}, {"un": -399}, {"hi2": 502}):
        result = subprocess.run(
            [str(geometry_checker)],
            input=json.dumps(valid | changed).encode(),
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"
