"""Finite chronology alternatives run through the maintained LOVE operator."""

from fractions import Fraction
from types import SimpleNamespace

import pandas as pd
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling import (
    chronology_scenarios,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.chronology_scenarios import (
    TAXA,
    compare_synthetic_chronology,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.synthetic import (
    TAXA as SUBWINDOW_TAXA,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.synthetic import (
    compare_synthetic,
)


def test_full_love_chronology_comparison_and_existing_subwindow_case() -> None:
    report = compare_synthetic_chronology()
    result = report["calculation"]
    assert report["kind"] == "synthetic_not_field_validation"
    assert (
        report["probability_basis"]
        == "declared_equal_scenario_weights_not_a_chronology_posterior"
    )
    assert len(report["love_entrypoint_source_sha256"]) == 64
    assert len(report["love_python_tree_sha256"]) == 64
    assert report["love_age_label"] == 1.0
    assert (
        report["love_age_label_scope"] == "synthetic_placeholder_not_chronology_input"
    )
    assert result["status"] == "computed"
    assert result["taxon_axis"] == TAXA
    assert result["state_denominators"] == (
        ("a-in-window", 1000),
        ("b-in-window", 1000),
    )
    assert (
        len(result["inverse_of_mean"])
        == len(result["mean_of_inverses"])
        == len(report["output_axes"])
        == 4
    )
    assert (
        max(
            abs(x - y)
            for x, y in zip(
                result["inverse_of_mean"], result["mean_of_inverses"], strict=True
            )
        )
        > 1e-7
    )

    # #2173 compares two subwindows in one chronology, with unequal count
    # effort and equal duration; it is not this alternative-realization mean.
    subwindow = compare_synthetic(changing=True)
    assert subwindow["status"] == "computed"
    assert subwindow["taxa"] == list(SUBWINDOW_TAXA)
    assert subwindow["duration_weights"] == [0.5, 0.5]
    assert subwindow["count_effort_weights"] == [0.8, 0.2]
    assert any(
        row["pooled_cereal"] != row["averaged_cereal"] for row in subwindow["rows"]
    )


def test_changed_love_output_axis_refuses_all_scenario_mass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def changed_axis(*args: object, **kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(
            cover={
                "mean": pd.DataFrame(
                    [[0.4, 0.6]], columns=["tree", "herb"], index=[700]
                )
            }
        )

    monkeypatch.setattr(chronology_scenarios, "run_love", changed_axis)
    result = chronology_scenarios.compare_synthetic_chronology()["calculation"]
    assert result["status"] == "unavailable"
    assert result["refused_probability"] == Fraction(1)
    assert {row["reason"] for row in result["refused"]} == {"inverse_refused"}
