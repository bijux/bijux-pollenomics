"""Checked separated radial-ratio enclosure controls."""

from fractions import Fraction as F
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_root_enclosure import (
    checked_radial_root_enclosure,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_root_separation import (
    checked_separated_ratio_bounds,
)


def test_checked_separated_radial_bounds() -> None:
    root_binary = os.environ.get("BIJUX_LRA_RADIAL_ROOT_CHECKER")
    order_binary = os.environ.get("BIJUX_LRA_RADIAL_SEPARATION_CHECKER")
    if root_binary is None or order_binary is None:
        pytest.skip("governed radial enclosure checkers were not selected")
    root_checker, order_checker = Path(root_binary), Path(order_binary)
    cases = (
        (1, 2, 1, 100, (F(100, 141), F(25, 28))),
        (-2, -1, 1, 100, (F(-25, 28), F(-100, 141))),
        (-4, 4, 9, 100, (F(-400, 501), F(400, 501))),
    )
    for u1, u2, k, scale, expected in cases:
        assert (
            checked_separated_ratio_bounds(
                u1, u2, k, scale, root_checker, order_checker
            )
            == expected
        )
    # These rational values lie inside the brackets; they are not claimed as exact roots.
    for u1, u2, first_root, second_root in (
        (1, 2, F(283, 200), F(447, 200)),
        (-2, -1, F(447, 200), F(283, 200)),
        (-4, 4, F(1001, 200), F(1001, 200)),
    ):
        k = 9 if u1 == -4 else 1
        first = checked_radial_root_enclosure(u1, k, 100, root_checker)
        second = checked_radial_root_enclosure(u2, k, 100, root_checker)
        assert first.lower_fraction <= first_root < first.upper_fraction
        assert second.lower_fraction <= second_root < second.upper_fraction
        upper, lower = checked_separated_ratio_bounds(
            u1, u2, k, 100, root_checker, order_checker
        )
        assert F(u1, 1) / first_root <= upper < lower <= F(u2, 1) / second_root
    with pytest.raises(ValueError, match="do not certify"):
        checked_separated_ratio_bounds(1, 2, 1, 1, root_checker, order_checker)
    valid = {
        "u1": 1,
        "u2": 2,
        "k": 1,
        "scale": 100,
        "lo1": 141,
        "hi1": 142,
        "lo2": 223,
        "hi2": 224,
        "un": 100,
        "ud": 141,
        "ln": 25,
        "ld": 28,
    }
    for changed in ({"un": 101}, {"ld": 0}, {"lo1": 140}, {"u2": 1}):
        result = subprocess.run(
            [str(order_checker)],
            input=json.dumps(valid | changed).encode(),
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0 and result.stdout == b"rejected\n"


def test_ratio_candidates_refuse_mixed_scales() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_root_enclosure import (
        RadialRootEnclosure,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_root_separation import (
        ratio_bound_candidates,
    )

    first = RadialRootEnclosure(141, 142, 100)
    second = RadialRootEnclosure(22, 23, 10)
    with pytest.raises(ValueError, match="common scale"):
        ratio_bound_candidates(1, 2, 100, first, second)
