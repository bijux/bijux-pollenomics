"""Design-matrix counterhistory and interleaved batch control."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.classification.batch_estimability import (
    Sample,
    design_matrix,
    synthetic_batch_svg,
    temporal_contrast_estimable,
)


def test_batch_and_period_confounded_until_interleaved() -> None:
    s = (Sample("s1", "lake-1", "early", "A"), Sample("s2", "lake-1", "late", "B"))
    matrix = design_matrix(s, "A")
    witness = (F(0), F(1), F(-1))
    assert all(
        sum((a * b for a, b in zip(row, witness, strict=True)), F(0)) == 0
        for row in matrix
    )
    assert witness[1] == 1
    assert not temporal_contrast_estimable(s, "A")
    interleaved = (
        *s,
        Sample("s3", "lake-1", "early", "B"),
        Sample("s4", "lake-1", "late", "A"),
    )
    assert temporal_contrast_estimable(interleaved, "A")
    assert temporal_contrast_estimable(tuple(reversed(interleaved)), "A")
    assert temporal_contrast_estimable(interleaved, "B")
    figure = synthetic_batch_svg()
    assert 'points="80,100 170,100 260,150 350,50"' in figure
    assert "Expected log-ratio difference" in figure


def test_unknown_reference_and_duplicate_samples_are_refused() -> None:
    sample = Sample("s1", "lake", "early", "A")
    with pytest.raises(ValueError, match="reference"):
        design_matrix((sample,), "B")
    with pytest.raises(ValueError, match="unique"):
        design_matrix((sample, sample), "A")
