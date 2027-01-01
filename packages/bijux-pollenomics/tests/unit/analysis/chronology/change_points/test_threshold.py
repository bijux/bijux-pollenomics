"""Sampled change-point controls with bounded error and explicit smoothing."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.chronology.change_points.threshold import (
    averaged_step,
    detect,
    gaussian_kl,
    hypotheses,
)


def test_exact_recovery_and_separation_controls() -> None:
    signal = (F(1, 10), F(1, 10), F(4, 5), F(4, 5))
    observed = (F(1, 5), F(0), F(7, 10), F(9, 10))
    assert hypotheses(signal, observed, F(1, 10), F(1, 2), 2, F(1, 4))
    assert detect(observed, F(1, 4)) == (2,)
    close_changes = (F(0), F(1), F(0), F(0))
    assert not hypotheses(close_changes, close_changes, F(0), F(1, 2), 2, F(1, 4))
    assert detect((F(0), None, F(1)), F(1, 4)) is None
    assert detect((F(0), F(1)), F(1, 4)) == (1,)


def test_hidden_jump_when_separation_hypothesis_fails() -> None:
    observed = (F(1, 2), F(1, 2))
    signal = (F(2, 5), F(3, 5))
    assert detect(observed, F(1, 4)) == ()
    assert not hypotheses(signal, observed, F(1, 10), F(1, 5), 1, F(1, 4))


def test_gaussian_likelihood_separation_after_uniform_smoothing() -> None:
    smooth0 = averaged_step(F(1, 2), F(0), F(2))
    smooth1 = averaged_step(F(1, 2), F(1), F(2))
    assert (smooth0, smooth1) == (F(1, 4), F(0))
    assert gaussian_kl(F(1), F(1)) == F(1, 2)
    assert gaussian_kl(smooth0 - smooth1, F(1)) == F(1, 32)
    assert averaged_step(F(0), F(0), F(2)) == 0
    assert averaged_step(F(2), F(0), F(2)) == 1
    with pytest.raises(ValueError):
        averaged_step(F(1), F(0), F(0))
    with pytest.raises(ValueError):
        gaussian_kl(F(1), F(0))


def test_checked_figure_marks_sample_interval() -> None:
    from pathlib import Path
    from xml.etree import ElementTree

    from bijux_pollenomics.analysis.chronology.change_points import threshold

    root = ElementTree.parse(
        Path(threshold.__file__).with_name("threshold.svg")
    ).getroot()
    assert root.attrib["role"] == "img"
    assert "change lies in (1,2]" in " ".join(root.itertext())
    lines = root.findall("{http://www.w3.org/2000/svg}polyline")
    expected_signal = (F(1, 10), F(1, 10), F(4, 5), F(4, 5))
    expected_observed = (F(1, 5), F(0), F(7, 10), F(9, 10))
    for line, series in zip(lines, (expected_signal, expected_observed), strict=True):
        points = tuple(
            tuple(F(value) for value in point.split(","))
            for point in line.attrib["points"].split()
        )
        assert points == tuple(
            (F(80 + 140 * index), F(120) - 80 * value)
            for index, value in enumerate(series)
        )


def test_streaming_samples_are_refused_explicitly() -> None:
    with pytest.raises(ValueError):
        detect((value for value in (F(0), F(1))), F(1, 4))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        hypotheses(
            (value for value in (F(0), F(1))), (F(0), F(1)), F(0), F(1), 1, F(1, 4)
        )  # type: ignore[arg-type]
