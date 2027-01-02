"""Check finite metric regularity witnesses and the common-mask range."""

from fractions import Fraction as F
from pathlib import Path
from xml.etree import ElementTree

import pytest

from bijux_pollenomics.analysis.uncertainty.spatial_lipschitz import (
    area_enclosure,
    finite_envelopes,
)

POSITIONS = (0, 1, 2, 10)
DISTANCES = tuple(tuple(F(abs(a - b)) for b in POSITIONS) for a in POSITIONS)
OBSERVATIONS = ((0, F(1, 5), F(1, 5)), (2, F(4, 5), F(4, 5)))


def test_sharp_witnesses_and_area_match_uncertainty_figure() -> None:
    envelope = finite_envelopes(DISTANCES, OBSERVATIONS, F(3, 10))
    assert envelope == (
        (F(1, 5), F(1, 5)),
        (F(1, 2), F(1, 2)),
        (F(4, 5), F(4, 5)),
        (F(0), F(1)),
    )
    assert area_enclosure(envelope, (F(1),) * 4) == (F(3, 8), F(5, 8))
    for endpoint in (0, 1):
        field = tuple(bounds[endpoint] for bounds in envelope)
        assert all(
            abs(field[i] - field[j]) <= F(3, 10) * DISTANCES[i][j]
            for i in range(4)
            for j in range(4)
        )
        assert all(lo <= field[index] <= hi for index, lo, hi in OBSERVATIONS)
    figure = (
        Path(__file__).resolve().parents[4]
        / "src/bijux_pollenomics/analysis/uncertainty/spatial-lipschitz.svg"
    )
    lines = (
        ElementTree.parse(figure)
        .getroot()
        .findall(".//{http://www.w3.org/2000/svg}line")
    )
    assert [
        (int(line.get("y1", "-1")), int(line.get("y2", "-1"))) for line in lines
    ] == [(80, 80), (50, 50), (20, 20), (0, 100)]


def test_inconsistent_zero_regular_and_invalid_metric_controls() -> None:
    with pytest.raises(ValueError, match="incompatible"):
        finite_envelopes(DISTANCES, OBSERVATIONS, F(1, 10))
    assert (
        finite_envelopes(DISTANCES, ((0, F(1, 2), F(1, 2)),), F(0))
        == ((F(1, 2), F(1, 2)),) * 4
    )
    with pytest.raises(ValueError, match="metric"):
        finite_envelopes(((F(0), F(1)), (F(2), F(0))), ((0, F(0), F(0)),), F(1))
    with pytest.raises(ValueError):
        area_enclosure(((F(0), F(1)),), (F(0),))
