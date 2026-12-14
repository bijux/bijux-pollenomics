"""Radial endpoint and exact additive-mass controls."""

from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_refinement import (
    RingBound,
    refine_ring,
)
from bijux_pollenomics_lra.dispersal.two_anchor_receiver import (
    two_anchor_inverse_square_angular_mean,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
REPORT = (
    ROOT / "reports/science/pollen-reconstruction/spatial-field-forward/result.json"
)
PROTOCOL = (
    ROOT / "reports/science/pollen-reconstruction/spatial-field-forward/protocol.json"
)


def test_retained_eight_band_endpoints_and_anchor_order() -> None:
    raw, declared = REPORT.read_bytes(), PROTOCOL.read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "012b5fdaa1a918c8a88858ada5b8d1f2a09cd512cb3e27ef513aeb52cb063e69"
    )
    assert (
        sha256(declared).hexdigest()
        == "39d3bc46bfa42f06e157e4c8fe25a39299db290b49e1485093e3c398c99c620c"
    )
    report, protocol = json.loads(raw), json.loads(declared)
    radii = {row["id"]: row["radius_m"] for row in protocol["cores"]}
    for core, order in (
        ("BOKE", ["BUS", "SOLSOE83"]),
        ("BUS", ["BOKE", "SOLSOE83"]),
        ("SOLSOE83", ["BOKE", "BUS"]),
    ):
        row = next(
            x
            for x in report["geometry"]
            if x["core"] == core and x["taxon"] == "Betula"
        )
        assert row["anchor_order"] == order
        a, b = (tuple(point) for point in row["anchor_xy_m"])
        inner, outer = radii[core], protocol["physical"]["regional_extent_m"]
        edges = [
            inner,
            *(
                math.exp(math.log(inner) + (math.log(outer) - math.log(inner)) * i / 8)
                for i in range(1, 8)
            ),
            outer,
        ]
        values = [two_anchor_inverse_square_angular_mean(r, a, b) for r in edges]
        assert all(values[i] >= values[i + 1] for i in range(8))
        for radius, value in zip(edges, values, strict=True):
            assert value + two_anchor_inverse_square_angular_mean(
                radius, b, a
            ) == pytest.approx(1, abs=1e-14)
        if core == "BOKE":
            assert values[0] == pytest.approx(0.99247521, abs=1e-8)
            assert values[-1] == pytest.approx(0.88052909, abs=1e-8)
            assert max(values[i] - values[i + 1] for i in range(8)) == pytest.approx(
                0.09192553, abs=1e-8
            )
        if core == "SOLSOE83":
            assert values[0] - values[-1] == pytest.approx(0.00001596, abs=1e-8)


def test_equal_radius_opposite_and_zero_crossing() -> None:
    for radius in (0, 1, 2, 100):
        assert two_anchor_inverse_square_angular_mean(radius, (1, 0), (-1, 0)) == 0.5
        assert two_anchor_inverse_square_angular_mean(radius, (1, 0), (0, 1)) == 0.5
    values = [
        two_anchor_inverse_square_angular_mean(r, (1, 0), (2, 0))
        for r in (0, 1, 2**0.5, 2, 10)
    ]
    assert all(values[i] > values[i + 1] for i in range(len(values) - 1))


def test_mass_mismatch_refused_even_if_narrower() -> None:
    parent = RingBound(F(1), F(1, 4), F(3, 4))
    first = RingBound(F(2, 5), F(2, 5), F(1, 2))
    second = RingBound(F(3, 5), F(1, 2), F(3, 5))
    low, high = refine_ring(parent, (first, second))
    assert parent.mass * parent.lower <= low <= high <= parent.mass * parent.upper
    with pytest.raises(ValueError, match="masses"):
        refine_ring(parent, (first, RingBound(F(1, 2), F(1, 2), F(3, 5))))
    with pytest.raises(ValueError, match="contained"):
        refine_ring(parent, (first, RingBound(F(3, 5), F(0), F(1, 2))))


def test_checked_mass_preserving_refinement() -> None:
    import os

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.radial_refinement import (
        checked_refine_ring,
    )

    checker = os.environ.get("BIJUX_LRA_SPATIAL_REFINEMENT_CHECKER")
    if checker is None:
        pytest.skip("Compiled spatial refinement checker was not selected")
    parent = RingBound(F(1), F(1, 4), F(3, 4))
    children = (
        RingBound(F(2, 5), F(2, 5), F(1, 2)),
        RingBound(F(3, 5), F(1, 2), F(3, 5)),
    )
    assert checked_refine_ring(parent, children, checker) == refine_ring(
        parent, children
    )
    with pytest.raises(ValueError, match="masses"):
        checked_refine_ring(parent, (children[0],), checker)
    with pytest.raises(ValueError, match="contained"):
        checked_refine_ring(
            parent, (children[0], RingBound(F(3, 5), F(0), F(3, 5))), checker
        )


def test_checked_refinement_refuses_changed_totals(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
        radial_refinement,
    )

    checker = os.environ.get("BIJUX_LRA_SPATIAL_REFINEMENT_CHECKER")
    if checker is None:
        pytest.skip("Compiled spatial refinement checker was not selected")
    import subprocess

    encoded_children = [
        {"mass": 4, "lower": 1, "upper": 2},
        {"mass": 6, "lower": 2, "upper": 3},
    ]
    request = {
        "parent": {"mass": 10, "lower": 1, "upper": 3},
        "children": encoded_children,
        "lower": 16,
        "upper": 26,
    }
    for changed in (
        {},
        {"lower": 17},
        {"upper": 25},
        {"children": encoded_children[:1]},
    ):
        process = subprocess.run(
            [checker],
            input=json.dumps(request | changed).encode(),
            capture_output=True,
            check=False,
        )
        assert (process.returncode, process.stdout) == (
            (0, b"accepted\n") if not changed else (1, b"rejected\n")
        )
    parent = RingBound(F(1), F(1, 4), F(3, 4))
    children = (
        RingBound(F(2, 5), F(2, 5), F(1, 2)),
        RingBound(F(3, 5), F(1, 2), F(3, 5)),
    )
    monkeypatch.setattr(
        radial_refinement, "refine_ring", lambda *_: (F(47, 100), F(14, 25))
    )
    with pytest.raises(ValueError, match="checker refused"):
        radial_refinement.checked_refine_ring(parent, children, checker)
    monkeypatch.setattr(
        radial_refinement, "refine_ring", lambda *_: (F(1, 101), F(14, 25))
    )
    with pytest.raises(ValueError, match="exact input scales"):
        radial_refinement.checked_refine_ring(parent, children, checker)
