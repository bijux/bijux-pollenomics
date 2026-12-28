"""Exercise the Bussjösjön coverage audit with exact retained native evidence."""

from __future__ import annotations

from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import Any

import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.panel_eligibility.coverage import (
    Review,
    evaluate,
    require_declared_routes,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.panel_eligibility.products import (
    figure,
    parquet,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.panel_eligibility.source import (
    DATASET,
    SITE,
    UNIT,
    project_owners,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.parameter_reference.sources import (
    BUS_CASE,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_parameter_transfer.mapping import (
    scenario_input,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_json import (
    decode_neotoma_source,
)

_REPOSITORY = Path(__file__).resolve().parents[6]


@pytest.fixture(scope="module")
def native_review() -> Review:
    """Use the retained native acquisition and conditional report without granting use."""
    raw = (
        _REPOSITORY / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"
    ).read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134"
    )
    native = next(
        row["site"]
        for row in decode_neotoma_source(raw)["rows"]
        if row["site"]["dataset"]["datasetid"] == DATASET
    )
    collection = native["collectionunit"]
    samples = collection["dataset"]["samples"]
    counts = {row["sampleid"]: row["datum"] for row in samples}
    support = {
        "dataset_id": DATASET,
        "site_id": SITE,
        "collection_unit_id": UNIT,
        "chronologies": {"value": collection["chronologies"]},
        "sample_ages": {
            str(row["sampleid"]): {"value": row["ages"]} for row in samples
        },
        "sample_support": {
            str(row["sampleid"]): {
                field: {"value": row[field]} for field in ("depth", "analysisunitid")
            }
            for row in samples
        },
    }
    return evaluate(_REPOSITORY, project_owners(counts, support), {})


def _rows(review: Review, *, younger: int) -> list[dict[str, Any]]:
    return [row for row in review.rows if row["younger_cal_bp1950"] == younger]


def test_exact_panel_comparison_retains_all_windows_and_refusals(
    native_review: Review,
) -> None:
    assert native_review.support["census"] == {
        "source_owners": 69,
        "assigned_owners": 66,
        "occupied_windows": 21,
        "requested_windows": 25,
    }
    assert len(native_review.rows) == 100
    recent = _rows(native_review, younger=0)
    assert [
        (row["scenario_mapped_nisp"], row["excluded_reported_nisp"]) for row in recent
    ] == [(139, 1699), (998, 840), (998, 840), (1018, 820)]
    assert [row["panel_status"] for row in recent] == [
        "literal_parameter_subpanel",
        "conditional_partial",
        "conditional_partial",
        "proxy_only",
    ]
    proxy = recent[-1]
    assert proxy["source_sample_ids"] == [552109, 552110]
    assert proxy["reported_native_nisp"] == 1838
    assert proxy["literal_betula_poaceae_status"] == "unavailable"
    assert proxy["terrestrial_denominator_status"] == "unqualified"
    excluded = {
        row["native_name"]: row["reported_nisp"]
        for row in proxy["excluded_native_labels"]
    }
    assert (excluded["Secale"], excluded["Hordeum-type"]) == (97, 38)
    assert [row for row in proxy["target_counts"] if row["target"] == "Cerealia-t"] == [
        {"target": "Cerealia-t", "scenario_nisp": 20}
    ]
    assert all(
        row[field] == "unidentifiable"
        for row in native_review.rows
        for field in (
            "open_land_status",
            "cereal_status",
            "open_land_minus_cereals_status",
        )
    )
    assert {
        row["sample_id"]
        for row in native_review.support["source_owners"]
        if row["point_state"] == "younger_than_grid"
    } == {552099, 552100, 552116}


def test_same_vector_with_different_native_proxy_owner_is_refused(
    native_review: Review,
) -> None:
    routes = native_review.support["panel_routes"][BUS_CASE]
    actual: Counter[str] = Counter()
    owner_counts = {}
    for owner in native_review.support["source_owners"]:
        if owner["sample_id"] in (552109, 552110):
            owner_counts[owner["sample_id"]] = owner["counts"]
            actual.update(owner["counts"])
    large_grass, plantago = "Poaceae undiff. (>40 µm)", "Plantago lanceolata"
    assert (owner_counts[552110][large_grass], owner_counts[552110][plantago]) == (
        5,
        17,
    )
    assert (owner_counts[552109][large_grass], owner_counts[552109][plantago]) == (
        15,
        3,
    )
    altered = {**routes, large_grass: routes[plantago], plantago: routes[large_grass]}
    source = {"counts": actual, "reported_pollen_NISP_sum": 1838}
    axes = sorted(set(routes.values()))
    published = scenario_input(
        source,
        routes,
        axes,
        sparse_zero_hypothesis=True,
        mutually_exclusive_partition_hypothesis=True,
    )
    changed = scenario_input(
        source,
        altered,
        axes,
        sparse_zero_hypothesis=True,
        mutually_exclusive_partition_hypothesis=True,
    )
    assert published["counts"] == changed["counts"]
    with pytest.raises(ValueError, match="routes differ"):
        require_declared_routes(altered, routes)


def test_response_order_and_parquet_unknowns(native_review: Review) -> None:
    checks = native_review.support["grouping_order"]["profiles"]
    assert len(checks) == 5
    assert all(row["equal_response_control"] for row in checks)
    assert all(
        Fraction(row["separate_response_share"])
        != Fraction(row["premature_common_response_share"])
        for row in checks
    )
    assert checks[0]["difference_percentage_points"] == pytest.approx(0.24963501486368)
    table = pq.read_table(pa.BufferReader(parquet(native_review)))
    assert table.schema.field("scenario_mapped_nisp").type == pa.int64()
    missing = [row for row in table.to_pylist() if row["reported_native_nisp"] is None]
    assert len(missing) == 16
    assert all(
        row["scenario_mapped_nisp"] is None and not row["source_sample_ids"]
        for row in missing
    )
    svg = figure(native_review.rows)
    assert svg.count(b"No source owners") == 16
    assert len({row["figure_mark_id"] for row in table.to_pylist()}) == 100
    assert all(
        f'id="{row["figure_mark_id"]}"'.encode() in svg for row in table.to_pylist()
    )


def test_literal_window_coverage_retains_reported_denominator(
    native_review: Review,
) -> None:
    row = _rows(native_review, younger=0)[0]
    assert row["panel_status"] == "literal_parameter_subpanel"
    assert row["older_cal_bp1950_exclusive"] == 100
    assert row["source_sample_ids"] == [552109, 552110]
    assert row["sample_count"] == 2
    assert row["reported_native_nisp"] == 1838
    assert row["scenario_mapped_nisp"] == 139
    assert sum(item["reported_nisp"] for item in row["excluded_native_labels"]) == 1699
    assert row["excluded_reported_nisp"] == 1699
    assert Fraction(
        row["scenario_mapped_nisp"], row["reported_native_nisp"]
    ) == Fraction(139, 1838)
    assert row["terrestrial_denominator_status"] == "unqualified"


def test_literal_window_refuses_balanced_negative_count_and_wrong_panel_axis(
    native_review: Review,
) -> None:
    row = _rows(native_review, younger=0)[0]
    routes = native_review.support["panel_routes"][row["panel_id"]]
    assert len(routes) == 9 and all(
        source == target for source, target in routes.items()
    )
    targets = sorted(routes.values())
    counts: Counter[str] = Counter()
    for source in native_review.support["source_owners"]:
        if source["sample_id"] in row["source_sample_ids"]:
            counts.update(source["counts"])
    assert counts["Betula"] == 52 and counts["Alnus"] == 90
    assert sum(counts.values()) == 1838

    altered = counts.copy()
    altered["Alnus"] = -1
    altered["Betula"] += 91
    assert sum(altered.values()) == sum(counts.values())
    with pytest.raises(
        ValueError, match="source NISP count must be a nonnegative integer"
    ):
        scenario_input(
            {"counts": altered, "reported_pollen_NISP_sum": 1838},
            routes,
            targets,
            sparse_zero_hypothesis=True,
            mutually_exclusive_partition_hypothesis=True,
        )

    for axis, reason in (
        ([*targets[:-1], targets[0]], "target axis must be unique"),
        ([*targets[:-1], "Secale"], "axis must equal the targets"),
    ):
        with pytest.raises(ValueError, match=reason):
            scenario_input(
                {"counts": counts, "reported_pollen_NISP_sum": 1838},
                routes,
                axis,
                sparse_zero_hypothesis=True,
                mutually_exclusive_partition_hypothesis=True,
            )
