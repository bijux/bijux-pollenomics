"""OpenLand member decisions without requiring a private archive."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest

from bijux_pollenomics.collection.sources.open_land.authority import (
    ADMITTED_CSV_MEMBERS,
    SOURCE_COMMIT,
    SOURCE_DATA_LICENSE,
)
from bijux_pollenomics_dev.source_completion import openland_intake
from bijux_pollenomics_dev.source_completion.openland_intake import (
    classify_member,
    validate_upstream_tree,
)

REPOSITORY = Path(__file__).resolve().parents[4]
TREE = REPOSITORY / "docs/report/source-relations/openland-intake/upstream-tree.json"


def test_pinned_primary_tree_has_exact_source_member_vocabulary() -> None:
    payload = json.loads(TREE.read_bytes())
    blobs = validate_upstream_tree(payload)
    assert payload["sha"] == SOURCE_COMMIT
    assert len(blobs) == 28
    assert {
        f"Land-cover Maps/{Path(member).name}" for member in ADMITTED_CSV_MEMBERS
    }.issubset(blobs)


def test_partial_or_replaced_primary_tree_is_refused() -> None:
    payload = json.loads(TREE.read_bytes())
    for mutation in ("truncated", "sha", "missing_blob"):
        changed = deepcopy(payload)
        if mutation == "truncated":
            changed["truncated"] = True
        elif mutation == "sha":
            changed["sha"] = "0" * 40
        else:
            changed["tree"] = changed["tree"][:-1]
        with pytest.raises(ValueError, match="upstream"):
            validate_upstream_tree(changed)


@pytest.mark.parametrize("size", [True, False, -1, 1.0, "1", None])
def test_complete_tree_refuses_malformed_blob_byte_counts(size: object) -> None:
    payload = json.loads(TREE.read_bytes())
    readme = next(entry for entry in payload["tree"] if entry["path"] == "README.md")
    readme["size"] = size

    with pytest.raises(ValueError, match="upstream blob identity"):
        validate_upstream_tree(payload)


@pytest.fixture
def archive_intake_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path, dict[str, Any]]:
    """Keep the complete tree and archive shape with synthetic member contents."""
    members = dict.fromkeys(ADMITTED_CSV_MEMBERS, b"x")
    members[ADMITTED_CSV_MEMBERS[0]] = b""
    members["LandCover_OpenLand/Data/res_all.pdf"] = b"synthetic reference"
    members.update(
        dict.fromkeys(
            (f"LandCover_OpenLand/auxiliary-{number}.txt" for number in range(25)),
            b"auxiliary",
        )
    )
    archive_path = tmp_path / "source.zip"
    with ZipFile(archive_path, "w") as archive:
        for path, content in members.items():
            archive.writestr(path, content)
    monkeypatch.setattr(
        openland_intake,
        "ARCHIVE_SHA256",
        hashlib.sha256(archive_path.read_bytes()).hexdigest(),
    )
    monkeypatch.setattr(
        openland_intake, "ARCHIVE_EXPANDED_BYTES", sum(map(len, members.values()))
    )
    for relative in (
        openland_intake.AUTHORITY,
        openland_intake.LANDCLIM_RECEIPT,
        openland_intake.PRODUCER,
    ):
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((REPOSITORY / relative).read_bytes())
    payload = json.loads(TREE.read_bytes())
    for entry in payload["tree"]:
        name = Path(entry["path"]).name
        member = f"LandCover_OpenLand/Data/{name}"
        if member in members:
            content = members[member]
            entry["size"] = len(content)
            entry["sha"] = hashlib.sha1(
                f"blob {len(content)}\0".encode() + content, usedforsecurity=False
            ).hexdigest()
    tree_path = tmp_path / "upstream-tree.json"
    tree_path.write_text(json.dumps(payload), encoding="utf-8")
    return archive_path, tree_path, payload


def test_archive_intake_preserves_valid_sizes_and_exact_member_identity(
    tmp_path: Path, archive_intake_inputs: tuple[Path, Path, dict[str, Any]]
) -> None:
    archive_path, tree_path, payload = archive_intake_inputs
    output = tmp_path / "valid-report"
    result = openland_intake.build(tmp_path, archive_path, tree_path, output)
    assert result["exact_pinned_upstream_members"] == 26
    assert result["public_member_admissions"] == 0
    first = f"Land-cover Maps/{Path(ADMITTED_CSV_MEMBERS[0]).name}"
    target = next(entry for entry in payload["tree"] if entry["path"] == first)
    target["sha"] = "0" * 40
    tree_path.write_text(json.dumps(payload), encoding="utf-8")
    refused = tmp_path / "digest-refused"
    with pytest.raises(ValueError, match="member digest mismatch"):
        openland_intake.build(tmp_path, archive_path, tree_path, refused)
    assert not refused.exists()


@pytest.mark.parametrize(
    ("member", "size"),
    [(ADMITTED_CSV_MEMBERS[0], False), (ADMITTED_CSV_MEMBERS[1], True)],
)
def test_archive_intake_refuses_booleans_that_equal_member_sizes(
    tmp_path: Path,
    archive_intake_inputs: tuple[Path, Path, dict[str, Any]],
    member: str,
    size: bool,
) -> None:
    archive_path, tree_path, payload = archive_intake_inputs
    upstream = f"Land-cover Maps/{Path(member).name}"
    target = next(entry for entry in payload["tree"] if entry["path"] == upstream)
    target["size"] = size
    tree_path.write_text(json.dumps(payload), encoding="utf-8")
    output = tmp_path / "type-refused"

    with pytest.raises(ValueError, match="upstream blob identity"):
        openland_intake.build(tmp_path, archive_path, tree_path, output)
    assert not output.exists()


def test_matched_slices_route_to_one_modeled_authority_without_independence() -> None:
    role, rights, redistribution, route, decision, reason = classify_member(
        ADMITTED_CSV_MEMBERS[0], upstream_identity="exact_pinned_git_blob"
    )
    assert role == "pollen_derived_modeled_cover_slice"
    assert rights == SOURCE_DATA_LICENSE
    assert redistribution == "not_authorized_by_this_review"
    assert route == "existing_open_land_source_authority"
    assert decision == "private_source_review_only"
    assert reason == "modeled_source_not_independent_truth"
    with pytest.raises(ValueError, match="lacks exact upstream identity"):
        classify_member(
            ADMITTED_CSV_MEMBERS[0], upstream_identity="no_pinned_upstream_member"
        )


@pytest.mark.parametrize(
    ("member", "role", "decision"),
    [
        (
            "LandCover_OpenLand/Data/res_all.pdf",
            "source_documentation",
            "reference_only",
        ),
        ("LandCover_OpenLand/output.gpkg", "local_interpolated_derivative", "exclude"),
        (
            "LandCover_OpenLand/load_data.R",
            "local_processing_script",
            "reference_only_no_execution",
        ),
        (
            "LandCover_OpenLand/LandCover_OpenLand.Rproj",
            "local_project_configuration",
            "exclude",
        ),
        (
            "LandCover_OpenLand/.Rproj.user/user-state",
            "local_private_project_state",
            "exclude_private_state",
        ),
        (
            "LandCover_OpenLand/unrecognized.bin",
            "unresolved_member",
            "exclude_pending_member_review",
        ),
    ],
)
def test_mixed_archive_members_never_gain_implicit_admission(
    member: str, role: str, decision: str
) -> None:
    actual = classify_member(member, upstream_identity="no_pinned_upstream_member")
    assert actual[0] == role
    assert actual[2] == "not_authorized_by_this_review"
    assert actual[4] == decision
