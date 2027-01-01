"""Exact atlas enclosures and one shared finite physical field."""

import csv
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
from xml.etree import ElementTree

import pytest

from bijux_pollenomics.analysis.land_cover.atlas_consistency import (
    Cell,
    Constraint,
    Field,
    Target,
    common_fields,
    compare_summary,
    global_conflict,
    national_enclosure,
)

TARGET = Target("early-to-late", "cereal", "fraction", "synthetic-exact-mask")
AXIS = ("west", "coast", "empty-fragment")


def _cells() -> tuple[Cell, ...]:
    return (
        Cell("west", Q(1), Q(1, 5), Q(2, 5), Q(1, 100), Q(1, 100)),
        Cell("coast", Q(1), Q(2, 5), Q(3, 5), Q(1, 100), Q(1, 100)),
        Cell("empty-fragment", Q(0), Q(0), Q(1), Q(0), Q(0)),
    )


def test_outward_integration_target_identity_and_figure() -> None:
    assert national_enclosure(_cells()) == (Q(7, 25), Q(13, 25))
    assert compare_summary(_cells(), TARGET, TARGET, Q(1, 2)) == "within-enclosure"
    assert compare_summary(_cells(), TARGET, TARGET, Q(3, 4)) == "outside-enclosure"
    assert (
        compare_summary(
            _cells(),
            TARGET,
            Target("other-period", "cereal", "fraction", "synthetic-exact-mask"),
            Q(1, 2),
        )
        == "incompatible-target"
    )
    assert (
        compare_summary(
            _cells(),
            TARGET,
            Target("early-to-late", "grass", "fraction", "synthetic-exact-mask"),
            Q(1, 2),
        )
        == "incompatible-target"
    )
    zero = (Cell("empty", Q(0), Q(0), Q(1), Q(0), Q(0)),)
    with pytest.raises(ValueError, match="positive area"):
        national_enclosure(zero)
    with pytest.raises(ValueError):
        national_enclosure(iter(_cells()))  # type: ignore[arg-type]

    root = Path(__file__).parents[4] / "src/bijux_pollenomics/analysis/land_cover"
    with (root / "atlas-consistency.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows == [
        {
            "name": "national enclosure",
            "lower": "7/25",
            "upper": "13/25",
            "unit": "fraction",
        },
        {
            "name": "national summary",
            "lower": "1/2",
            "upper": "1/2",
            "unit": "fraction",
        },
    ]
    svg = ElementTree.parse(root / "atlas-consistency.svg").getroot()
    bars = {
        node.attrib["data-name"]: node.attrib
        for node in svg
        if "data-name" in node.attrib
    }
    for row in rows:
        bar = bars[row["name"]]
        assert Q(bar["x"]) == 200 * Q(row["lower"])
        assert Q(bar["width"]) == 200 * (Q(row["upper"]) - Q(row["lower"]))


def test_joint_conflict_despite_each_constraint_being_individually_possible() -> None:
    cells = tuple(
        Cell(name, area, Q(0), Q(1), Q(0), Q(0))
        for name, area in zip(AXIS, (Q(1), Q(1), Q(0)), strict=True)
    )
    fields = tuple(
        Field(f"{x}{y}", AXIS, (Q(x), Q(y), Q(0))) for x, y in product((0, 1), repeat=2)
    )
    national = Constraint(
        "national", TARGET, AXIS, (Q(1), Q(1), Q(0)), Q(1, 2), Q(1, 2)
    )
    west = Constraint("west-region", TARGET, AXIS, (Q(1), Q(0), Q(0)), Q(0), Q(0))
    coast = Constraint("coast-lake", TARGET, AXIS, (Q(0), Q(1), Q(0)), Q(0), Q(0))
    overlap = Constraint(
        "overlap-region", TARGET, AXIS, (Q(1), Q(1, 2), Q(0)), Q(0), Q(1)
    )
    assert common_fields(cells, TARGET, fields, (national, west, overlap))[0] == ("01",)
    assert common_fields(cells, TARGET, fields, (national, coast, overlap))[0] == (
        "10",
    )
    accepted, rejected = common_fields(
        cells, TARGET, fields, (national, west, coast, overlap)
    )
    assert accepted == ()
    assert {name for name, _ in rejected} == {"00", "01", "10", "11"}
    assert global_conflict(
        cells, TARGET, (national, west, coast), (Q(-1), Q(1, 2), Q(1, 2))
    )
    assert not global_conflict(
        cells, TARGET, (national, west, coast), (Q(-1), Q(1, 2), Q(1, 3))
    )
    loose_coast = Constraint(
        "coast-loose", TARGET, AXIS, (Q(0), Q(1), Q(0)), Q(0), Q(1)
    )
    assert not global_conflict(
        cells, TARGET, (national, west, loose_coast), (Q(-1), Q(1, 2), Q(1, 2))
    )
    with pytest.raises(ValueError, match="axes"):
        common_fields(
            cells, TARGET, (Field("misaligned", AXIS[::-1], (Q(0), Q(0), Q(0))),), ()
        )
    wrong = Constraint(
        "wrong",
        Target("other-period", "cereal", "fraction", "synthetic-exact-mask"),
        AXIS,
        (Q(1), Q(1), Q(0)),
        Q(0),
        Q(1),
    )
    with pytest.raises(ValueError, match="incompatible"):
        common_fields(cells, TARGET, fields, (wrong,))
    invalid_fragment = Constraint(
        "empty-fragment", TARGET, AXIS, (Q(0), Q(0), Q(1)), Q(0), Q(1)
    )
    with pytest.raises(ValueError, match="positive support"):
        common_fields(cells, TARGET, fields, (invalid_fragment,))
    with pytest.raises(ValueError, match="nonempty"):
        common_fields(cells, TARGET, (), ())
