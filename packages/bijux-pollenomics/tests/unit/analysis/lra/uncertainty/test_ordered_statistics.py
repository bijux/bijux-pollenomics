"""Ordered child summaries preserve ring identity independently of display radius."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.uncertainty import workflow
from bijux_pollenomics.analysis.lra.uncertainty.ordered_statistics import child_values
from bijux_pollenomics.analysis.lra.uncertainty.reading import _row_fields
from bijux_pollenomics.analysis.lra.uncertainty.statistics import (
    ChildStructureError,
    MissingChildCover,
    NonfiniteChildCover,
    SourceSupportLoss,
)
from bijux_pollenomics.analysis.lra.uncertainty.statistics import (
    child_values as dispatch_child_values,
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
    assert dispatch_child_values(tmp_path, request) == (coordinates, values)
    assert values == [0.25, 0.0, 0.5]
    assert [row.get("ring_id") for row in coordinates] == [None, "ring_1", "ring_2"]
    assert coordinates[1]["ring_mean_m"] == coordinates[2]["ring_mean_m"] == 2.0
    assert (coordinates[1]["ring_inner_m"], coordinates[2]["ring_inner_m"]) == (1, 2)


def test_unknown_declared_profile_does_not_fall_back_to_legacy(tmp_path: Path) -> None:
    request = _child(tmp_path)
    request["configuration"]["love"]["ring_identity_profile"] = "unknown"
    with pytest.raises(ChildStructureError, match="Unknown child ring profile"):
        dispatch_child_values(tmp_path, request)


@pytest.mark.parametrize(
    "mutation",
    [
        "reordered",
        "duplicate",
        "geometry",
        "geometry_order",
        "within_max",
        "missing_geometry",
        "missing_axis",
        "malformed",
    ],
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
    elif mutation == "geometry_order":
        rows = geometry.read_text().splitlines()
        geometry.write_text("\n".join([rows[0], rows[2], rows[1], rows[3]]) + "\n")
    elif mutation == "within_max":
        geometry.write_text(
            geometry.read_text().replace("ring_2,2,3,2,True", "ring_2,2,3,2,False")
        )
    elif mutation == "missing_geometry":
        geometry.unlink()
    elif mutation == "missing_axis":
        cover.write_text("index,T\n1.5,0\n1.5,0.5\n")
    else:
        cover.write_text("ring_id,T\nring_1\nring_2,0.5\n")
    with pytest.raises(ChildStructureError):
        child_values(tmp_path, request)


@pytest.mark.parametrize(
    ("token", "error"),
    [
        ("", MissingChildCover),
        (" ", ChildStructureError),
        ("nan", NonfiniteChildCover),
        ("sNaN", NonfiniteChildCover),
        ("inf", NonfiniteChildCover),
        ("1e-400", SourceSupportLoss),
        ("1e400", SourceSupportLoss),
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


def test_v2_unrepresentable_refusal_keeps_child_fields() -> None:
    selection = {"status": "eligible", "reason_code": None}
    actual = {
        "status": "refused",
        "reason_code": "unrepresentable_child_cover",
        "child": "children/0000",
        "child_manifest_sha256": "a" * 64,
        "child_scientific_content_sha256": "b" * 64,
        "detail": "support lost",
    }
    _row_fields(actual, selection)


@pytest.mark.parametrize(
    "token,expected",
    [
        ("", "missing_child_cover"),
        (" ", "structural"),
        ("nan", "nonfinite_child_cover"),
        ("1e-400", "unrepresentable_child_cover"),
        ("1e400", "unrepresentable_child_cover"),
        ("invalid", "structural"),
    ],
)
def test_ordered_completed_child_preserves_refusal_kind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, token: str, expected: str
) -> None:
    completed = tmp_path / "completed"
    request = _child(completed)
    (completed / "manifest.json").write_bytes(b"{}")
    (completed / "numerical/local_love/cover_mean.csv").write_text(
        f"ring_id,T\nring_1,{token}\nring_2,0.5\n"
    )
    monkeypatch.setattr(
        workflow,
        "read_lra_product",
        lambda *_args, **_kwargs: SimpleNamespace(
            product=SimpleNamespace(scientific_content_sha256="a" * 64)
        ),
    )
    row: dict[str, Any] = {}
    if expected == "structural":
        with pytest.raises(
            LRARefusal, match="Invalid source numeric support"
        ) as caught:
            workflow._completed(row, request, completed, tmp_path / "retained", 0)
        assert caught.value.reason_code == "invalid_joint_child_structure"
    else:
        workflow._completed(row, request, completed, tmp_path / "retained", 0)
        assert row["status"] == "refused" and row["reason_code"] == expected
