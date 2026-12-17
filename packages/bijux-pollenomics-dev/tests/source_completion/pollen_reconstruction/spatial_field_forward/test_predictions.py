"""Source inversion, spatial forwarding and baseline failure isolation."""

from __future__ import annotations

from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.inputs import (
    SourcePanel,
    TargetGeometry,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.prediction import (
    normalized_bounds,
    predict,
)


def controlled_geometry(core: str, anchors: list[str]) -> dict[str, Any]:
    return {
        "core": core,
        "anchor_order": anchors,
        "anchor_xy_m": [[1.0, 0.0], [0.0, 2.0]],
        "centre_weights": [0.8, 0.2],
        "radius_m": 1.0,
        "status": "qualified",
        "homogeneous_taxa": [
            {"status": "qualified", "factor": 1.0, "estimated_absolute_error": 0.0}
            for _ in range(2)
        ],
        "taxa": [
            {
                "primary": {"anchor_factors": [0.6, 0.4], "homogeneous_factor": 1.0},
                "step_bounds": {"anchor_factor_bounds": [[0.5, 0.7], [0.3, 0.5]]},
            },
            {
                "primary": {"anchor_factors": [0.2, 0.8], "homogeneous_factor": 1.0},
                "step_bounds": {"anchor_factor_bounds": [[0.1, 0.3], [0.7, 0.9]]},
            },
        ],
    }


def examples() -> tuple[TargetGeometry, tuple[SourcePanel, SourcePanel]]:
    target = TargetGeometry("T", 1, 2, 3, (0.0, 0.0), 1.0, (1, 2), (1,))
    anchors = (
        SourcePanel("A", 4, 5, 6, (1.0, 0.0), 1.0, (1, 2), (2,), (1, 1)),
        SourcePanel("B", 7, 8, 9, (0.0, 2.0), 1.0, (1, 2), (3,), (3, 1)),
    )
    return target, anchors


def test_anchor_inversion_uses_own_receiver_and_spatial_depositions_add() -> None:
    target, anchors = examples()
    geometry = controlled_geometry("T", ["A", "B"])
    result = predict(
        target,
        anchors,
        geometry,
        {"T": [1.0, 1.0], "A": [1.0, 2.0], "B": [1.0, 2.0]},
        [2.0, 1.0],
    )
    assert result["training"][0]["cover"] == pytest.approx([0.5, 0.5])
    assert result["training"][1]["cover"] == pytest.approx([0.75, 0.25])
    # PPE*(.6*.5+.4*.75, .2*.5+.8*.25) = (1.2,.3).
    assert result["families"]["spatial_cover_idw_forward"][
        "pollen_fraction"
    ] == pytest.approx([0.8, 0.2])
    assert result["families"]["direct_pollen_idw"]["pollen_fraction"] == pytest.approx(
        [0.55, 0.45]
    )


def test_weighted_method_failure_does_not_refuse_old_baselines() -> None:
    target, anchors = examples()
    geometry = controlled_geometry("T", ["A", "B"])
    geometry["status"] = "refused_geometry"
    result = predict(
        target, anchors, geometry, {k: [1.0, 1.0] for k in ["T", "A", "B"]}, [2.0, 1.0]
    )
    assert result["families"]["direct_pollen_idw"]["status"] == "predicted"
    assert result["families"]["centre_cover_idw_forward"]["status"] == "predicted"
    assert (
        result["families"]["spatial_cover_idw_forward"]["status"]
        == "refused_prediction"
    )


def test_positive_two_axis_ranges_close_conservatively() -> None:
    result = normalized_bounds([[1.0, 2.0], [3.0, 4.0]])
    assert result[0] == pytest.approx([0.2, 0.4])
    assert result[1] == pytest.approx([0.6, 0.8])


def test_training_place_cannot_equal_target() -> None:
    target, anchors = examples()
    replaced = SourcePanel("A", 1, 5, 6, (1.0, 0.0), 1.0, (1, 2), (2,), (1, 1))
    with pytest.raises(ValueError, match="Held place"):
        predict(
            target,
            (replaced, anchors[1]),
            controlled_geometry("T", ["A", "B"]),
            {},
            [2.0, 1.0],
        )


def test_exact_represented_ratios_are_outward_and_zero_total_is_refused() -> None:
    """A stored float endpoint must enclose its exact represented ratio."""
    from fractions import Fraction
    import math

    def exact(value: float) -> Fraction:
        return Fraction.from_float(value)

    result = normalized_bounds([[1.0, 1.0], [2.0, 2.0]])
    for interval, ratio in zip(result, (Fraction(1, 3), Fraction(2, 3)), strict=True):
        assert exact(interval[0]) <= ratio <= exact(interval[1])
    assert exact(result[0][1]) > Fraction(1, 3)

    tiny = math.ulp(0.0)
    cases = (
        [[0.0, 0.0], [tiny, tiny]],
        [[0.0, tiny], [1.0, 1.0]],
        [[tiny, tiny], [1e308, 1e308]],
        [[1.0, 2.0], [3.0, 4.0]],
    )
    for box in cases:
        bounds = normalized_bounds(box)
        a0, a1 = (exact(value) for value in box[0])
        b0, b1 = (exact(value) for value in box[1])
        expected = ((a0 / (a0 + b1), a1 / (a1 + b0)), (b0 / (b0 + a1), b1 / (b1 + a0)))
        for interval, (low, high) in zip(bounds, expected, strict=True):
            assert exact(interval[0]) <= low <= high <= exact(interval[1])
    assert normalized_bounds([[0.0, 0.0], [tiny, tiny]]) == [[0.0, 0.0], [1.0, 1.0]]
    assert normalized_bounds([[-0.0, 0.0], [1.0, 1.0]]) == [[0.0, 0.0], [1.0, 1.0]]
    for box in (
        [[0.0, 0.0], [0.0, 0.0]],
        [[0.0, 0.0], [0.0, 2.0]],
        [[0.0, 2.0], [0.0, 2.0]],
        [[-1.0, 1.0], [1.0, 2.0]],
        [[2.0, 1.0], [1.0, 2.0]],
        [[float("nan"), 1.0], [1.0, 2.0]],
        [[1.0, float("inf")], [1.0, 2.0]],
        [[True, 1.0], [1.0, 2.0]],
        [[1.0], [1.0, 2.0]],
    ):
        with pytest.raises(ValueError):
            normalized_bounds(box)


def test_predictor_bounds_enclose_exact_represented_coefficient_arithmetic() -> None:
    """Exercise actual inversion and forwarding, not just the interval helper."""
    from fractions import Fraction

    target, anchors = examples()
    geometry = controlled_geometry("T", ["A", "B"])
    ppe = [2.0, 1.0]
    result = predict(
        target,
        anchors,
        geometry,
        {"T": [1.0, 1.0], "A": [1.0, 2.0], "B": [1.0, 2.0]},
        ppe,
    )
    family = result["families"]["spatial_cover_idw_forward"]
    assert family["status"] == "predicted"
    covers = [row["cover"] for row in result["training"]]
    mass = [
        [
            Fraction(ppe[i])
            * sum(
                Fraction(
                    geometry["taxa"][i]["step_bounds"]["anchor_factor_bounds"][s][end]
                )
                * Fraction(covers[s][i])
                for s in range(2)
            )
            for end in range(2)
        ]
        for i in range(2)
    ]
    exact_endpoints = (
        (
            mass[0][0] / (mass[0][0] + mass[1][1]),
            mass[0][1] / (mass[0][1] + mass[1][0]),
        ),
        (
            mass[1][0] / (mass[1][0] + mass[0][1]),
            mass[1][1] / (mass[1][1] + mass[0][0]),
        ),
    )
    for stored, (low, high) in zip(
        family["prediction_bounds"], exact_endpoints, strict=True
    ):
        assert Fraction(stored[0]) <= low <= high <= Fraction(stored[1])


def test_zero_total_box_refuses_spatial_family_without_erasing_baselines() -> None:
    target, anchors = examples()
    geometry = controlled_geometry("T", ["A", "B"])
    for taxon in geometry["taxa"]:
        for pair in taxon["step_bounds"]["anchor_factor_bounds"]:
            pair[0] = 0.0
    result = predict(
        target,
        anchors,
        geometry,
        {"T": [1.0, 1.0], "A": [1.0, 2.0], "B": [1.0, 2.0]},
        [2.0, 1.0],
    )
    assert result["families"]["direct_pollen_idw"]["status"] == "predicted"
    assert result["families"]["centre_cover_idw_forward"]["status"] == "predicted"
    refused = result["families"]["spatial_cover_idw_forward"]
    assert refused["status"] == "refused_prediction"
    assert "zero-total" in refused["reason"]


def test_bound_source_predictor_when_source_store_selected() -> None:
    """Check reachable source contexts only when their external store is supplied."""
    from fractions import Fraction
    import os
    from pathlib import Path

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
        geometry as geometry_owner,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
        inputs as inputs_owner,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
        sources as sources_owner,
    )

    selected = os.environ.get("BIJUX_SPATIAL_FIELD_SOURCE_ROOT")
    if selected is None:
        pytest.skip("source store not selected")
    repo = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    prepared = inputs_owner.prepare_inputs(
        sources_owner.load_sources(repo, Path(selected))
    )
    geometries = geometry_owner.geometry_inputs(prepared["protocol"], prepared["fall"])
    homogeneous = {
        row["core"]: [taxon["factor"] for taxon in row["homogeneous_taxa"]]
        for row in geometries
        if all(taxon["status"] == "qualified" for taxon in row["homogeneous_taxa"])
    }
    checked = 0
    for geometry in geometries:
        for window in prepared["windows"]:
            target, anchors = inputs_owner.predictor_inputs(
                prepared, geometry["core"], window
            )
            result = predict(target, anchors, geometry, homogeneous, prepared["ppe"])
            family = result["families"]["spatial_cover_idw_forward"]
            assert family["status"] == "predicted"
            covers = [row["cover"] for row in result["training"]]
            mass = [
                [
                    Fraction(prepared["ppe"][i])
                    * sum(
                        Fraction(
                            geometry["taxa"][i]["step_bounds"]["anchor_factor_bounds"][
                                s
                            ][end]
                        )
                        * Fraction(covers[s][i])
                        for s in range(2)
                    )
                    for end in range(2)
                ]
                for i in range(2)
            ]
            endpoints = (
                (
                    mass[0][0] / (mass[0][0] + mass[1][1]),
                    mass[0][1] / (mass[0][1] + mass[1][0]),
                ),
                (
                    mass[1][0] / (mass[1][0] + mass[0][1]),
                    mass[1][1] / (mass[1][1] + mass[0][0]),
                ),
            )
            for stored, (low, high) in zip(
                family["prediction_bounds"], endpoints, strict=True
            ):
                if not Fraction(stored[0]) <= low <= high <= Fraction(stored[1]):
                    pytest.fail(
                        "source prediction bounds did not enclose represented endpoints",
                        pytrace=False,
                    )
            checked += 1
    assert checked == 18


def test_point_rounding_and_factor_box_relationship() -> None:
    """Report both tolerated boundary differences and inconsistent geometry."""
    import math

    target, anchors = examples()
    geometry = controlled_geometry("T", ["A", "B"])
    factors = (
        (0.31675145772654023, 0.6307058463889988),
        (0.7345757617899308, 0.8561018744114337),
    )
    for taxon, pair in zip(geometry["taxa"], factors, strict=True):
        taxon["primary"]["anchor_factors"] = list(pair)
        taxon["step_bounds"]["anchor_factor_bounds"] = [
            [value, value] for value in pair
        ]
    homogeneous = {"T": [1.0, 1.0], "A": [1.0, 2.0], "B": [1.0, 2.0]}

    def family() -> dict[str, Any]:
        return cast(
            dict[str, Any],
            predict(target, anchors, geometry, homogeneous, [2.0, 1.0])["families"][
                "spatial_cover_idw_forward"
            ],
        )

    actual = family()
    assert actual["status"] == "predicted"
    assert actual["point_factors_within_bounds"] is True
    assert all(
        low <= value <= high
        for value, (low, high) in zip(
            actual["pollen_fraction"], actual["prediction_bounds"], strict=True
        )
    )
    # One ULP outside is admissible under a positive geometry tolerance.
    geometry["taxa"][1]["primary"]["anchor_factors"][1] = math.nextafter(
        factors[1][1], math.inf
    )
    actual = family()
    assert actual["status"] == "predicted"
    assert actual["point_factors_within_bounds"] is False
    assert all(
        low <= value <= high
        for value, (low, high) in zip(
            actual["pollen_fraction"], actual["prediction_bounds"], strict=True
        )
    )
    # A supplied qualified flag is not revalidated against upstream tolerance.
    geometry["taxa"][1]["primary"]["anchor_factors"][1] = 100.0
    assert family()["point_factors_within_bounds"] is False
