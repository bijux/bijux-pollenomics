"""Bind cross-project candidate links to explicit source snapshots."""

from hashlib import sha256
import json
from pathlib import Path

import pytest

from bijux_pollenomics.adna.projects.sample_master import (
    cross_project_ownership as owner,
)


def fixture(tmp_path: Path) -> tuple[Path, str, str]:
    data = tmp_path / "data"
    root = data / "adna/governance/source_library"
    (root / "projects").mkdir(parents=True)
    roster = b"project_accession,recovered_sample_count\nP1,1\nP2,2\n"
    (root / "project_sample_master_completeness.csv").write_bytes(roster)
    for project in ("P1", "P2"):
        row = {
            "project_accession": project,
            "repo_stable_sample_id": project + ":a",
            "archive_native_sample_id": "SAME",
            "preferred_sample_label": "label-" + project,
            "sample_lineage_path": "source",
            "sample_lineage_locator": "row1",
            "sample_identity_resolution": "ambiguous",
            "sample_evidence_status": "direct_table_extracted",
        }
        doc = {
            "schema_version": "animal-project-sample-master.v1",
            "project_accession": project,
            "recovered_sample_count": 1,
            "rows": [row],
        }
        path = root / "projects" / project / "sample_master.json"
        path.parent.mkdir()
        path.write_text(json.dumps(doc))
    return data, sha256(roster).hexdigest(), bundle(root)


def bundle(root: Path) -> str:
    content = "".join(
        f"{p.parent.name}\t{sha256(p.read_bytes()).hexdigest()}\n"
        for p in sorted((root / "projects").glob("*/sample_master.json"))
    )
    return sha256(content.encode()).hexdigest()


def test_candidates_keep_source_rows_and_count_mismatch(tmp_path: Path) -> None:
    data, roster, master = fixture(tmp_path)
    report = owner.build_cross_project_owner_candidates(
        data, roster_sha256=roster, master_bundle_sha256=master
    )
    assert report["candidate_group_count"] == 1 and report["master_row_count"] == 2
    row = report["candidates"][0]
    assert (
        row["relationship"] == "candidate" and row["archive_native_sample_id"] == "SAME"
    )
    assert [r["preferred_sample_label"] for r in row["observations"]] == [
        "label-P1",
        "label-P2",
    ]
    assert report["recovered_count_mismatches"] == [
        {
            "project_accession": "P2",
            "roster_recovered": 2,
            "master_recovered": 1,
            "master_rows": 1,
        }
    ]


def test_modified_master_and_roster_are_refused(tmp_path: Path) -> None:
    data, roster, master = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    path = root / "projects/P1/sample_master.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="bundle pin"):
        owner.build_cross_project_owner_candidates(
            data, roster_sha256=roster, master_bundle_sha256=master
        )
    with pytest.raises(ValueError, match="roster differs"):
        owner.build_cross_project_owner_candidates(
            data, roster_sha256="0" * 64, master_bundle_sha256=master
        )


def test_duplicate_row_and_different_native_case_do_not_merge(tmp_path: Path) -> None:
    data, roster, master = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    path = root / "projects/P2/sample_master.json"
    doc = json.loads(path.read_bytes())
    doc["rows"][0]["archive_native_sample_id"] = "same"
    path.write_text(json.dumps(doc))
    result = owner.build_cross_project_owner_candidates(
        data, roster_sha256=roster, master_bundle_sha256=bundle(root)
    )
    assert result["candidate_group_count"] == 0
    doc["rows"].append(dict(doc["rows"][0]))
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="duplicated"):
        owner.build_cross_project_owner_candidates(
            data, roster_sha256=roster, master_bundle_sha256=bundle(root)
        )


def test_duplicate_project_and_unsafe_project_names_refuse(tmp_path: Path) -> None:
    data, _, master = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    for payload in (
        b"project_accession,recovered_sample_count\nP1,1\nP1,1\n",
        b"project_accession,recovered_sample_count\n../P1,1\n",
    ):
        (root / "project_sample_master_completeness.csv").write_bytes(payload)
        with pytest.raises(ValueError, match="roster identity"):
            owner.build_cross_project_owner_candidates(
                data,
                roster_sha256=sha256(payload).hexdigest(),
                master_bundle_sha256=master,
            )


def test_retained_candidates_expose_roster_discrepancies() -> None:
    from bijux_pollenomics.core.repository import repository_data_root

    report = owner.build_cross_project_owner_candidates(
        repository_data_root(__file__),
        roster_sha256="1e40668e4541e323049b23ec405fac8db78d7068d22f74a1cab99c44d87dbaac",
        master_bundle_sha256="0207b260f30758673b08a12c8f0d3e595aca086fcb4d14f1369673d27e0f35d1",
    )
    assert (
        report["project_count"],
        report["master_row_count"],
        report["candidate_group_count"],
    ) == (40, 1493, 54)
    assert sum(len(group["observations"]) for group in report["candidates"]) == 108
    assert (
        report["candidate_observation_count"],
        report["single_project_observation_count"],
        report["unresolved_native_identity_count"],
    ) == (108, 1087, 298)
    assert (
        sum(
            report[name]
            for name in (
                "candidate_observation_count",
                "single_project_observation_count",
                "unresolved_native_identity_count",
            )
        )
        == report["master_row_count"]
    )
    assert all(group["relationship"] == "candidate" for group in report["candidates"])
    assert [
        (row["project_accession"], row["roster_recovered"], row["master_recovered"])
        for row in report["recovered_count_mismatches"]
    ] == [("PRJEB19970", 15, 16), ("PRJEB44430", 248, 264), ("PRJEB90261", 73, 74)]
    candidate = next(
        row
        for row in report["candidates"]
        if row["archive_native_sample_id"] == "CGG_1_016168"
    )
    assert [row["project_accession"] for row in candidate["observations"]] == [
        "PRJEB19970",
        "PRJEB31613",
    ]


def test_duplicate_json_member_and_foreign_row_refuse(tmp_path: Path) -> None:
    data, roster, _ = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    path = root / "projects/P2/sample_master.json"
    original = path.read_text()
    path.write_text(
        original.replace(
            '"schema_version":', '"schema_version": "forged", "schema_version":', 1
        )
    )
    with pytest.raises(ValueError, match="Duplicate sample-master"):
        owner.build_cross_project_owner_candidates(
            data, roster_sha256=roster, master_bundle_sha256=bundle(root)
        )
    document = json.loads(original)
    document["rows"][0]["project_accession"] = "P1"
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="row project differs"):
        owner.build_cross_project_owner_candidates(
            data, roster_sha256=roster, master_bundle_sha256=bundle(root)
        )


def test_cli_emits_pinned_candidate_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import sys

    data, roster, master = fixture(tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cross_project_ownership",
            str(data),
            "--roster-sha256",
            roster,
            "--master-bundle-sha256",
            master,
        ],
    )
    owner.main()
    report = json.loads(capsys.readouterr().out)
    assert (
        report["roster_sha256"] == roster and report["master_bundle_sha256"] == master
    )
    assert report["candidates"][0]["relationship"] == "candidate"


def test_compound_native_values_remain_unresolved(tmp_path: Path) -> None:
    data, roster, _ = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    for project in ("P1", "P2"):
        path = root / "projects" / project / "sample_master.json"
        document = json.loads(path.read_bytes())
        document["rows"][0]["archive_native_sample_id"] = "A || B"
        path.write_text(json.dumps(document))
    report = owner.build_cross_project_owner_candidates(
        data, roster_sha256=roster, master_bundle_sha256=bundle(root)
    )
    assert report["candidate_group_count"] == 0
    assert report["unresolved_native_identity_count"] == 2
    assert all(
        row["reason"] == "multiple_native_values"
        and row["archive_native_sample_id"] == "A || B"
        for row in report["unresolved_native_identities"]
    )


def test_missing_and_null_native_fields_remain_distinct(tmp_path: Path) -> None:
    data, roster, _ = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    for project in ("P1", "P2"):
        path = root / "projects" / project / "sample_master.json"
        document = json.loads(path.read_bytes())
        if project == "P1":
            del document["rows"][0]["archive_native_sample_id"]
        else:
            document["rows"][0]["archive_native_sample_id"] = None
        path.write_text(json.dumps(document))
    report = owner.build_cross_project_owner_candidates(
        data, roster_sha256=roster, master_bundle_sha256=bundle(root)
    )
    assert [
        (row["source_field_present"], row["reason"])
        for row in report["unresolved_native_identities"]
    ] == [(False, "native_id_missing_field"), (True, "native_id_null")]
    assert report["candidate_group_count"] == 0


def test_native_id_whitespace_is_not_a_cross_project_join(tmp_path: Path) -> None:
    data, roster, _ = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    path = root / "projects/P2/sample_master.json"
    document = json.loads(path.read_bytes())
    document["rows"][0]["archive_native_sample_id"] = " SAME "
    path.write_text(json.dumps(document))
    report = owner.build_cross_project_owner_candidates(
        data, roster_sha256=roster, master_bundle_sha256=bundle(root)
    )
    assert report["candidate_group_count"] == 0
    assert report["single_project_observation_count"] == 2


def test_row_counts_reconcile_beyond_agreeing_declarations(tmp_path: Path) -> None:
    """Matching declarations can still disagree with represented eligible rows."""
    data, _, _ = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    roster_path = root / "project_sample_master_completeness.csv"
    roster = b"project_accession,recovered_sample_count\nP1,2\nP2,0\n"
    roster_path.write_bytes(roster)
    for project, recovered, kind in (
        ("P1", 2, "biological_sample"),
        ("P2", 0, "sequencing_experiment_accession"),
    ):
        path = root / "projects" / project / "sample_master.json"
        document = json.loads(path.read_bytes())
        document["recovered_sample_count"] = recovered
        document["rows"][0]["source_native_identity_kind"] = kind
        path.write_text(json.dumps(document))
    result = owner.build_cross_project_owner_candidates(
        data,
        roster_sha256=sha256(roster).hexdigest(),
        master_bundle_sha256=bundle(root),
    )
    assert result["recovered_count_mismatches"] == []
    rows = {
        row["project_accession"]: row
        for row in result["conditional_row_reconciliation"]
    }
    assert rows["P1"]["known_recovered_rows"] == 1
    assert (
        rows["P1"]["roster_comparison"] == rows["P1"]["master_comparison"] == "differs"
    )
    assert rows["P2"]["experiment_rows"] == 1
    assert (
        rows["P2"]["roster_comparison"] == rows["P2"]["master_comparison"] == "matches"
    )
    candidate = result["candidates"][0]
    assert candidate["relationship"] == "candidate"
    assert [
        row["source_native_identity_kind"] for row in candidate["observations"]
    ] == ["biological_sample", "sequencing_experiment_accession"]
    assert all(
        row["sample_lineage_path"] == "source" for row in candidate["observations"]
    )


def test_unknown_kinds_are_inconclusive_and_keep_source_lineage(tmp_path: Path) -> None:
    """Missing, null and unrecognized kinds must not become recovered samples."""
    data, roster, _ = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    path = root / "projects/P1/sample_master.json"
    document = json.loads(path.read_bytes())
    document["rows"][0]["source_native_identity_kind"] = None
    extra = dict(
        document["rows"][0],
        repo_stable_sample_id="P1:b",
        source_native_identity_kind="unknown-kind",
        archive_native_sample_id=None,
    )
    extra.pop("sample_lineage_path")
    extra["sample_lineage_locator"] = None
    document["rows"].append(extra)
    path.write_text(json.dumps(document))
    result = owner.build_cross_project_owner_candidates(
        data, roster_sha256=roster, master_bundle_sha256=bundle(root)
    )
    first = next(
        row
        for row in result["conditional_row_reconciliation"]
        if row["project_accession"] == "P1"
    )
    assert first["unknown_kind_rows"] == 2
    assert (
        first["row_count_status"]
        == first["master_comparison"]
        == first["roster_comparison"]
        == "inconclusive"
    )
    candidate = result["candidates"][0]["observations"]
    assert [row["source_native_identity_kind_status"] for row in candidate] == [
        "null",
        "missing",
    ]
    unresolved = result["unresolved_native_identities"][0]
    assert unresolved["source_native_identity_kind_status"] == "unrecognized"
    assert unresolved["source_lineage"]["path"]["status"] == "missing"
    assert unresolved["source_lineage"]["locator"]["status"] == "null"
    document["rows"].reverse()
    path.write_text(json.dumps(document))
    reordered = owner.build_cross_project_owner_candidates(
        data, roster_sha256=roster, master_bundle_sha256=bundle(root)
    )
    assert (
        reordered["conditional_row_reconciliation"]
        == result["conditional_row_reconciliation"]
    )
    assert reordered["candidates"] == result["candidates"]
    assert (
        reordered["unresolved_native_identities"]
        == result["unresolved_native_identities"]
    )
    document["rows"][0]["sample_lineage_locator"] = []
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="lineage"):
        owner.build_cross_project_owner_candidates(
            data, roster_sha256=roster, master_bundle_sha256=bundle(root)
        )


def test_empty_and_malformed_identity_kinds_are_not_silently_recovered(
    tmp_path: Path,
) -> None:
    """An empty kind is unknown and a non-text kind is malformed."""
    data, roster, _ = fixture(tmp_path)
    root = data / "adna/governance/source_library"
    path = root / "projects/P1/sample_master.json"
    document = json.loads(path.read_bytes())
    document["rows"][0]["source_native_identity_kind"] = ""
    path.write_text(json.dumps(document))
    result = owner.build_cross_project_owner_candidates(
        data, roster_sha256=roster, master_bundle_sha256=bundle(root)
    )
    first = result["conditional_row_reconciliation"][0]
    assert first["unknown_kind_rows"] == 1
    assert first["row_count_status"] == "inconclusive"
    document["rows"][0]["source_native_identity_kind"] = False
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="Native identity kind"):
        owner.build_cross_project_owner_candidates(
            data, roster_sha256=roster, master_bundle_sha256=bundle(root)
        )
