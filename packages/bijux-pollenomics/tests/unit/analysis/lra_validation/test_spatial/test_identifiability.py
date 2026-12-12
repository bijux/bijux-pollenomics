"""Raw feature identifiability remains distinct from a ridge-regularized solve."""

from __future__ import annotations

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import Fold, ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.spatial import (
    SiteCoordinate,
    SpatialConfig,
    fit_spatial_model,
    spatial_identifiability,
)
from bijux_pollenomics.analysis.lra_validation.spatial.model import FittedSpatialModel


def test_ridge_rank_does_not_imply_data_identifiability() -> None:
    fold = Fold("outer", ("r1", "r2"), ("p10",), ("g1", "g2"), ("target",))
    model = fit_spatial_model(
        fold,
        {"g1": {"a": 0.8, "b": 0.2}, "g2": {"a": 0.4, "b": 0.6}},
        {"g1": SiteCoordinate(0, 0), "g2": SiteCoordinate(0, 0)},
        config=SpatialConfig(100, 0.1, "fixed"),
        input_ids=fold.train_record_ids,
        dependency_graph={"r1": (), "r2": ()},
    )
    before = model.model_sha256
    at_training = spatial_identifiability(
        model,
        target_group_id="target",
        coordinate=SiteCoordinate(0, 0),
        support_id="fixed",
    )
    remote = spatial_identifiability(
        model,
        target_group_id="target",
        coordinate=SiteCoordinate(0, 1),
        support_id="fixed",
    )
    assert remote["unpenalized_rank"] == 0 and remote["ridge_augmented_rank"] == 2
    assert remote["ridge_regularized_nonunique_features"] is True
    assert at_training["target_linear_function_in_training_row_span"] is True
    assert remote["target_linear_function_in_training_row_span"] is False
    assert model.model_sha256 == before
    assert remote["diagnostic_sha256"] != at_training["diagnostic_sha256"]
    with pytest.raises(ValidationRefusal):
        spatial_identifiability(
            model,
            target_group_id="g1",
            coordinate=SiteCoordinate(0, 0),
            support_id="fixed",
        )
    with pytest.raises(ValidationRefusal):
        spatial_identifiability(
            model,
            target_group_id="target",
            coordinate=SiteCoordinate(0, 0),
            support_id="other",
        )


def _two_site_model(
    first: SiteCoordinate, second: SiteCoordinate
) -> FittedSpatialModel:
    fold = Fold("outer", ("r1", "r2"), ("p10",), ("g1", "g2"), ("target",))
    return fit_spatial_model(
        fold,
        {"g1": {"a": 0.8, "b": 0.2}, "g2": {"a": 0.4, "b": 0.6}},
        {"g1": first, "g2": second},
        config=SpatialConfig(100, 1, "fixed"),
        input_ids=fold.train_record_ids,
        dependency_graph={"r1": (), "r2": ()},
    )


def _diagnostic(
    model: FittedSpatialModel, coordinate: SiteCoordinate
) -> dict[str, object]:
    return spatial_identifiability(
        model, target_group_id="target", coordinate=coordinate, support_id="fixed"
    )


def test_two_distinct_sites_have_one_centered_dimension() -> None:
    first, second = SiteCoordinate(56, 13), SiteCoordinate(56, 13.1)
    model = _two_site_model(first, second)
    remote = _diagnostic(model, SiteCoordinate(58, 15))
    assert remote["schema_version"] == "lra-spatial-linear-identifiability.v2"
    assert remote["centering_contract"] == "represented-feature-helmert-contrasts-v1"
    assert remote["unpenalized_rank"] == 1
    assert remote["ridge_augmented_rank"] == 2
    assert remote["target_linear_function_in_training_row_span"] is False
    assert (
        _diagnostic(model, first)["target_linear_function_in_training_row_span"] is True
    )
    assert (
        _diagnostic(model, second)["target_linear_function_in_training_row_span"]
        is True
    )


def test_nearby_sites_and_group_permutation_preserve_span() -> None:
    first, second = SiteCoordinate(56, 13), SiteCoordinate(56, 13.0001)
    remote = SiteCoordinate(58, 15)
    forward, reverse = _two_site_model(first, second), _two_site_model(second, first)
    for model in (forward, reverse):
        result = _diagnostic(model, remote)
        assert result["unpenalized_rank"] == 1
        assert result["ridge_augmented_rank"] == 2
        assert result["target_linear_function_in_training_row_span"] is False
        assert (
            _diagnostic(model, first)["target_linear_function_in_training_row_span"]
            is True
        )
        assert (
            _diagnostic(model, second)["target_linear_function_in_training_row_span"]
            is True
        )


def test_single_training_group_is_refused_by_public_fit() -> None:
    fold = Fold("outer", ("r1",), ("p10",), ("g1",), ("target",))
    with pytest.raises(ValidationRefusal, match="2–128"):
        fit_spatial_model(
            fold,
            {"g1": {"a": 0.8, "b": 0.2}},
            {"g1": SiteCoordinate(56, 13)},
            config=SpatialConfig(100, 1, "fixed"),
            input_ids=fold.train_record_ids,
            dependency_graph={"r1": ()},
        )


def test_sites_with_identical_represented_basis_have_zero_rank() -> None:
    first, second = SiteCoordinate(56, 13), SiteCoordinate(56, 13.000000001)
    model = _two_site_model(first, second)
    result = _diagnostic(model, SiteCoordinate(58, 15))
    assert result["unpenalized_rank"] == 0
    assert result["ridge_augmented_rank"] == 2
    assert result["target_linear_function_in_training_row_span"] is False
    assert (
        _diagnostic(model, first)["target_linear_function_in_training_row_span"] is True
    )
    assert (
        _diagnostic(model, second)["target_linear_function_in_training_row_span"]
        is True
    )


def test_three_site_contrasts_enforce_rank_bound_and_training_support() -> None:
    fold = Fold("outer", ("r1", "r2", "r3"), ("p10",), ("g1", "g2", "g3"), ("target",))
    coordinates = {
        "g1": SiteCoordinate(56, 13),
        "g2": SiteCoordinate(56, 13.1),
        "g3": SiteCoordinate(56.1, 13),
    }
    model = fit_spatial_model(
        fold,
        {key: {"a": 0.6, "b": 0.4} for key in coordinates},
        coordinates,
        config=SpatialConfig(100, 1, "fixed"),
        input_ids=fold.train_record_ids,
        dependency_graph={"r1": (), "r2": (), "r3": ()},
    )
    remote = _diagnostic(model, SiteCoordinate(58, 15))
    assert remote["unpenalized_rank"] == 2
    assert remote["ridge_augmented_rank"] == 3
    assert remote["target_linear_function_in_training_row_span"] is False
    for point in coordinates.values():
        assert (
            _diagnostic(model, point)["target_linear_function_in_training_row_span"]
            is True
        )
