from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.pasture.finite_fiber import History, bounds


def family():
    old = (F(1, 4), F(1, 4), F(1, 4), F(1, 4))
    return (
        History(
            "pasture-expands", old, (F(3, 8), F(1, 8), F(1, 4), F(1, 4)), F(1), F(1)
        ),
        History("natural-open", old, (F(1, 8), F(3, 8), F(1, 4), F(1, 4)), F(1), F(1)),
        History("different-response", old, old, F(2), F(1)),
        History(
            "pasture-specific",
            (F(1, 2), F(1, 8), F(1, 4), F(1, 8)),
            (F(1, 2), F(1, 8), F(1, 4), F(1, 8)),
            F(1),
            F(1),
            F(1),
            F(0),
        ),
    )


def test_sharp_joint_fiber_and_proxy():
    obs = ((F(1, 2), F(1, 4)),) * 2
    assert bounds(family(), obs) == (
        -F(1, 8),
        F(1, 8),
        ("natural-open",),
        ("pasture-expands",),
    )
    assert bounds(family(), obs, new_pasture_proxy=F(3, 8)) == (
        F(1, 8),
        F(1, 8),
        ("pasture-expands",),
        ("pasture-expands",),
    )
    assert bounds(family(), obs, new_pasture_proxy=F(1, 2)) == (
        F(0),
        F(0),
        ("pasture-specific",),
        ("pasture-specific",),
    )
    assert bounds(family(), ((F(0), F(0)),) * 2) is None


def test_overlap_infeasibility_is_not_normalized_away():
    invalid = History(
        "overlap", (F(1), F(1), F(0), F(0)), (F(1), F(0), F(0), F(0)), F(1), F(1)
    )
    with pytest.raises(ValueError):
        bounds((invalid,), ((F(1), F(0)),) * 2)
    zero = History(
        "zero", (F(0), F(0), F(0), F(1)), (F(0), F(0), F(0), F(1)), F(1), F(1)
    )
    assert bounds((zero,), ((F(0), F(0)),) * 2) == (F(0), F(0), ("zero",), ("zero",))


def test_published_synthetic_table_and_figure_follow_witnesses():
    import csv
    from pathlib import Path
    from xml.etree import ElementTree

    from bijux_pollenomics.analysis.lra.pasture import finite_fiber

    directory = Path(finite_fiber.__file__).parent
    with (directory / "pasture-fiber.csv").open(newline="", encoding="utf-8") as stream:
        rows = {row["history"]: row for row in csv.DictReader(stream)}
    for history in (family()[0], family()[1], family()[3]):
        row = rows[history.identity]
        assert F(row["old_pasture"]) == history.old[0]
        assert F(row["new_pasture"]) == history.new[0]
        assert F(row["old_natural_open"]) == history.old[1]
        assert F(row["new_natural_open"]) == history.new[1]
        assert F(row["pasture_change"]) == history.new[0] - history.old[0]
        assert F(row["grass_response"]) == history.grass_response
        assert F(row["cereal_response"]) == history.cereal_response
        assert F(row["pasture_grass"]) == history.pasture_grass
        assert F(row["natural_grass"]) == history.natural_grass
    svg = ElementTree.parse(directory / "pasture-fiber.svg").getroot()
    assert "plus one eighth" in svg.attrib["aria-label"]
    assert "minus one eighth" in svg.attrib["aria-label"]


def test_one_shot_history_and_inconsistent_observation_container_are_refused():
    obs = ((F(1, 2), F(1, 4)),) * 2
    with pytest.raises(ValueError):
        bounds(iter(family()), obs)
    with pytest.raises(ValueError):
        bounds(family(), list(obs))
