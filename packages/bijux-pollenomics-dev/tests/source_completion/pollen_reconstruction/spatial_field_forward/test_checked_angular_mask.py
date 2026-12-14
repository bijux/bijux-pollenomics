"""Prove actual finite-sector mask extremes through the governed checker."""

from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    angular_capacity,
    angular_mask,
    angular_mass,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_capacity import (
    checked_capacity_sensitivity,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mask import (
    checked_mask_extremes,
    mask_extremes,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.angular_mass import (
    checked_mass_envelope,
    checked_mass_score_curves,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
SOURCE = (
    ROOT / "reports/science/pollen-reconstruction/spatial-field-forward/result.json"
)


def _checker(value: str | None) -> Path:
    if value is None:
        pytest.skip("governed angular mask checker was not selected")
    return Path(value)


def test_checked_boke_four_bearings_and_full_support() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_ANGULAR_MASK_CHECKER"))
    raw = SOURCE.read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "012b5fdaa1a918c8a88858ada5b8d1f2a09cd512cb3e27ef513aeb52cb063e69"
    )
    geometry = next(
        row
        for row in json.loads(raw, parse_float=F)["geometry"]
        if row["core"] == "BOKE" and row["taxon"] == "Betula"
    )
    assert geometry["anchor_order"] == ["BUS", "SOLSOE83"]
    first, second = geometry["anchor_xy_m"]
    weights = []
    for x, y in ((100000, 0), (0, 100000), (-100000, 0), (0, -100000)):
        da = (x - first[0]) ** 2 + (y - first[1]) ** 2
        db = (x - second[0]) ** 2 + (y - second[1]) ** 2
        weights.append(db / (da + db))
    half = checked_mask_extremes((F(1),) * 4, tuple(weights), F(2), checker)
    full = checked_mask_extremes((F(1),) * 4, tuple(weights), F(4), checker)
    assert float(full.minimum) == pytest.approx(0.879422, abs=0.0000005)
    assert full.minimum == full.maximum == sum(weights) / 4
    assert float(half.minimum) == pytest.approx(0.808698, abs=0.0000005)
    assert float(half.maximum) == pytest.approx(0.950146, abs=0.0000005)
    changed_capacity = (F(9, 10), F(11, 10), F(1), F(1))
    changed = checked_mask_extremes(changed_capacity, tuple(weights), F(2), checker)
    sensitivity = checked_capacity_sensitivity(
        (F(1),) * 4, changed_capacity, tuple(weights), F(2), checker
    )
    assert sensitivity.original == half and sensitivity.changed == changed
    assert sensitivity.maximum_lower <= changed.maximum <= sensitivity.maximum_upper
    assert sensitivity.minimum_lower <= changed.minimum <= sensitivity.minimum_upper
    envelope = checked_mass_envelope((F(1),) * 4, tuple(weights), F(1), F(4), checker)
    assert envelope.minimum == envelope.at_minimum_mass.minimum
    assert envelope.maximum == envelope.at_minimum_mass.maximum
    assert envelope.minimum <= full.minimum == full.maximum <= envelope.maximum
    curves = checked_mass_score_curves((F(1),) * 4, tuple(weights), checker)
    for segments, expected in (
        (curves.minimum, half.minimum),
        (curves.maximum, half.maximum),
    ):
        segment = next(
            item for item in segments if item.lower_mass <= 2 <= item.upper_mass
        )
        assert segment.score_at(F(2)) == 2 * expected
        assert segments[-1].score_at(F(4)) == 4 * full.minimum
    distance = sum(
        abs(a - b) for a, b in zip((F(1),) * 4, changed_capacity, strict=True)
    )
    score_range = max(weights) - min(weights)
    assert 2 * F(2) * abs(changed.maximum - half.maximum) <= score_range * distance
    assert 2 * F(2) * abs(changed.minimum - half.minimum) <= score_range * distance
    for left, right, p, q in ((F(1), F(3), 1, 1), (F(1, 2), F(4), 2, 1)):
        middle = (p * left + q * right) / (p + q)
        low = checked_mask_extremes((F(1),) * 4, tuple(weights), left, checker)
        mid = checked_mask_extremes((F(1),) * 4, tuple(weights), middle, checker)
        high = checked_mask_extremes((F(1),) * 4, tuple(weights), right, checker)
        assert (
            p * left * low.maximum + q * right * high.maximum
            <= (p + q) * middle * mid.maximum
        )
        minimum_blend = p * left * low.minimum + q * right * high.minimum
        assert (p + q) * middle * mid.minimum <= minimum_blend


def test_checked_fractional_cutoff_shared_contrast_and_forgery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_ANGULAR_MASK_CHECKER"))
    capacities = (F(1), F(2), F(1))
    scores = (F(-2), F(1), F(1))
    result = checked_mask_extremes(capacities, scores, F(3, 2), checker)
    assert (result.minimum, result.maximum) == (F(-1), F(1))
    affine_capacities = (F(1), F(1), F(1))
    affine_scores = (F(3), F(2), F(-1))
    first_mass, second_mass = F(5, 4), F(7, 4)
    first = checked_mask_extremes(affine_capacities, affine_scores, first_mass, checker)
    second = checked_mask_extremes(
        affine_capacities, affine_scores, second_mass, checker
    )
    assert second.maximum * second_mass - first.maximum * first_mass == 2 * (
        second_mass - first_mass
    )
    assert second.minimum * second_mass - first.minimum * first_mass == 2 * (
        second_mass - first_mass
    )
    old_capacity, new_capacity = (F(1), F(1)), (F(9, 10), F(11, 10))
    old = checked_mask_extremes(old_capacity, (F(1), F(0)), F(1), checker)
    new = checked_mask_extremes(new_capacity, (F(1), F(0)), F(1), checker)
    assert old.maximum - new.maximum == F(1, 10)
    assert result == mask_extremes(capacities, scores, F(3, 2))
    for amount in (F(1, 2), F(1), F(2), F(3), F(4)):
        assert checked_mask_extremes(
            capacities, scores, amount, checker
        ) == mask_extremes(capacities, scores, amount)
    with pytest.raises(ValueError, match="checker refused"):
        checked_mask_extremes((F(0),) * 1024 + (F(1),), (F(0),) * 1025, F(1), checker)
    # One combined contrast has one mask, unlike incompatible independent masks.
    assert checked_mask_extremes((F(1), F(1)), (F(0), F(0)), F(1), checker).maximum == 0
    monkeypatch.setattr(
        angular_mask, "mask_extremes", lambda *_: replace(result, maximum=F(99))
    )
    with pytest.raises(ValueError, match="differs"):
        checked_mask_extremes(capacities, scores, F(3, 2), checker)
    fake = replace(result, maximum_allocation=(F(0), F(2), F(-1, 2)))
    # Equal coefficients hide this infeasible negative mass in the mean.
    monkeypatch.setattr(angular_mask, "mask_extremes", lambda *_: fake)
    with pytest.raises(ValueError, match="checker refused"):
        checked_mask_extremes(capacities, scores, F(3, 2), checker)
    valid = {
        "sectors": [
            {"capacity": 1, "coefficient": 0, "selected": 0},
            {"capacity": 1, "coefficient": 1, "selected": 1},
        ],
        "mass": 1,
        "threshold": 1,
    }
    bad = {
        **valid,
        "sectors": [
            {"capacity": 1, "coefficient": 0, "selected": 1},
            {"capacity": 1, "coefficient": 1, "selected": 0},
        ],
    }
    response = subprocess.run(
        [str(checker)],
        input=json.dumps([valid, bad]).encode(),
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert (response.returncode, response.stdout) == (1, b"rejected\n")


def test_opposing_taxon_masks_cannot_form_one_common_optimum() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_ANGULAR_MASK_CHECKER"))
    capacities, mass = (F(1), F(1)), F(1)
    first, second = (F(1), F(0)), (F(0), F(1))
    first_only = checked_mask_extremes(capacities, first, mass, checker)
    second_only = checked_mask_extremes(capacities, second, mass, checker)
    assert first_only.maximum_allocation == (F(1), F(0))
    assert second_only.maximum_allocation == (F(0), F(1))
    independently_maximized_sum = first_only.maximum + second_only.maximum
    combined = tuple(a + b for a, b in zip(first, second, strict=True))
    shared_sum = checked_mask_extremes(capacities, combined, mass, checker)
    assert independently_maximized_sum == 2
    assert shared_sum.minimum == shared_sum.maximum == 1

    # A signed contrast likewise cannot combine maxima from different masks.
    same_second = checked_mask_extremes(capacities, first, mass, checker)
    assert same_second.minimum_allocation == (F(0), F(1))
    independent_contrast = first_only.maximum - same_second.minimum
    contrast = tuple(a - b for a, b in zip(first, first, strict=True))
    shared_contrast = checked_mask_extremes(capacities, contrast, mass, checker)
    assert independent_contrast == 1
    assert shared_contrast.minimum == shared_contrast.maximum == 0


def test_checked_asymmetric_capacity_bounds() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_ANGULAR_MASK_CHECKER"))
    scores = (F(1), F(0))
    mass = F(1)
    cases = (
        ((F(1), F(1)), (F(4, 5), F(1))),
        ((F(1), F(1)), (F(1), F(4, 5))),
        ((F(4, 5), F(1)), (F(1), F(1))),
        ((F(1), F(4, 5)), (F(1), F(1))),
    )
    for original, changed in cases:
        old = checked_mask_extremes(original, scores, mass, checker)
        new = checked_mask_extremes(changed, scores, mass, checker)
        removed = sum(max(a - b, F()) for a, b in zip(original, changed, strict=True))
        added = sum(max(b - a, F()) for a, b in zip(original, changed, strict=True))
        assert -removed <= mass * (new.maximum - old.maximum) <= added
        assert -added <= mass * (new.minimum - old.minimum) <= removed
    before = checked_mask_extremes(cases[0][0], scores, mass, checker)
    after = checked_mask_extremes(cases[0][1], scores, mass, checker)
    assert after.maximum - before.maximum == -F(1, 5)
    before = checked_mask_extremes(cases[1][0], scores, mass, checker)
    after = checked_mask_extremes(cases[1][1], scores, mass, checker)
    assert after.minimum - before.minimum == F(1, 5)


def test_checked_capacity_sensitivity(monkeypatch: pytest.MonkeyPatch) -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_ANGULAR_MASK_CHECKER"))
    original, changed, scores = (F(1), F(1)), (F(4, 5), F(1)), (F(1), F(0))
    result = checked_capacity_sensitivity(original, changed, scores, F(1), checker)
    assert result.removed == F(1, 5) and result.added == 0
    assert result.changed.maximum == result.maximum_lower == F(4, 5)
    assert result.maximum_upper == F(1)
    assert result.minimum_lower == result.minimum_upper - F(1, 5) == 0
    constant = checked_capacity_sensitivity(
        original, changed, (F(2), F(2)), F(1), checker
    )
    assert constant.maximum_lower == constant.maximum_upper == F(2)
    assert constant.minimum_lower == constant.minimum_upper == F(2)
    forged = replace(result.changed, maximum=F(9))
    calls = iter((result.original, forged))
    monkeypatch.setattr(
        angular_capacity, "checked_mask_extremes", lambda *_: next(calls)
    )
    with pytest.raises(ValueError, match="directional bounds"):
        checked_capacity_sensitivity(original, changed, scores, F(1), checker)


def test_checked_declared_mass_segment() -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_ANGULAR_MASK_CHECKER"))
    capacities = (F(1, 2), F(1, 2), F(1), F(1))
    coefficients = (F(4), F(2), F(2), F(-1))
    for residual in (F(0), F(1, 4), F(3, 2)):
        mass = F(1, 2) + residual
        result = checked_mask_extremes(capacities, coefficients, mass, checker)
        assert result.maximum * mass == 2 * mass + 1
    for residual in (F(0), F(1, 4), F(3, 2)):
        mass = F(1) + residual
        result = checked_mask_extremes(capacities, coefficients, mass, checker)
        assert result.minimum * mass == 2 * mass - 3


def test_checked_mass_envelope(monkeypatch: pytest.MonkeyPatch) -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_ANGULAR_MASK_CHECKER"))
    capacities, scores = (F(1), F(1), F(1)), (F(-2), F(1), F(4))
    envelope = checked_mass_envelope(capacities, scores, F(1, 2), F(3), checker)
    assert (envelope.minimum, envelope.maximum) == (F(-2), F(4))
    for mass in (F(1), F(3, 2), F(2), F(5, 2)):
        actual = checked_mask_extremes(capacities, scores, mass, checker)
        assert envelope.minimum <= actual.minimum <= actual.maximum <= envelope.maximum
    point = checked_mass_envelope(capacities, scores, F(1), F(1), checker)
    assert point.at_minimum_mass == point.at_maximum_mass
    with pytest.raises(ValueError, match="reversed"):
        checked_mass_envelope(capacities, scores, F(2), F(1), checker)
    with pytest.raises(ValueError, match="exact fractions"):
        checked_mass_envelope(capacities, scores, 0.5, F(1), checker)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Retained mass"):
        checked_mass_envelope(capacities, scores, F(0), F(1), checker)
    forged = replace(envelope.at_maximum_mass, maximum=F(99))
    calls = iter((envelope.at_minimum_mass, forged))
    monkeypatch.setattr(angular_mass, "checked_mask_extremes", lambda *_: next(calls))
    with pytest.raises(ValueError, match="response envelope"):
        checked_mass_envelope(capacities, scores, F(1, 2), F(3), checker)


def test_checked_mass_score_curves(monkeypatch: pytest.MonkeyPatch) -> None:
    checker = _checker(os.environ.get("BIJUX_LRA_ANGULAR_MASK_CHECKER"))
    capacities = (F(1), F(0), F(2), F(1))
    scores = (F(3), F(100), F(2), F(-1))
    curves = checked_mass_score_curves(capacities, scores, checker)
    assert curves.total_mass == 4
    assert [(s.lower_mass, s.upper_mass, s.slope) for s in curves.maximum] == [
        (F(0), F(1), F(3)),
        (F(1), F(3), F(2)),
        (F(3), F(4), F(-1)),
    ]
    assert [s.slope for s in curves.minimum] == [F(-1), F(2), F(3)]
    for segments, direction in (
        (curves.minimum, "minimum"),
        (curves.maximum, "maximum"),
    ):
        assert segments[0].score_at(F(0)) == 0
        for left, right in zip(segments, segments[1:], strict=False):
            assert left.upper_mass == right.lower_mass
            assert left.score_at(left.upper_mass) == right.score_at(right.lower_mass)
        for mass in (F(1, 3), F(5, 2), F(7, 2), F(4)):
            segment = next(s for s in segments if s.lower_mass <= mass <= s.upper_mass)
            checked = checked_mask_extremes(capacities, scores, mass, checker)
            assert segment.score_at(mass) == mass * getattr(checked, direction)
    tied = checked_mass_score_curves((F(1), F(1), F(1)), (F(2), F(2), F(0)), checker)
    assert [(s.upper_mass, s.slope) for s in tied.maximum] == [
        (F(2), F(2)),
        (F(3), F(0)),
    ]
    with pytest.raises(ValueError, match="outside"):
        curves.maximum[0].score_at(F(2))
    with pytest.raises(ValueError, match="exact fractions"):
        checked_mass_score_curves((1,), (F(1),), checker)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        checked_mass_score_curves((F(0),), (F(1),), checker)
    with pytest.raises(ValueError):
        checked_mass_score_curves((F(1), F(1)), (F(1),), checker)
    original = angular_mass._score_segments

    def forged(
        *args: object, **kwargs: object
    ) -> tuple[angular_mass.MassScoreSegment, ...]:
        result = original(*args, **kwargs)  # type: ignore[arg-type]
        return (replace(result[0], intercept=result[0].intercept + 1), *result[1:])

    monkeypatch.setattr(angular_mass, "_score_segments", forged)
    with pytest.raises(ValueError, match="affine segment"):
        checked_mass_score_curves(capacities, scores, checker)
