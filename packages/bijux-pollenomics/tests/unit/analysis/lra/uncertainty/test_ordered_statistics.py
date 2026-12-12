"""Ordered child summaries preserve ring identity independently of display radius."""

from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.uncertainty.ordered_statistics import child_values
from bijux_pollenomics.analysis.lra.uncertainty.statistics import (
    ChildStructureError,
    NonfiniteChildCover,
    SourceSupportLoss,
)


def _child(root: Path) -> dict[str, Any]:
    regional = root / "numerical/regional_reveals"
    local = root / "numerical/local_love"
    regional.mkdir(parents=True)
    local.mkdir(parents=True)
    (regional / "reconstruction.csv").write_text(
        "Distance.weighting,Basin.type,coordinate,T.mean,T.median,T.q90,T.q10,T.sd\n"
        "none,lake,1,25,25,25,25,0\n"
    )
    (local / "cover_mean.csv").write_text("ring_id,T\nring_1,0\nring_2,0.5\n")
    (local / "aux_ring_geometry.csv").write_text(
        "ring_id,inner_m,outer_m,mean_m,within_max_ring\n"
        "ring_1,1,2,2,True\nring_2,2,3,2,True\nring_3,3,4,3.5,False\n"
    )
    return {
        "taxa": ["T"],
        "rings": [
            {"inner_m": 1.0, "outer_m": 2.0, "mean_m": 2.0},
            {"inner_m": 2.0, "outer_m": 3.0, "mean_m": 2.0},
            {"inner_m": 3.0, "outer_m": 4.0, "mean_m": 3.5},
        ],
        "configuration": {
            "love": {"ring_identity_profile": "ordered-ring-id-v1", "max_ring": 2}
        },
    }


def test_equal_display_radii_keep_distinct_ordered_geometry(tmp_path: Path) -> None:
    request = _child(tmp_path)
    coordinates, values = child_values(tmp_path, request)
    assert values == [0.25, 0.0, 0.5]
    assert [row.get("ring_id") for row in coordinates] == [None, "ring_1", "ring_2"]
    assert coordinates[1]["ring_mean_m"] == coordinates[2]["ring_mean_m"] == 2.0
    assert (coordinates[1]["ring_inner_m"], coordinates[2]["ring_inner_m"]) == (1, 2)


@pytest.mark.parametrize(
    "mutation", ["reordered", "duplicate", "geometry", "missing_axis", "malformed"]
)
def test_structural_errors_are_not_nonfinite_cover(
    tmp_path: Path, mutation: str
) -> None:
    request = _child(tmp_path)
    local = tmp_path / "numerical/local_love"
    cover = local / "cover_mean.csv"
    geometry = local / "aux_ring_geometry.csv"
    if mutation == "reordered":
        cover.write_text("ring_id,T\nring_2,0\nring_1,0.5\n")
    elif mutation == "duplicate":
        cover.write_text("ring_id,T\nring_1,0\nring_1,0.5\n")
    elif mutation == "geometry":
        geometry.write_text(
            geometry.read_text().replace("ring_2,2,3,2", "ring_2,2,4,2")
        )
    elif mutation == "missing_axis":
        cover.write_text("index,T\n1.5,0\n1.5,0.5\n")
    else:
        cover.write_text("ring_id,T\nring_1\nring_2,0.5\n")
    with pytest.raises(ChildStructureError):
        child_values(tmp_path, request)


@pytest.mark.parametrize(
    ("token", "error"),
    [
        ("nan", NonfiniteChildCover),
        ("inf", NonfiniteChildCover),
        ("1e-400", SourceSupportLoss),
    ],
)
def test_nonfinite_and_nonrepresentable_cover_are_distinct(
    tmp_path: Path, token: str, error: type[ValueError]
) -> None:
    request = _child(tmp_path)
    (tmp_path / "numerical/local_love/cover_mean.csv").write_text(
        f"ring_id,T\nring_1,{token}\nring_2,0.5\n"
    )
    with pytest.raises(error):
        child_values(tmp_path, request)
