"""Fieldwork preparation payload and Markdown contract tests."""

from copy import deepcopy
from pathlib import Path

import pytest

from bijux_pollenomics.analysis import (
    build_lake_fieldwork_preparation_payload,
    render_lake_fieldwork_preparation_markdown,
    render_lake_fieldwork_preparation_section,
)

from .support import _report


def test_csv_preserves_existing_bytes_when_a_later_row_is_invalid(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.analysis.review.fieldwork.lake_fieldwork_preparation_packets.csv_output import (
        write_csv,
    )

    report = _report()
    valid = build_lake_fieldwork_preparation_payload(report)
    invalid = deepcopy(valid)
    del invalid["rows"][1]["scenario_ranks"]["40km"]
    target = tmp_path / "preparation.csv"
    target.write_bytes(b"previous evidence\n")
    target.chmod(0o640)

    with pytest.raises(KeyError, match="40km"):
        write_csv(target, report, top_n=20, build_payload=lambda *_a, **_k: invalid)
    assert target.read_bytes() == b"previous evidence\n"

    write_csv(target, report, top_n=20, build_payload=lambda *_a, **_k: valid)
    assert target.read_text(encoding="utf-8").startswith("fieldwork_rank,")
    assert len(target.read_text(encoding="utf-8").splitlines()) == 3
    assert target.stat().st_mode & 0o777 == 0o640


def test_csv_preserves_destination_when_atomic_replace_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.analysis.review.fieldwork.lake_fieldwork_preparation_packets import (
        csv_output,
    )

    report = _report()
    payload = build_lake_fieldwork_preparation_payload(report)
    target = tmp_path / "preparation.csv"
    target.write_bytes(b"previous evidence\n")

    def fail_replace(*_args: object) -> None:
        raise OSError("replacement failed")

    monkeypatch.setattr(csv_output.os, "replace", fail_replace)
    with pytest.raises(OSError, match="replacement failed"):
        csv_output.write_csv(
            target, report, top_n=20, build_payload=lambda *_a, **_k: payload
        )
    assert target.read_bytes() == b"previous evidence\n"
    assert list(tmp_path.iterdir()) == [target]


def test_csv_refuses_a_symlink_destination(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.review.fieldwork.lake_fieldwork_preparation_packets.csv_output import (
        write_csv,
    )

    report = _report()
    payload = build_lake_fieldwork_preparation_payload(report)
    original = tmp_path / "original.csv"
    original.write_bytes(b"previous evidence\n")
    target = tmp_path / "link.csv"
    target.symlink_to(original)
    with pytest.raises(ValueError, match="symlinked"):
        write_csv(target, report, top_n=20, build_payload=lambda *_a, **_k: payload)
    assert target.is_symlink()
    assert original.read_bytes() == b"previous evidence\n"


def test_network_alignment_does_not_change_fieldwork_score_or_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.analysis.review.fieldwork import (
        lake_fieldwork_preparation_packets as preparation,
    )

    report = _report()
    original = build_lake_fieldwork_preparation_payload(report)
    monkeypatch.setattr(
        preparation, "palaeopen_alignment_posture", lambda **_: "not_established"
    )
    altered = build_lake_fieldwork_preparation_payload(report)
    assert [row["palaeopen_alignment_posture"] for row in altered["rows"]] == [
        "not_established"
    ] * len(original["rows"])
    for field in (
        "lake_registry_id",
        "fieldwork_rank",
        "fieldwork_shortlist_score",
        "aggregate_score",
        "preparation_posture",
    ):
        assert [row[field] for row in altered["rows"]] == [
            row[field] for row in original["rows"]
        ]


def test_network_alignment_is_not_an_admitted_source_family() -> None:
    from bijux_pollenomics.collection.contracts.families.registry import (
        build_source_family_contracts,
    )

    source_keys = {row.source_key for row in build_source_family_contracts()}
    assert "neotoma" in source_keys
    assert "sead" in source_keys
    assert "palaeopen" not in source_keys


def test_lake_fieldwork_preparation_payload_keeps_identity_and_interoperability_visible() -> (
    None
):
    payload = build_lake_fieldwork_preparation_payload(_report())
    markdown = render_lake_fieldwork_preparation_markdown(payload)
    section = render_lake_fieldwork_preparation_section(
        json_name="sweden_lake_fieldwork_preparation_v66.json",
        csv_name="sweden_lake_fieldwork_preparation_v66.csv",
        markdown_name="sweden_lake_fieldwork_preparation_v66.md",
    )

    assert payload["schema_version"] == "sweden-lake-fieldwork-preparation.v2"
    assert payload["row_count"] == 2
    assert payload["rows"][0]["fieldwork_rank"] == 1
    assert payload["rows"][1]["fieldwork_rank"] == 2
    assert payload["rows"][0]["fieldwork_shortlist_score"] > 0.0
    assert payload["rows"][0]["lake_registry_id"] == "test-lake-clear"
    assert payload["rows"][0]["lake_name_status"] == "official_register_name"
    assert payload["rows"][0]["preparation_posture"] == "fieldwork_review_ready"
    assert payload["rows"][0]["human_context_posture"] == "core_human_adna_context"
    assert payload["rows"][0]["palaeopen_alignment_posture"] == "high"
    assert payload["rows"][0]["scenario_consistency_posture"] == "high"
    assert payload["rows"][0]["scenario_top20_presence_count"] == 6
    assert payload["rows"][0]["sampling_posture"] == "sampling_lake_candidate"
    assert payload["rows"][0]["google_maps_url"].startswith(
        "https://www.google.com/maps/search/"
    )
    assert (
        payload["rows"][1]["identity_posture"] == "duplicate_name_resolution_required"
    )
    assert payload["rows"][1]["preparation_posture"] == "identity_resolution_required"
    assert "Fieldwork ordering rule" in markdown
    assert "Fieldwork rank" in markdown
    assert "Fieldwork shortlist score" in markdown
    assert "Lake registry id" in markdown
    assert "official_register_name" in markdown
    assert "Sweden lake fieldwork preparation" in markdown
    assert "Sampling rule" in markdown
    assert "Human context rule" in markdown
    assert "Scenario consistency rule" in markdown
    assert "Lake Fieldwork Preparation" in section
