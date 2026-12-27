"""Exercise the maintained LOVE operator on explicit synthetic count inputs."""

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling import (
    synthetic,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.synthetic import (
    compare_synthetic,
)


def test_constant_state_agrees_despite_different_count_effort() -> None:
    result = compare_synthetic(changing=False)
    assert sum(result["older_counts"]) == 4 * sum(result["younger_counts"])
    assert result["duration_weights"] == [0.5, 0.5]
    assert result["love_input_age_label"] == 1.0
    assert (
        result["window_label_scope"]
        == "synthetic_external_duration_weights_not_love_input_ages"
    )
    assert result["count_effort_weights"] == pytest.approx([0.8, 0.2])
    for row in result["rows"]:
        assert row["pooled_taxa"] == pytest.approx(row["averaged_taxa"], abs=1e-12)


def test_changing_state_compares_actual_inversions() -> None:
    result = compare_synthetic(changing=True)
    assert result["kind"] == "synthetic_not_field_validation"
    assert any(
        abs(row["pooled_cereal"] - row["averaged_cereal"]) > 1e-6
        for row in result["rows"]
    )
    assert result["windows_cal_bp_older_first"] == [[225, 350], [100, 225]]


def test_insufficient_or_undated_subwindow_produces_no_result() -> None:
    assert compare_synthetic(changing=True, minimum_counts=2000) == {
        "status": "refused",
        "reason": "insufficient_counts",
        "rows": [],
    }
    assert compare_synthetic(changing=True, chronology_supported=False) == {
        "status": "refused",
        "reason": "chronology_not_supported",
        "rows": [],
    }


def test_changed_example_resource_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    original = synthetic._example_resources
    calls = 0

    def changed() -> dict[str, bytes]:
        nonlocal calls
        calls += 1
        result = original()
        if calls > 1:
            result["LOVEexampleParams"] += b" "
        return result

    monkeypatch.setattr(synthetic, "_example_resources", changed)
    with pytest.raises(ValueError, match="resources changed"):
        compare_synthetic(changing=False)
