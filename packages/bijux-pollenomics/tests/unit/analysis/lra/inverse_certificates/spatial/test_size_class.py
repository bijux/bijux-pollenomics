"""Keep source-owned radius alternatives through a named threshold."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spatial.size_class import (
    RadiusInterval,
    Threshold,
    classify,
    kilometres_to_metres,
)


def test_alternative_sources_and_crossing_threshold() -> None:
    threshold = Threshold("synthetic-method", "response-choice", F(100))
    rows = (
        RadiusInterval("source-a", "radius-80", F(80), F(80)),
        RadiusInterval("source-a", "radius-239", F(239), F(239)),
        RadiusInterval("source-b", "radius-70", F(70), F(70)),
        RadiusInterval("source-b", "radius-600", F(600), F(600)),
        RadiusInterval("synthetic", "uncertain", F(90), F(110)),
    )
    result = classify(rows, threshold)
    assert result.status == "qualified"
    assert result.options == (
        ("source-a", "radius-80", ("small",)),
        ("source-a", "radius-239", ("large",)),
        ("source-b", "radius-70", ("small",)),
        ("source-b", "radius-600", ("large",)),
        ("synthetic", "uncertain", ("small", "large")),
    )


def test_touching_threshold_and_missing_inputs() -> None:
    threshold = Threshold("synthetic", "method", F(100))
    rows = (
        RadiusInterval("a", "below-to-equal", F(80), F(100)),
        RadiusInterval("b", "equal-only", F(100), F(100)),
    )
    assert classify(rows, threshold).options == (
        ("a", "below-to-equal", ("small", "large")),
        ("b", "equal-only", ("large",)),
    )
    assert classify(rows, None).status == "missing_threshold"
    assert classify((), threshold).status == "missing_geometry"
    assert kilometres_to_metres(F(1, 10)) == 100
    with pytest.raises(ValueError):
        RadiusInterval("a", "bad", F(0), F(1))
    with pytest.raises(ValueError):
        Threshold("a", "method", F(0))
