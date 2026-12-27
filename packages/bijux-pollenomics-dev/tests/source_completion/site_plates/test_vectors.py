"""Independently rebuild positions and accessible row meanings from the exports."""

from copy import deepcopy
from decimal import Decimal
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.accessibility import (
    overview,
    panel_table,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.font import (
    font_resources,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.layout import (
    panels,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.records import (
    plate_records,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.svg import (
    vector_documents,
)

from .test_records import fixture


class Table(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.headers = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "tr" and a.get("id"):
            self.ids.add(str(a["id"]))
        if tag == "th" and a.get("scope") in {"row", "col"}:
            self.headers += 1


def test_zero_unknown_positions_and_row_links_are_rebuildable() -> None:
    d, obs, samples = fixture()
    d["registered_samples"] = 3
    for i, (depth, value, state) in enumerate(
        [
            ("20", None, "unreported_not_measured_zero"),
            ("30", "2", "reported_positive"),
        ],
        5,
    ):
        s = {**samples[0], "sample_id": f"neotoma:sample:{i}", "depth": depth}
        samples.append(s)
        obs.append(
            {
                **obs[0],
                **s,
                "observation_id": None if value is None else str(i),
                "exact_numeric_value": value,
                "observation_status": state,
            }
        )
    records = plate_records(d, obs, samples)
    ps = panels(records)
    font, _, meta = font_resources()
    svg, printing = vector_documents(records, ps, font, {"font": meta})
    root = ET.fromstring(svg)
    source = [r for r in ps[0].rows]
    assert [r["marker"] for r in source] == ["zero", "unknown", "positive"]
    assert [r["plot_x"] for r in source] == [0, 0.5, 1]
    assert [r["plot_y"] for r in source] == [0, -0.06, 1]
    ids = set()
    for p in ps:
        parser = Table()
        parser.feed(panel_table(records, p).decode())
        assert parser.ids == {r["figure_row_id"] for r in p.rows}
        assert parser.headers >= 8
        ids.update(parser.ids)
    ns = {"s": "http://www.w3.org/2000/svg"}
    for mark in root.findall(".//s:a", ns):
        assert mark.attrib["data-row-id"] in ids
    assert not root.findall(".//s:polyline", ns)
    assert b"svg{display:block}" in printing
    assert "Ångermanälvens".encode() in svg and "Ångermanälvens".encode() in overview(
        records, ps
    )
    assert len({r["figure_row_id"] for p in ps for r in p.rows}) == sum(
        len(p.rows) for p in ps
    )


def test_unplottable_value_does_not_shift_another_sources_mark() -> None:
    d, obs, samples = fixture()
    d["registered_samples"] = 2
    samples[0]["depth"] = None
    obs[0].update(
        depth=None, exact_numeric_value="100", observation_status="reported_positive"
    )
    s = {**samples[0], "sample_id": "neotoma:sample:5", "depth": "10"}
    samples.append(s)
    obs.append({**obs[0], **s, "observation_id": "second", "exact_numeric_value": "2"})
    p = panels(plate_records(d, obs, samples))[0]
    assert p.rows[0]["plot_x"] is None
    assert p.rows[1]["plot_x"] == 0.5 and p.rows[1]["plot_y"] == 1
    assert p.value_max == "2"


def test_extreme_finite_depths_stay_exact_and_drawing_coordinates_bounded() -> None:
    d, obs, samples = fixture()
    samples[0]["depth"] = Decimal("1e1000000")
    obs[0]["depth"] = samples[0]["depth"]
    p = panels(plate_records(d, obs, samples))[0]
    assert p.rows[0]["depth"] == "1E+1000000" and p.rows[0]["plot_x"] == 0.5


def test_model_owner_failure_stays_nonnumeric_and_is_accessible() -> None:
    d, obs, samples = fixture()
    d["planned_products"] = [
        {
            "role": "local",
            "status": "numerical_refusal",
            "next_action": "Synthetic failed fit; no local cover result",
        }
    ]
    r = plate_records(d, obs, samples)
    p = next(p for p in panels(r) if p.role == "local")
    row = p.rows[0]
    assert row["value"] is None and row["status"] == "unavailable"
    assert "failed fit" in panel_table(r, p).decode()


def test_source_units_and_datasets_have_separate_panels() -> None:
    d, obs, samples = fixture()
    extra = deepcopy(obs[0])
    extra.update(observation_id="other-unit", source_unit="source-percent")
    obs.append(extra)
    r = plate_records(d, obs, samples)
    ps = [p for p in panels(r) if p.role == "observed"]
    assert len(ps) == 2 and {p.unit for p in ps} == {"NISP", "source-percent"}
