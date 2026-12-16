"""Preserve tied source leads without admitting shared physical sites."""

from decimal import Decimal
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion import swedish_site_identity as owner

ROOT = Path(__file__).resolve().parents[4]


def test_equal_minima_are_order_independent_and_missing_points_are_unevaluated() -> (
    None
):
    point = (12.9, 56.8)
    exact = (Decimal("12.9"), Decimal("56.8"))
    sites = [
        {"sequence": name, "row": row, "point": point, "point_exact": exact}
        for row, name in [(998, "HOLK"), (1000, "KALV"), (1044, "TRAL")]
    ]
    for population in (sites, list(reversed(sites)), [sites[1], sites[2], sites[0]]):
        leads, distance, status = owner._nearest_leads(point, exact, population)
        assert [site["sequence"] for site in leads] == ["HOLK", "KALV", "TRAL"]
        assert distance == 0
        assert status == "represented_coordinate_tie"
    assert owner._nearest_leads(None, None, sites) == ([], None, "not_evaluated")
    assert owner._nearest_leads(point, exact, []) == ([], None, "not_evaluated")


def test_float_collision_does_not_claim_equal_source_coordinates() -> None:
    point = (12.9, 56.8)
    exact = (Decimal("12.9"), Decimal("56.8"))
    distinct = (Decimal("12.90000000000000000001"), Decimal("56.8"))
    sites = [
        {"sequence": "A", "row": 1, "point": point, "point_exact": exact},
        {"sequence": "B", "row": 2, "point": point, "point_exact": distinct},
    ]
    leads, distance, status = owner._nearest_leads(point, exact, sites)
    assert [site["sequence"] for site in leads] == ["A", "B"]
    assert distance == 0
    assert status == "computed_distance_tie"


def test_separated_singleton_remains_a_computed_lead() -> None:
    exact = (Decimal("12"), Decimal("56"))
    sites = [
        {
            "sequence": "near",
            "row": 1,
            "point": (12.1, 56.0),
            "point_exact": (Decimal("12.1"), Decimal("56")),
        },
        {
            "sequence": "far",
            "row": 2,
            "point": (13.0, 56.0),
            "point_exact": (Decimal("13"), Decimal("56")),
        },
    ]
    leads, distance, status = owner._nearest_leads((12.0, 56.0), exact, sites)
    assert [site["sequence"] for site in leads] == ["near"]
    assert distance is not None and distance > 0
    assert status == "single_computed_lead"


def test_invalid_source_coordinates_are_refused() -> None:
    for coordinates in ([True, 56], [181, 56], [12, 91]):
        geometry = {
            "type": "Point",
            "crs": {"properties": {"name": "EPSG:4326"}},
            "coordinates": coordinates,
        }
        with pytest.raises(ValueError):
            owner.point_geometry({"geography": json.dumps(geometry)})


def test_retained_sources_keep_ties_and_refuse_transfer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workbook = ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx"
    receipt = ROOT / "data/landclim/raw/landclim_sources.json"
    projection = (
        ROOT / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json"
    )
    sites = ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json"
    rows, report = owner.compare(workbook, receipt, projection, sites)
    original = owner.published_sites
    monkeypatch.setattr(
        owner, "published_sites", lambda *args: list(reversed(original(*args)))
    )
    reversed_rows, _ = owner.compare(workbook, receipt, projection, sites)
    assert rows == reversed_rows
    assert report["neotoma_swedish_candidate_sites"] == 77
    tied = {
        r["neotoma_site_id"]: r
        for r in rows
        if len(r["nearest_landclim_candidates"]) > 1
    }
    assert set(tied) == {
        "neotoma:site:3102",
        "neotoma:site:3435",
        "neotoma:site:28144",
        "neotoma:site:28857",
        "neotoma:site:28859",
        "neotoma:site:28874",
    }
    target = tied["neotoma:site:28857"]
    assert target["nearest_landclim_sequence"] is None
    assert target["nearest_landclim_candidates"] == ["HOLK", "KALV", "TRAL"]
    assert target["nearest_landclim_target_coincident"] is True
    assert target["same_name_sequence"] == "TRAL"
    assert all(
        row["nearest_landclim_status"] == "represented_coordinate_tie"
        for row in tied.values()
    )
    assert all(
        row["identity_decision"] == "not_established"
        and row["radius_transfer"] == "refused"
        for row in rows
    )


def test_duplicate_workbook_sequence_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from zipfile import ZipFile

    workbook = tmp_path / "landclim.xlsx"
    with ZipFile(workbook, "w"):
        pass
    receipt = tmp_path / "receipt.json"
    receipt.write_text(
        json.dumps(
            {
                "assets": [
                    {
                        "filename": workbook.name,
                        "dataset_id": "937075",
                        "sha256": owner.digest(workbook),
                    }
                ]
            }
        )
    )
    header = dict(
        zip(
            "ABCDEFHIK",
            [
                "SiteName",
                "csvfilename",
                "siteType",
                "siteradius",
                "londd",
                "latdd",
                "LCGRID_ID",
                "Country",
                "DataRestricted/NotRestriced",
            ],
            strict=True,
        )
    )
    first = {"A": "one", "B": "SAME", "E": "12", "F": "56", "I": "Sweden"}
    second = {"A": "two", "B": "SAME", "E": "13", "F": "56", "I": "Sweden"}

    def fake_rows(_archive: object, member: str) -> list[tuple[int, dict[str, str]]]:
        if member.endswith("sheet1.xml"):
            return [(1, {"A": "siteradius", "B": "radius of the site in meters"})]
        return [(1, header), (2, first), (3, second)]

    monkeypatch.setattr(owner, "sheet_rows", fake_rows)
    with pytest.raises(ValueError, match="sequence identity is duplicated"):
        owner.published_sites(workbook, receipt)
    first["E"] = "NaN"
    with pytest.raises(ValueError, match="outside geographic bounds"):
        owner.published_sites(workbook, receipt)


def test_cli_publishes_source_bound_ties(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    output = tmp_path / "result"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "swedish_site_identity",
            "--workbook",
            str(ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx"),
            "--receipt",
            str(ROOT / "data/landclim/raw/landclim_sources.json"),
            "--projection",
            str(
                ROOT
                / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json"
            ),
            "--sites",
            str(ROOT / "data/neotoma/relational/surfaces/sites/part-00001.json"),
            "--output",
            str(output),
        ],
    )
    assert owner.main() == 0
    report = json.loads((output / "nearest-ties.json").read_text())
    assert report["producer_sha256"] == owner.digest(Path(owner.__file__))
    assert report["candidate_sites"] == 77
    assert len(report["tied_sites"]) == 6
    assert report["same_name_tied_sites"] == 1
    same_name_tie = next(
        row
        for row in report["tied_sites"]
        if row["neotoma_site_id"] == "neotoma:site:28874"
    )
    assert [item["sequence"] for item in same_name_tie["same_name_candidates"]] == [
        "STOR",
        "STORA",
    ]
    target = next(
        row
        for row in report["tied_sites"]
        if row["neotoma_site_id"] == "neotoma:site:28857"
    )
    assert target["candidates"] == [
        {"sequence": "HOLK", "source_row": 998},
        {"sequence": "KALV", "source_row": 1000},
        {"sequence": "TRAL", "source_row": 1044},
    ]
    assert target["target_coincident"] is True
    assert target["radius_transfer"] == "refused"


def test_normalized_projection_matches_published_workbook_at_declared_precision() -> (
    None
):
    from collections import Counter
    import csv

    workbook = ROOT / "data/landclim/raw/landclim_ii_site_metadata.xlsx"
    receipt = ROOT / "data/landclim/raw/landclim_sources.json"
    sites = owner.published_sites(workbook, receipt)
    expected = {f"937075:{site['sequence']}": site["point_exact"] for site in sites}
    projection = ROOT / "data/landclim/normalized/nordic_pollen_site_sequences.csv"
    with projection.open(newline="") as stream:
        selected = [
            row for row in csv.DictReader(stream) if row["record_id"] in expected
        ]
    assert Counter(row["record_id"] for row in selected) == Counter(expected.keys())
    quantum = Decimal("0.000001")
    for row in selected:
        source_point = expected[row["record_id"]]
        assert (Decimal(row["longitude"]), Decimal(row["latitude"])) == tuple(
            value.quantize(quantum) for value in source_point
        )
