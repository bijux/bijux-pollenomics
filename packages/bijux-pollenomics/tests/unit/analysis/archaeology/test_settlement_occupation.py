"""Joint source-identity and occupation-time controls."""

import csv
from fractions import Fraction as Q
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics.analysis.archaeology import settlement_occupation
from bijux_pollenomics.analysis.archaeology.settlement_occupation import (
    Phase,
    Scenario,
    occupation_bounds,
)


def phase(record: str, site: str, start: int, stop: int) -> Phase:
    """Construct phases under one deliberately broad shared dating claim."""
    return Phase(record, site, Q(900), Q(1100), Q(start), Q(stop))


def scenarios() -> tuple[Scenario, ...]:
    """One real location, two locations, no occupation, and conflicting identity."""
    return (
        Scenario(
            "one-site",
            (
                phase("a1", "A", 950, 975),
                phase("a2", "A", 1040, 1060),
                phase("b", "A", 1080, 1090),
            ),
        ),
        Scenario(
            "two-sites",
            (
                phase("a1", "A", 950, 975),
                phase("a2", "A", 1040, 1060),
                phase("b", "B", 1045, 1075),
            ),
        ),
        Scenario(
            "no-occupation",
            (
                phase("a1", "A", 950, 975),
                phase("a2", "A", 1000, 1010),
                phase("b", "B", 1050, 1050),
            ),
        ),
        Scenario(
            "conflict",
            (
                phase("a1", "A", 950, 975),
                phase("a2", "A", 1040, 1060),
                phase("b", "A", 1045, 1075),
            ),
        ),
    )


def test_joint_extrema_and_actual_simultaneous_occupation() -> None:
    result = occupation_bounds(scenarios(), century=(Q(1000), Q(1100)), instant=Q(1050))
    assert result.concurrent == (0, 2)
    assert result.peak == (1, 2)
    assert result.site_time == (Q(10), Q(50))
    assert result.new_sites == (0, 1)
    assert result.witnesses == (
        ("no-occupation",),
        ("two-sites",),
        ("one-site", "no-occupation"),
        ("two-sites",),
        ("no-occupation",),
        ("two-sites",),
        ("one-site", "no-occupation"),
        ("two-sites",),
    )
    assert result.rejected == ("conflict",)


def test_half_open_endpoints_and_dates_are_not_occupation() -> None:
    only = (Scenario("s", (phase("x", "A", 1000, 1050),)),)
    result = occupation_bounds(only, century=(Q(1000), Q(1100)), instant=Q(1050))
    assert result.concurrent == (0, 0)
    assert result.site_time == (Q(50), Q(50))
    assert result.new_sites == (1, 1)
    with pytest.raises(ValueError, match="no scenario"):
        occupation_bounds(
            (scenarios()[-1],), century=(Q(1000), Q(1100)), instant=Q(1050)
        )
    bad = Scenario("bad-date", (phase("x", "A", 899, 901),))
    with pytest.raises(ValueError, match="no scenario"):
        occupation_bounds((bad,), century=(Q(1000), Q(1100)), instant=Q(1050))


def test_reject_changing_rosters_and_one_shot_families() -> None:
    with pytest.raises(ValueError, match="same dated source"):
        occupation_bounds(
            (scenarios()[0], Scenario("partial", (phase("a1", "A", 950, 975),))),
            century=(Q(1000), Q(1100)),
            instant=Q(1050),
        )
    with pytest.raises(ValueError):
        occupation_bounds(
            iter(scenarios()), century=(Q(1000), Q(1100)), instant=Q(1050)
        )  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        occupation_bounds(scenarios(), century=(Q(1100), Q(1000)), instant=Q(1050))


def test_lineage_table_and_figure_retain_modeled_phase_witnesses() -> None:
    directory = Path(settlement_occupation.__file__).parent
    with (directory / "settlement-occupation.csv").open(
        encoding="utf-8", newline=""
    ) as source:
        rows = list(csv.DictReader(source))
    actual = {
        (row["scenario"], row["record"]): (
            row["site"],
            Q(row["earliest"]),
            Q(row["latest"]),
            Q(row["start"]),
            Q(row["stop"]),
        )
        for row in rows
    }
    expected = {
        (scenario.name, p.record): (p.site, p.earliest, p.latest, p.start, p.stop)
        for scenario in scenarios()
        for p in scenario.phases
    }
    assert len(rows) == len(expected)
    assert actual == expected
    root = ET.parse(directory / "settlement-occupation.svg").getroot()
    lines = root.findall("{http://www.w3.org/2000/svg}line")
    assert len(lines) == len(expected)
    for line in lines:
        key = (line.attrib["data-scenario"], line.attrib["data-record"])
        start, stop = expected[key][-2:]
        assert Q(line.attrib["x1"]) == 20 + 2 * (start - 900)
        assert Q(line.attrib["x2"]) == 20 + 2 * (stop - 900)
