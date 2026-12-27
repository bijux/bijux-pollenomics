"""Adverse controls for geography, candidate cardinality and source claims."""

from __future__ import annotations

from copy import deepcopy
import csv
from decimal import Decimal
import io
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from zipfile import ZipFile

import pytest

from bijux_pollenomics.collection.sources.landclim.publication_rows import (
    PublicationRow,
)
from bijux_pollenomics.collection.sources.rootsi import RootsiSiteMetadataClaim
from bijux_pollenomics_dev.source_completion.publication_bridge.claims import (
    claim_graph,
)
from bijux_pollenomics_dev.source_completion.publication_bridge.inputs import (
    capture_review_receipt,
    native_grid_points,
    require_review_receipt_unchanged,
    workbook_availability,
)
from bijux_pollenomics_dev.source_completion.publication_bridge.precision import (
    region_candidates,
    written_region,
)
from bijux_pollenomics_dev.source_completion.publication_bridge.publication import (
    csv_bytes,
    publish,
    unresolved_html,
)
from bijux_pollenomics_dev.source_completion.publication_bridge.roster import (
    bridge_rows,
)


def native(
    number: int, sequence: str, country: str, grid: int, count: str
) -> PublicationRow:
    """Represent a source-owned sequence row with a separate count claim."""
    return PublicationRow(
        "937075",
        "source.xlsx",
        "a" * 64,
        "Metadata",
        number,
        tuple(
            {
                "A": sequence,
                "B": sequence,
                "E": "14",
                "F": "57",
                "H": str(grid),
                "I": country,
                "L": count,
            }.items()
        ),
        (),
    )


def root(number: int, name: str, count: int | None) -> RootsiSiteMetadataClaim:
    """Create an explicitly quarantined synthetic metadata claim."""
    return RootsiSiteMetadataClaim(
        source_row_number=number,
        country_native="SWE",
        site_name=name,
        site_id_native=f"s{number}",
        record_id_native=f"r{number}",
        sample_count_claim=count,
        site_label=name,
        observation_workbook_claim=None,
        latitude_dms_claim="57.00.00N",
        latitude_decimal_claim=Decimal(57),
        longitude_dms_claim="14.00.00E",
        longitude_decimal_claim=Decimal(14),
        elevation_m_claim=None,
        site_area_ha_claim=None,
        site_radius_m_claim=None,
        date_count_claim=None,
        basin_type_claim=None,
        source_values=(),
        unsupported_values=(),
    )


def graph_inputs() -> tuple[
    list[dict[str, Any]],
    list[dict[str, str]],
    tuple[RootsiSiteMetadataClaim, ...],
    list[dict[str, Any]],
]:
    """Include true zero, a missing count and both unmatched directions."""
    natives = (native(1, "ONE", "Sweden", 10, "0"), native(2, "TWO", "Sweden", 11, "4"))
    bridge = bridge_rows(
        natives,
        [{"record_id": f"937075:{s}", "country": "Sweden"} for s in ("ONE", "TWO")],
        {10: (14, 57), 11: (15, 58)},
        {(14, 57): "Sweden", (15, 58): "Norway"},
    )
    publications = [
        {
            "publication_worksheet_row": i,
            "publication_site_name_raw": s,
            "publication_sequence_raw": s,
            "publication_sample_count_raw": c,
            "publication_country_raw": "Sweden",
            "metadata_candidates": [{"rootsi_source_row": 2}] if i == 1 else [],
        }
        for i, s, c in ((1, "ONE", "0"), (2, "TWO", "4"))
    ]
    crosses = [
        {
            "rootsi_source_row": str(i),
            "rootsi_sequence_label_raw": s,
            "rootsi_site_name_raw": s,
            "rootsi_sample_count_claim": c,
            "publication_candidate_rows_json": json.dumps([1] if i == 2 else []),
            "typed_workbook_member": "",
        }
        for i, s, c in ((2, "ONE", "0"), (3, "UNMATCHED", ""))
    ]
    return (
        publications,
        crosses,
        (root(2, "ONE", 0), root(3, "UNMATCHED", None)),
        bridge,
    )


def test_both_geographic_antijoins_preserve_original_rows() -> None:
    """Country selection cannot remove either side of a boundary difference."""
    rows = (
        native(1, "SWEDISH", "Sweden", 10, "40"),
        native(2, "FOREIGN", "Norway", 11, "63"),
    )
    normalized = [
        {"record_id": "937075:SWEDISH", "country": "Sweden"},
        {"record_id": "937075:FOREIGN", "country": "Norway"},
    ]
    result = bridge_rows(
        rows, normalized, {10: (12, 56), 11: (19, 68)}, {(19, 68): "Sweden"}
    )
    assert [r["geography_relation"] for r in result] == [
        "swedish_outside_selected_centres",
        "external_inside_selected_centres",
    ]
    assert result[0]["centre_country"] == "not_in_retained_centre_frame"
    assert all(r["individual_window_contribution"] == "unresolved" for r in result)
    removed = bridge_rows(rows, normalized, {}, {})
    assert [r["source_id"] for r in removed] == [r["source_id"] for r in result]
    assert all(r["verified_released_estimate_contribution"] is False for r in removed)


def test_duplicate_and_lost_source_identities_refused() -> None:
    """Equal row totals cannot conceal a repeated or missing publication owner."""
    row = native(1, "ONE", "Sweden", 10, "1")
    with pytest.raises(ValueError, match="repeats"):
        bridge_rows((row, row), [], {}, {})
    with pytest.raises(ValueError, match="identities lost"):
        bridge_rows(
            (row,), [{"record_id": "937075:OTHER", "country": "Sweden"}], {}, {}
        )


def test_missing_count_is_not_zero_and_both_unmatched_sets_survive() -> None:
    """Partial known-count subtotals cannot become complete Rootsi totals."""
    rows, summary = claim_graph(*graph_inputs(), {}, {})
    assert summary["rootsi_full_claim_total"] is None
    assert summary["rootsi_known_claim_subtotal"] == 0
    assert summary["rootsi_known_count_rows"] == 1
    assert summary["rootsi_missing_count_rows"] == 1
    assert summary["publication_only_rows"] == summary["rootsi_only_rows"] == 1
    assert rows[0]["claim_difference"] is None
    assert rows[-1]["rootsi_sample_claim"] is None
    assert rows[-1]["claim_difference"] is None
    publication_only = next(
        row for row in rows if row["candidate_relation"] == "publication_only"
    )
    assert publication_only["coordinate_candidate_rootsi_rows"] == [2, 3]
    assert (
        len(rows[-1]["coordinate_identity_review"]["coordinate_candidate_source_ids"])
        == 2
    )
    assert rows[-1]["physical_core_equivalence_admitted"] is False


def test_eke_claims_are_not_a_comparable_count_difference() -> None:
    """EKE42 and25 remain separate source claims without common count-domain evidence."""
    publication, crosses, roots, bridge = graph_inputs()
    publication[0]["publication_sample_count_raw"] = "42"
    bridge[0]["reported_sample_count_raw"] = "42"
    bridge[0]["reported_sample_claim"] = 42
    crosses[0]["rootsi_sample_count_claim"] = "25"
    from dataclasses import replace

    roots = (replace(roots[0], sample_count_claim=25), roots[1])
    rows, _ = claim_graph(publication, crosses, roots, bridge, {}, {})
    assert rows[0]["candidate_relation"] == "unique_reciprocal_metadata_candidate"
    assert rows[0]["publication_sample_claim"] == 42
    assert rows[0]["rootsi_sample_claim"] == 25
    assert rows[0]["claim_difference"] is None
    assert (
        rows[0]["difference_scope"]
        == "refused_same_core_count_and_endpoint_definitions_unverified"
    )


def test_competing_graph_edges_are_retained_without_count_difference() -> None:
    """One-to-many candidates remain visible in both directions."""
    publication, crosses, roots, bridge = graph_inputs()
    publication[1]["metadata_candidates"] = [{"rootsi_source_row": 2}]
    crosses[0]["publication_candidate_rows_json"] = "[1,2]"
    rows, _ = claim_graph(publication, crosses, roots, bridge, {}, {})
    linked = [r for r in rows if r["rootsi_row"] == 2]
    assert len(linked) == 2
    assert all(r["candidate_publication_rows"] == [1, 2] for r in linked)
    assert all(r["claim_difference"] is None for r in linked)
    assert all(
        r["candidate_relation"] == "ambiguous_metadata_candidates" for r in linked
    )


def test_graph_reciprocity_and_native_count_owner_required() -> None:
    """A one-sided edge or a same-total source swap must fail before publication."""
    publication, crosses, roots, bridge = graph_inputs()
    bad = deepcopy(crosses)
    bad[0]["publication_candidate_rows_json"] = "[]"
    with pytest.raises(ValueError, match="directions disagree"):
        claim_graph(publication, bad, roots, bridge, {}, {})
    publication[0]["publication_sample_count_raw"] = "4"
    publication[1]["publication_sample_count_raw"] = "0"
    with pytest.raises(ValueError, match="native owner"):
        claim_graph(publication, crosses, roots, bridge, {}, {})


def test_written_precision_retains_competitors_without_core_admission() -> None:
    """Supported angular spelling does not prove a CRS, survey accuracy or core."""
    candidates = [
        {"source_id": k, "latitude_raw": "57", "longitude_raw": "14"}
        for k in ("first", "second")
    ]
    report = region_candidates("57.00.00N", "14.00.00E", candidates)
    assert report["coordinate_candidate_source_ids"] == ["first", "second"]
    assert report["physical_identity_status"] == "unresolved_competing_candidates"
    assert report["physical_core_equivalence_admitted"] is False
    assert written_region("57.60.00N", "latitude") is None
    assert written_region("57.000000000000003", "latitude") is None
    assert written_region("14.00.00N", "longitude") is None
    assert (
        region_candidates(None, None, candidates)["precision_status"]
        == "unsupported_rounding_region"
    )


def test_outside_written_region_does_not_become_a_physical_match() -> None:
    """Matching a name or sample claim cannot overrule an incompatible location."""
    report = region_candidates(
        "57.00.00N",
        "14.00.00E",
        [{"source_id": "same-name", "latitude_raw": "57", "longitude_raw": "14.75"}],
    )
    assert report["coordinate_candidate_source_ids"] == []
    assert report["physical_core_equivalence_admitted"] is False


def grid_archive(rows: str) -> bytes:
    """Build published grid-window rows with unchanged native identifiers."""
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("TW1.csv", "LCGRID_ID,lonDD,latDD\n" + rows)
    return stream.getvalue()


@pytest.mark.parametrize(
    "rows", ["1,14,57\n1,15,57\n", "1,nan,57\n", "0,14,57\n", "1,#N/A,57\n"]
)
def test_native_grid_owner_and_coordinates_are_not_coerced(rows: str) -> None:
    """Inconsistent, non-finite and partly missing grid coordinates are refused."""
    with pytest.raises(ValueError):
        native_grid_points(grid_archive(rows))


def test_missing_grid_coordinates_remain_unresolved() -> None:
    """A source missing marker is not a point at zero latitude or longitude."""
    assert native_grid_points(grid_archive("1,#N/A,#N/A\n")) == {}


def test_csv_retains_missing_counts_and_nested_candidate_lists() -> None:
    """CSV consumers can distinguish a blank claim from a represented zero."""
    raw = csv_bytes(
        [
            {"count": None, "status": "missing", "candidates": [1, 2]},
            {"count": 0, "status": "reported", "candidates": []},
        ]
    )
    assert b',missing,"[1, 2]"' in raw
    assert b"0,reported,[]" in raw


def test_publication_rejects_existing_and_external_destinations(tmp_path: Path) -> None:
    """A review run cannot replace existing evidence or escape artifacts."""
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "artifacts/existing").mkdir()
    with pytest.raises(ValueError):
        publish(tmp_path, tmp_path / "artifacts/existing", {}, [])
    with pytest.raises(ValueError):
        publish(tmp_path, tmp_path / "outside", {}, [])


def test_download_missing_state_and_changed_bytes_are_distinct(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An absent retained download remains visible, while changed bytes are refused."""
    from bijux_pollenomics_dev.source_completion.publication_bridge import inputs

    monkeypatch.setattr(
        inputs,
        "read_rootsi_cell_review",
        lambda *args, **kwargs: SimpleNamespace(
            accounting={"scientifically_admitted_observations": 0}
        ),
    )
    typed = tmp_path / "typed"
    typed.mkdir()
    original = b"source"
    record = {
        "archive_member": "rootsi/ONE.xls",
        "bytes": len(original),
        "sha256": inputs.digest(original),
    }
    (typed / "workbooks.json").write_text(json.dumps([record]))
    source = tmp_path / "downloads/rootsi/ONE.xls"
    assert workbook_availability(typed, tmp_path / "downloads") == {
        "rootsi/ONE.xls": "missing_retained_workbook"
    }
    source.parent.mkdir(parents=True)
    source.write_bytes(original)
    assert workbook_availability(typed, tmp_path / "downloads") == {
        "rootsi/ONE.xls": "retained_bytes_verified_observations_unadmitted"
    }
    source.write_bytes(b"alter!")
    with pytest.raises(ValueError, match="typed review owner"):
        workbook_availability(typed, tmp_path / "downloads")


def test_bool_row_identity_and_duplicate_native_row_refused() -> None:
    """Python integer aliases must not authenticate distinct worksheet owners."""
    publications, crosses, roots, bridge = graph_inputs()
    publications[0]["publication_worksheet_row"] = True
    with pytest.raises(ValueError, match="exact positive integer"):
        claim_graph(publications, crosses, roots, bridge, {}, {})
    publications, crosses, roots, bridge = graph_inputs()
    with pytest.raises(ValueError, match="source identity"):
        claim_graph(publications, crosses, roots, bridge + [bridge[0]], {}, {})


@pytest.mark.parametrize("text", ["=1+1", "@SUM(1)", "-command()"])
def test_csv_source_text_cannot_become_a_formula(text: str) -> None:
    """Source identifiers remain data when opened by spreadsheet consumers."""
    with pytest.raises(ValueError, match="spreadsheet"):
        csv_bytes([{"source_name": text}])


def test_native_missing_marker_and_negative_number_remain_literal() -> None:
    """A source dash marker and a represented negative coordinate are inert data."""
    assert (
        csv_bytes([{"coordinate": "-", "other": "-12.5"}])
        == b"coordinate,other\n-,-12.5\n"
    )
    assert csv_bytes([{"coordinate": "-10.20.59E"}]) == b"coordinate\n-10.20.59E\n"


@pytest.mark.parametrize("name", ["predecessor.json", "current.json"])
def test_receipt_replacement_cannot_relabel_used_source(
    tmp_path: Path, name: str
) -> None:
    """A late receipt swap cannot replace the captured, authenticated input hash."""
    from bijux_pollenomics_dev.source_completion.publication_bridge.inputs import digest

    path = tmp_path / name
    original = b'{"epoch":"captured"}'
    path.write_bytes(original)
    captured = capture_review_receipt(path, digest(original))
    path.write_bytes(b'{"epoch":"replacement"}')
    with pytest.raises(ValueError, match="changed during"):
        require_review_receipt_unchanged(path, captured)
    with pytest.raises(ValueError, match="declared identity"):
        capture_review_receipt(path, digest(original))
    assert digest(captured) == digest(original)


def foreign_graph_inputs() -> tuple[
    list[dict[str, Any]],
    list[dict[str, str]],
    tuple[RootsiSiteMetadataClaim, ...],
    list[dict[str, Any]],
]:
    """Keep one Swedish row unlinked beside a foreign reciprocal candidate."""
    publication, crosses, roots, bridge = graph_inputs()
    publication[0]["metadata_candidates"] = []
    publication[1]["metadata_candidates"] = [{"rootsi_source_row": 2}]
    publication[1]["publication_country_raw"] = "Norway"
    bridge[1]["reported_country_raw"] = "Norway"
    bridge[1]["reported_country"] = "Norway"
    crosses[0]["publication_candidate_rows_json"] = "[2]"
    return publication, crosses[:1], roots[:1], bridge


@pytest.mark.parametrize("country", ["Norway", ""])
def test_external_only_edge_preserves_swedish_and_rootsi_populations(
    country: str,
) -> None:
    publication, crosses, roots, bridge = foreign_graph_inputs()
    publication[1]["publication_country_raw"] = country
    bridge[1]["reported_country_raw"] = country
    bridge[1]["reported_country"] = country
    rows, summary = claim_graph(publication, crosses, roots, bridge, {}, {})
    assert {row["publication_row"] for row in rows} == {1, None}
    assert {row["rootsi_row"] for row in rows} == {2, None}
    assert summary["publication_rows"] == summary["publication_only_rows"] == 1
    assert summary["rootsi_rows"] == summary["rootsi_only_rows"] == 1
    assert summary["candidate_edges"] == 0
    assert summary["external_candidate_edges"] == 1
    linked = next(row for row in rows if row["rootsi_row"] == 2)
    assert linked["candidate_publication_rows"] == []
    assert linked["external_publication_candidate_rows"] == [2]
    assert linked["publication_sample_claim"] is None
    assert linked["rootsi_sample_claim"] == 0
    assert linked["claim_difference"] is None
    assert linked["physical_core_equivalence_admitted"] is False
    csv_rows = list(csv.DictReader(io.StringIO(csv_bytes(rows).decode())))
    assert json.loads(csv_rows[-1]["external_publication_candidate_rows"]) == [2]
    html = unresolved_html({"claims": rows, "counts": summary, "source_sha256": {}})
    assert b"external_publication_candidate_rows" in html and b"[2]" in html


def test_foreign_competitor_does_not_make_a_swedish_candidate_unique() -> None:
    publication, crosses, roots, bridge = foreign_graph_inputs()
    publication[0]["metadata_candidates"] = [{"rootsi_source_row": 2}]
    crosses[0]["publication_candidate_rows_json"] = "[1,2]"
    rows, summary = claim_graph(publication, crosses, roots, bridge, {}, {})
    assert len(rows) == 1
    assert rows[0]["candidate_publication_rows"] == [1]
    assert rows[0]["external_publication_candidate_rows"] == [2]
    assert rows[0]["candidate_relation"] == "ambiguous_metadata_candidates"
    assert summary["candidate_edges"] == summary["external_candidate_edges"] == 1
    assert summary["rootsi_only_rows"] == 0
    assert rows[0]["claim_difference"] is None
    assert rows[0]["physical_core_equivalence_admitted"] is False


def test_foreign_only_edition_keeps_all_rootsi_rows() -> None:
    publication, crosses, roots, bridge = foreign_graph_inputs()
    publication[0]["publication_country_raw"] = "Norway"
    bridge[0]["reported_country_raw"] = "Norway"
    bridge[0]["reported_country"] = "Norway"
    rows, summary = claim_graph(publication, crosses, roots, bridge, {}, {})
    assert len(rows) == 1 and rows[0]["publication_row"] is None
    assert rows[0]["external_publication_candidate_rows"] == [2]
    assert summary["publication_rows"] == summary["candidate_edges"] == 0
    assert summary["rootsi_rows"] == summary["rootsi_only_rows"] == 1


def test_foreign_edges_still_require_native_ownership_and_reciprocity() -> None:
    publication, crosses, roots, bridge = foreign_graph_inputs()
    crosses[0]["publication_candidate_rows_json"] = "[]"
    with pytest.raises(ValueError, match="directions disagree"):
        claim_graph(publication, crosses, roots, bridge, {}, {})
    crosses[0]["publication_candidate_rows_json"] = "[2]"
    publication[1]["publication_sample_count_raw"] = "8"
    with pytest.raises(ValueError, match="native owner"):
        claim_graph(publication, crosses, roots, bridge, {}, {})
