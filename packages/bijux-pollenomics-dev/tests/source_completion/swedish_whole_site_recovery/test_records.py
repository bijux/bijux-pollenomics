"""Observed source labels and chronology rights remain separate."""

from copy import deepcopy
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.records import (
    build_records,
    reviewed_scope_digest,
)
from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.roster import (
    whole_site_roster,
)
from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.source import (
    SourceReview,
)


def _fixture() -> tuple[SourceReview, list[dict[str, Any]]]:
    def sample(
        n: int, site: int, unit: int, dataset: int, screen: str, use: str
    ) -> dict[str, Any]:
        return {
            "sample_id": f"neotoma:sample:{n}",
            "site_id": f"neotoma:site:{site}",
            "collection_unit_id": f"neotoma:collection-unit:{unit}",
            "dataset_id": f"neotoma:dataset:{dataset}",
            "country_code": "SE",
            "retained_screen_status": screen,
            "source_use_status": use,
        }

    rows = [
        sample(1, 1, 1, 1, "refused", "permitted"),
        sample(2, 1, 2, 2, "refused", "blocked"),
        sample(3, 2, 3, 3, "refused", "permitted"),
        sample(4, 2, 3, 3, "necessary_candidate", "permitted"),
    ]
    roster = whole_site_roster(rows)
    obs = [
        {
            **{
                k: rows[0][k]
                for k in ("sample_id", "site_id", "collection_unit_id", "dataset_id")
            },
            "observation_id": "native:observation:1",
            "source_use_status": "permitted",
            "source_reported_name": "Secale-type",
            "source_element": "pollen",
            "source_element_type": "pollen",
            "source_unit": "NISP",
            "exact_numeric_value": "0",
            "native_pollen_status": "literal_source_pollen",
        },
        {
            **{
                k: rows[1][k]
                for k in ("sample_id", "site_id", "collection_unit_id", "dataset_id")
            },
            "observation_id": "native:observation:2",
            "source_use_status": "blocked",
            "source_reported_name": None,
            "source_element": None,
            "exact_numeric_value": None,
        },
    ]
    counts = {
        "samples": rows,
        "observations": obs,
        "source_use": {
            "purpose": "swedish-observed-site-profiles",
            "permitted": {"neotoma:dataset:1": {}},
            "metadata_authorities": {"neotoma:dataset:1": []},
        },
        "profile_source_metadata": {
            "neotoma:dataset:1": {"site_name": {"value": "Example"}}
        },
    }
    ages = {
        "neotoma:dataset:1": {"status": "refused", "reason": "policy_denied"},
        "neotoma:dataset:2": {
            "status": "permitted",
            "reason": None,
            "samples": {"neotoma:sample:2": {"claims": []}},
            "sample_support": {"2": {"depth": {"present": True, "value": 2}}},
            "chronologies": {"present": True, "value": []},
        },
    }
    fake = cast(
        SourceReview,
        SimpleNamespace(
            counts=counts,
            roster=roster,
            chronologies=ages,
            assert_unchanged=lambda: None,
        ),
    )
    searches = [
        {
            "site_id": rows[n]["site_id"],
            "collection_unit_id": rows[n]["collection_unit_id"],
            "dataset_id": rows[n]["dataset_id"],
            "external_core_binding": "not_established",
            "scientific_chronology_selection": "not_supplied",
            "search_review": "Finite search; core evidence unresolved.",
            "candidate_url": None,
        }
        for n in (0, 1)
    ]
    return fake, searches


def test_count_and_age_refusals_remain_independent_and_partitioned() -> None:
    review, searches = _fixture()
    result = build_records(review, searches)
    by_sample = {row["sample_id"]: row for row in result["samples"]}
    first = by_sample["neotoma:sample:1"]
    second = by_sample["neotoma:sample:2"]
    assert (
        first["source_label_match_count"] == 1
        and first["source_label_matches"][0]["source_value"] == "0"
    )
    assert (
        first["chronology_use_status"] == "refused"
        and first["source_age_claims"] is None
    )
    assert (
        second["source_label_match_count"] is None
        and second["source_label_matches"] is None
    )
    assert (
        second["chronology_use_status"] == "permitted"
        and second["chronology_source_support"]["depth"]["value"] == 2
    )
    assert (
        first["reporting_completeness"]
        == second["reporting_completeness"]
        == "not_established"
    )
    site = result["sites"][0]
    assert site["source_label_match_count"] is None
    assert (
        site["permitted_source_label_match_count"] == 1
        and site["source_search_withheld"] is True
    )
    assert site["source_chronology_models"]["neotoma:dataset:1"] == {
        "status": "refused",
        "reason": "policy_denied",
    }
    assert site["source_chronology_models"]["neotoma:dataset:2"][
        "source_chronologies"
    ] == {"present": True, "value": []}
    assert {row["recovery_disposition"] for row in result["samples"]} == {
        "unresolved_calendar_support"
    }
    assert site["recovery_dispositions"] == {
        "newly_dated": 0,
        "ambiguous_admissible_calendar_assignments": 0,
        "unresolved_calendar_support": 2,
    }
    assert result["screen_summary"]["unresolved_calendar_support"] == 2
    assert result["screen_partition"] == {
        "candidates": ["neotoma:sample:4"],
        "whole_site_exclusions": ["neotoma:sample:1", "neotoma:sample:2"],
        "partial_site_exclusions": ["neotoma:sample:3"],
    }


def test_missing_label_is_not_measured_zero() -> None:
    review, searches = _fixture()
    review.counts["observations"][0]["source_reported_name"] = "Poaceae"
    row = build_records(review, searches)["samples"][0]
    assert (
        row["source_label_match_count"] == 0
        and row["reporting_completeness"] == "not_established"
    )


def test_foreign_search_or_refused_source_values_refuse() -> None:
    review, searches = _fixture()
    wrong = deepcopy(searches)
    wrong[0]["collection_unit_id"] = "neotoma:collection-unit:2"
    with pytest.raises(ValueError, match="unsupported owner"):
        build_records(review, wrong)
    review.counts["observations"][1]["source_reported_name"] = "Secale"
    with pytest.raises(ValueError, match="Refused observation"):
        build_records(review, searches)


def test_actual_product_renderer_exposes_private_limits_and_readable_tables() -> None:
    import csv
    from io import StringIO
    import json
    import xml.etree.ElementTree as ET

    from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.publication import (
        build_products,
    )

    review, searches = _fixture()
    peers = build_products(build_records(review, searches))
    site_rows = list(
        csv.DictReader(StringIO(peers["whole-site-recovery.csv"].decode()))
    )
    sample_rows = list(csv.DictReader(StringIO(peers["sample-evidence.csv"].decode())))
    labels = list(
        csv.DictReader(StringIO(peers["source-label-observations.csv"].decode()))
    )
    assert len(site_rows) == 1 and len(sample_rows) == 2 and len(labels) == 1
    periods = list(csv.DictReader(StringIO(peers["period-gains.csv"].decode())))
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.planning import (
        source_windows,
    )

    assert [row["period"] for row in periods] == list(source_windows())
    assert all(
        row["unit"] == "years BP"
        and row["newly_moved_sites"] == "0"
        and row["newly_dated_levels"] == "0"
        for row in periods
    )
    assert all(
        row["unresolved_sites"] == "1"
        and row["sites_with_any_chronology_refusal"] == "1"
        and row["sites_without_chronology_refusal"] == "0"
        and row["unresolved_levels"] == "2"
        and row["levels_with_chronology_refusal"] == "1"
        and row["levels_without_chronology_refusal"] == "1"
        for row in periods
    )
    assert b"not historical absence or an upper bound" in peers["index.html"]
    assert site_rows[0]["source_label_match_count"] == ""
    assert site_rows[0]["screen_candidates_before"] == "0"
    assert site_rows[0]["screen_candidates_after"] == "0"
    assert site_rows[0]["approved_calendar_placeable_levels"] == "0"
    assert site_rows[0]["newly_dated_samples"] == "0"
    assert site_rows[0]["ambiguous_admissible_calendar_assignments"] == "0"
    assert site_rows[0]["unresolved_calendar_support"] == "2"
    assert all(
        row["recovery_disposition"] == "unresolved_calendar_support"
        for row in sample_rows
    )
    assert (
        labels[0]["source_label"] == "Secale-type" and labels[0]["source_value"] == "0"
    )
    assert b"Missing labels are not measured zeros" in peers["index.html"]
    ET.fromstring(peers["sites/1/age-depth.svg"])
    control = json.loads(peers["scenario-controls.json"])
    assert control["varve"]["shift_per_point"] == [25, 25, 25]
    assert control["point_age_boundary"]["negative_bp"] == "negative_bp"


def test_private_publisher_readback_and_corruption(
    tmp_path: Any, monkeypatch: Any
) -> None:
    import hashlib
    import json
    from pathlib import Path

    from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery import (
        publication,
    )
    from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.reader import (
        read_review,
    )

    review, searches = _fixture()
    dataset = "neotoma:dataset:2"
    review.chronologies[dataset]["sample_support"]["2"]["depth"]["value"] = 1e-5
    scopes = {
        (kind, use)
        for kind in ("chronology", "metadata")
        for use in ("analysis", "internal", "derivative")
    } | {("exports", "internal")}
    review.chronologies[dataset]["authority"] = {
        "purpose": "swedish-chronology-review",
        "records": [
            {
                "request": {
                    "source": {"native_key": dataset},
                    "data_class": kind,
                    "use": use,
                    "purpose": "swedish-chronology-review",
                }
            }
            for kind, use in sorted(scopes)
        ],
    }
    review.source_evidence = SimpleNamespace(input_records=list)  # type: ignore[assignment, misc]
    review.register_sha256 = "a" * 64  # type: ignore[misc]
    review.screen_sha256 = "b" * 64  # type: ignore[misc]
    source = tmp_path / "search.json"
    raw = json.dumps({"entries": searches}).encode()
    source.write_bytes(raw)
    repository = Path.cwd()
    output = tmp_path / "review"
    monkeypatch.setattr(
        publication, "capture_source_review", lambda *args, **kwargs: review
    )
    publication.publish(
        repository=repository,
        raw_root=tmp_path / "raw",
        relational_root=tmp_path / "relational",
        register=tmp_path / "register",
        register_sha256="a" * 64,
        screen=tmp_path / "screen",
        authority=tmp_path / "authority",
        capture_sha256="b" * 64,
        search_path=source,
        search_sha256=hashlib.sha256(raw).hexdigest(),
        expected_scope_sha256=hashlib.sha256(b"[]").hexdigest(),
        output=output,
        command=["synthetic"],
    )
    assert read_review(output)["sample_count"] == 2
    peer = output / "index.html"
    peer.write_bytes(peer.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="differs from its manifest"):
        read_review(output)
    peer.write_bytes(peer.read_bytes()[:-7])
    manifest_path = output / "manifest.json"
    original_manifest = manifest_path.read_bytes()
    review_path = output / "review.json"
    original_review = review_path.read_bytes()
    for target in ("summary", "site"):
        altered = json.loads(original_review)
        if target == "summary":
            altered["screen_summary"]["newly_dated"] = False
        else:
            altered["sites"][0]["recovery_dispositions"]["newly_dated"] = False
        changed = json.dumps(altered).encode()
        review_path.write_bytes(changed)
        manifest = json.loads(original_manifest)
        manifest["product_sha256"]["review.json"] = hashlib.sha256(changed).hexdigest()
        manifest_path.write_text(json.dumps(manifest))
        with pytest.raises(ValueError, match="nonnegative integer"):
            read_review(output)
        review_path.write_bytes(original_review)
        manifest_path.write_bytes(original_manifest)
    for field, value in (
        ("sample_count", True),
        ("count_refused_samples", False),
        ("permitted_source_label_match_count", 9),
    ):
        altered = json.loads(original_review)
        altered["sites"][0][field] = value
        changed = json.dumps(altered).encode()
        review_path.write_bytes(changed)
        manifest = json.loads(original_manifest)
        manifest["product_sha256"]["review.json"] = hashlib.sha256(changed).hexdigest()
        manifest_path.write_text(json.dumps(manifest))
        with pytest.raises(ValueError, match="source site"):
            read_review(output)
        review_path.write_bytes(original_review)
        manifest_path.write_bytes(original_manifest)
    for kind in ("count", "chronology", "metadata"):
        altered = json.loads(original_review)
        manifest = json.loads(original_manifest)
        if kind == "count":
            altered["samples"][1]["count_use_status"] = "unknown"
            altered["samples"][1]["source_label_matches"] = altered["samples"][0][
                "source_label_matches"
            ]
            altered["samples"][1]["source_label_match_count"] = 1
        elif kind == "metadata":
            altered["samples"][0]["metadata_use_status"] = "unknown"
        else:
            altered["samples"][0]["chronology_use_status"] = "unknown"
            manifest["chronology_source_use"]["neotoma:dataset:1"]["status"] = "unknown"
        changed = json.dumps(altered).encode()
        review_path.write_bytes(changed)
        manifest["product_sha256"]["review.json"] = hashlib.sha256(changed).hexdigest()
        manifest_path.write_text(json.dumps(manifest))
        with pytest.raises(ValueError, match="source-use status is unknown"):
            read_review(output)
        review_path.write_bytes(original_review)
        manifest_path.write_bytes(original_manifest)
    altered = json.loads(original_review)
    altered["samples"][0]["reviewed_depth_scope"] = "unknown"
    altered["sites"][0]["reviewed_depth_scope_counts"] = {
        "unknown": 1,
        "not_applicable": 1,
    }
    changed = json.dumps(altered).encode()
    review_path.write_bytes(changed)
    manifest = json.loads(original_manifest)
    manifest["product_sha256"]["review.json"] = hashlib.sha256(changed).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="reviewed depth status is unknown"):
        read_review(output)
    review_path.write_bytes(original_review)
    manifest_path.write_bytes(original_manifest)
    import csv
    from io import StringIO

    period_path = output / "period-gains.csv"
    original_periods = period_path.read_bytes()
    parsed = list(csv.DictReader(StringIO(original_periods.decode())))
    for mutation in ("missing", "duplicate", "bound"):
        rows = deepcopy(parsed)
        if mutation == "missing":
            rows.pop()
        elif mutation == "duplicate":
            rows[-1] = dict(rows[0])
        else:
            rows[0]["older_bp"] = str(int(rows[0]["older_bp"]) + 1)
        text = StringIO(newline="")
        writer = csv.DictWriter(text, fieldnames=list(parsed[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        changed = text.getvalue().encode()
        period_path.write_bytes(changed)
        manifest = json.loads(original_manifest)
        manifest["product_sha256"]["period-gains.csv"] = hashlib.sha256(
            changed
        ).hexdigest()
        manifest_path.write_text(json.dumps(manifest))
        with pytest.raises(ValueError, match="differ from their retained review"):
            read_review(output)
        period_path.write_bytes(original_periods)
        manifest_path.write_bytes(original_manifest)
    for filename, old, new in (
        ("sample-evidence.csv", b"not_supplied", b"approved"),
        ("whole-site-recovery.csv", b"not_supplied", b"approved"),
        (
            "index.html",
            b"Missing labels are not measured zeros",
            b"Missing labels are measured zeros",
        ),
        ("sites/1/age-depth.svg", b"<svg", b'<svg data-altered="yes"'),
    ):
        peer = output / filename
        original = peer.read_bytes()
        assert old in original
        changed = original.replace(old, new, 1)
        peer.write_bytes(changed)
        manifest = json.loads(original_manifest)
        manifest["product_sha256"][filename] = hashlib.sha256(changed).hexdigest()
        manifest_path.write_text(json.dumps(manifest))
        with pytest.raises(ValueError, match="differ from their retained review"):
            read_review(output)
        peer.write_bytes(original)
        manifest_path.write_bytes(original_manifest)

    scoped = deepcopy(searches)
    scoped[1]["source_model_scope"] = {
        "chronology_id": 12,
        "note_sha256": "a" * 64,
        "minimum": "2",
        "maximum": "8",
        "unit": "cm",
    }
    expected_pin = reviewed_scope_digest(scoped)
    scoped[1]["source_model_scope"]["maximum"] = "9"
    changed_search = json.dumps({"entries": scoped}).encode()
    source.write_bytes(changed_search)
    refused_output = tmp_path / "refused"
    with pytest.raises(ValueError, match="scope differs from its declared pin"):
        publication.publish(
            repository=repository,
            raw_root=tmp_path / "raw",
            relational_root=tmp_path / "relational",
            register=tmp_path / "register",
            register_sha256="a" * 64,
            screen=tmp_path / "screen",
            authority=tmp_path / "authority",
            capture_sha256="b" * 64,
            search_path=source,
            search_sha256=hashlib.sha256(changed_search).hexdigest(),
            expected_scope_sha256=expected_pin,
            output=refused_output,
            command=["synthetic"],
        )
    assert not refused_output.exists()


def test_public_publisher_requires_path_based_capture(
    monkeypatch: Any, tmp_path: Any
) -> None:
    from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery import (
        publication,
    )

    captured: list[tuple[Any, ...]] = []
    sentinel = object()
    monkeypatch.setattr(publication, "_owner_snapshot", lambda repository: {})

    def capture(*args: Any, **kwargs: Any) -> Any:
        captured.append((*args, kwargs))
        return sentinel

    def write(*args: Any) -> None:
        assert args[2] is sentinel

    monkeypatch.setattr(publication, "capture_source_review", capture)
    monkeypatch.setattr(publication, "_publish_captured", write)
    publication.publish(
        repository=tmp_path,
        raw_root=tmp_path / "raw",
        relational_root=tmp_path / "relational",
        register=tmp_path / "register",
        register_sha256="a" * 64,
        screen=tmp_path / "screen",
        authority=tmp_path / "authority",
        capture_sha256="b" * 64,
        search_path=tmp_path / "search",
        search_sha256="c" * 64,
        expected_scope_sha256="d" * 64,
        output=tmp_path / "output",
        command=["controlled test"],
    )
    assert len(captured) == 1 and captured[0][0] == tmp_path / "raw"


def test_reviewed_scope_and_priority_are_bound_to_search_owner() -> None:
    review, searches = _fixture()
    searches[0]["review_order"] = 1
    searches[1]["review_order"] = 1
    with pytest.raises(ValueError, match="review order is repeated"):
        build_records(review, searches)
    searches[1]["review_order"] = 0
    searches[1]["source_model_scope"] = {
        "chronology_id": 12,
        "note_sha256": "a" * 64,
        "minimum": "8",
        "maximum": "2",
        "unit": "cm",
    }
    with pytest.raises(ValueError, match="source-model range is invalid"):
        build_records(review, searches)
    searches[1]["source_model_scope"]["minimum"] = "2"
    searches[1]["source_model_scope"]["maximum"] = "8"
    pin = reviewed_scope_digest(searches)
    result = build_records(review, searches, expected_scope_sha256=pin)
    changed = deepcopy(searches)
    changed[1]["source_model_scope"]["maximum"] = "9"
    with pytest.raises(ValueError, match="scope differs from its declared pin"):
        build_records(review, changed, expected_scope_sha256=pin)
    assert (
        result["samples"][1]["reviewed_depth_scope"]
        == "source_note_unavailable_or_changed"
    )


def test_period_design_refuses_missing_duplicate_changed_bounds_and_refused_raw(
    monkeypatch: Any,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution import (
        planning,
    )
    from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery import (
        periods,
    )

    review, searches = _fixture()
    records = build_records(review, searches)
    labels = planning.source_windows()
    for changed in (
        labels[:-1],
        labels[:-1] + (labels[0],),
        ("1-100 BP",) + labels[1:],
    ):
        with monkeypatch.context() as context:
            context.setattr(planning, "source_windows", lambda changed=changed: changed)
            with pytest.raises(ValueError, match="design differs"):
                periods.period_gains(records)
    records["samples"][0]["source_age_claims"] = [{"source_age_value": 1}]
    with pytest.raises(ValueError, match="Refused chronology exposes source fields"):
        periods.period_gains(records)
