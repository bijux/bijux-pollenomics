"""The synthetic controls do not select a source chronology."""

import pytest

from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.chronology import (
    require_independent_radiocarbon_control,
    varve_anchor_scenario,
)


def test_shared_anchor_shift_and_known_missing_year() -> None:
    baseline = varve_anchor_scenario(100, [0, 4, 9], [0, 0, 1])
    shifted = varve_anchor_scenario(125, [0, 4, 9], [0, 0, 1])
    assert baseline == (100, 104, 110)
    assert tuple(b - a for a, b in zip(baseline, shifted, strict=True)) == (25, 25, 25)
    assert varve_anchor_scenario(100, [0, 4, 9], [0, 0, 0])[-1] == 109


@pytest.mark.parametrize(
    ("steps", "corrections"),
    [([0, 4], [0, None]), ([0, 4], [1, 0]), ([0, 0], [0, 0]), ([0], [])],
)
def test_unknown_or_inconsistent_varve_support_refuses(
    steps: list[int], corrections: list[int | None]
) -> None:
    with pytest.raises(ValueError):
        varve_anchor_scenario(100, steps, corrections)


def test_interpolated_age_is_not_a_laboratory_determination() -> None:
    with pytest.raises(ValueError, match="not a laboratory"):
        require_independent_radiocarbon_control(
            source_kind="interpolated_sample_age",
            native_lab_number="Lu-1482",
            material="moss",
        )
    with pytest.raises(ValueError, match="material"):
        require_independent_radiocarbon_control(
            source_kind="laboratory_determination",
            native_lab_number="Lu-1482",
            material=None,
        )
    require_independent_radiocarbon_control(
        source_kind="laboratory_determination",
        native_lab_number="Lu-1482",
        material="moss",
    )
