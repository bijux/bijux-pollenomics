"""Finite pseudometric envelopes and area-weighted attaining fields."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.inverse_certificates.spatial.anisotropic_envelopes import (
    Cell,
    Measurement,
    envelopes,
)


def test_two_observations_and_area_weighted_bounds() -> None:
    cells = (
        Cell("a", F(0), F(0), F(1, 3)),
        Cell("b", F(1), F(9), F(1, 3)),
        Cell("c", F(2), F(0), F(1, 3)),
    )
    obs = (
        Measurement("a", "source-a", F(1, 4), F(1, 4)),
        Measurement("c", "source-c", F(3, 4), F(3, 4)),
    )
    result = envelopes(cells, obs, F(1, 2))
    assert result is not None
    assert result.rows == (
        ("a", F(1, 4), F(1, 4), "observed"),
        ("b", F(1, 4), F(3, 4), "model_bound"),
        ("c", F(3, 4), F(3, 4), "observed"),
    )
    assert (result.lower_mean, result.upper_mean) == (F(5, 12), F(7, 12))
    for coordinate in (1, 2):
        for i, first in enumerate(cells):
            for j, second in enumerate(cells):
                assert abs(
                    result.rows[i][coordinate] - result.rows[j][coordinate]
                ) <= F(1, 2) * abs(first.x - second.x)
        assert result.rows[0][coordinate] == F(1, 4)
        assert result.rows[2][coordinate] == F(3, 4)


def test_zero_gradient_singular_coordinates_and_missing_inputs() -> None:
    cells = (Cell("a", F(0), F(0), F(1, 2)), Cell("b", F(0), F(4), F(1, 2)))
    first = Measurement("a", "a", F(1, 3), F(1, 3))
    result = envelopes(cells, (first,), F(0))
    assert result is not None and result.lower_mean == result.upper_mean == F(1, 3)
    assert envelopes(cells, (), F(1)) is None
    assert envelopes(cells, (first,), None) is None
    # Nonzero y displacement has zero pseudometric distance.
    with pytest.raises(ValueError, match="conflict"):
        envelopes(cells, (first, Measurement("b", "b", F(2, 3), F(2, 3))), F(1))


def test_uncertain_intervals_and_invalid_frames() -> None:
    cells = (Cell("a", F(0), F(0), F(1)),)
    result = envelopes(cells, (Measurement("a", "s", F(1, 4), F(3, 4)),), F(1))
    assert result is not None and (result.lower_mean, result.upper_mean) == (
        F(1, 4),
        F(3, 4),
    )
    with pytest.raises(ValueError):
        envelopes((Cell("a", F(0), F(0), F(1, 2)),), (), F(1))
    with pytest.raises(ValueError):
        envelopes(cells, (Measurement("unknown", "s", F(0), F(1)),), F(1))


def test_support_map_is_accessible_and_matches_synthetic_bounds() -> None:
    from pathlib import Path
    from xml.etree import ElementTree

    from bijux_pollenomics.analysis.lra.inverse_certificates.spatial import (
        anisotropic_envelopes,
    )

    path = Path(anisotropic_envelopes.__file__).with_name("anisotropic-support.svg")
    root = ElementTree.parse(path).getroot()
    text = " ".join(root.itertext())
    assert root.attrib["role"] == "img"
    assert "[5/12, 7/12]" in text
    assert "model bound" in text


def test_malformed_cells_and_source_keys_are_refused() -> None:
    good = (Cell("a", F(0), F(0), F(1)),)
    with pytest.raises(ValueError):
        envelopes((Cell([], F(0), F(0), F(1)),), (), F(1))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        envelopes(good, (Measurement([], "source", F(0), F(1)),), F(1))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        envelopes(good, None, F(1))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        envelopes(good, (), F(-1))
