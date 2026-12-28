"""Source-owned Rootsi/LandClim overlap and independence refusals."""

from __future__ import annotations

from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.rootsi_landclim_overlap import (
    EXPECTED_CANDIDATE_SHA256,
    HISTORICAL_RECEIPT_PATH,
    PREDECESSOR_RECEIPT,
    RAW_METADATA,
    ROOTSI,
    SITES,
    build,
    reconcile,
    verify_candidate_inputs,
)

REPOSITORY = Path(__file__).resolve().parents[4]


def test_review_inputs_are_complete_tracked_candidate_bytes(tmp_path: Path) -> None:
    assert ROOTSI.parts[:3] == ("data", "landclim", "review")
    source = REPOSITORY / ROOTSI
    manifest = verify_candidate_inputs(source)
    assert manifest["output_contract"]["candidate_pair_identity_sha256"]
    for name, expected_sha in EXPECTED_CANDIDATE_SHA256.items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == expected_sha

    changed = tmp_path / "changed"
    changed.mkdir()
    for name in EXPECTED_CANDIDATE_SHA256:
        shutil.copyfile(source / name, changed / name)
    (changed / "rootsi-crosswalk.csv").write_bytes(
        (changed / "rootsi-crosswalk.csv").read_bytes() + b"\n"
    )
    with pytest.raises(ValueError, match="digest changed"):
        verify_candidate_inputs(changed)
    (changed / "rootsi-crosswalk.csv").unlink()
    with pytest.raises(ValueError, match="input set changed"):
        verify_candidate_inputs(changed)

    linked = tmp_path / "linked"
    linked.symlink_to(source, target_is_directory=True)
    with pytest.raises(ValueError, match="input set changed"):
        verify_candidate_inputs(linked)


@pytest.fixture(scope="module")
def source_rows() -> tuple[
    list[dict[str, Any]], list[dict[str, str]], list[dict[str, str]]
]:
    publication = [
        json.loads(line)
        for line in (REPOSITORY / ROOTSI / "publication-candidates.jsonl")
        .read_text()
        .splitlines()
    ]
    with (REPOSITORY / ROOTSI / "rootsi-crosswalk.csv").open(newline="") as handle:
        crosswalk = list(csv.DictReader(handle))
    with (REPOSITORY / SITES).open(newline="") as handle:
        sites = list(csv.DictReader(handle))
    return publication, crosswalk, sites


def test_all_candidates_join_without_independent_truth(
    source_rows: tuple[
        list[dict[str, Any]], list[dict[str, str]], list[dict[str, str]]
    ],
) -> None:
    rows = reconcile(*source_rows)
    assert len(rows) == 79
    assert len({row["site_record_id"] for row in rows}) == 79
    assert all(
        row["independent_ground_truth"] == "refused_candidate_overlap" for row in rows
    )
    assert all(row["exact_grid_window_contribution"] == "unresolved" for row in rows)
    assert all(row["authenticated_workbook_identity"] == "unresolved" for row in rows)
    assert sum(row["coverage_comparability"] == "refused" for row in rows) == 44
    eke = next(row for row in rows if row["publication_sequence"] == "EKE")
    assert (
        eke["rootsi_samples"],
        eke["publication_samples"],
        eke["samples_agree"],
    ) == ("25", "42", "false")


def test_duplicate_site_candidate_is_refused(
    source_rows: tuple[
        list[dict[str, Any]], list[dict[str, str]], list[dict[str, str]]
    ],
) -> None:
    publication, crosswalk, sites = deepcopy(source_rows)
    candidate_ids = {
        f"937075:{row['publication_sequence_raw']}"
        for row in publication
        if row["candidate_status"] == "unique_rootsi_metadata_candidate"
    }
    other = next(
        row
        for row in sites
        if row["record_id"].startswith("937075:")
        and row["record_id"] not in candidate_ids
    )
    other["record_id"] = "937075:ABB"
    with pytest.raises(ValueError, match="site join is not unique"):
        reconcile(publication, crosswalk, sites)


def test_country_and_sample_drift_are_refused(
    source_rows: tuple[
        list[dict[str, Any]], list[dict[str, str]], list[dict[str, str]]
    ],
) -> None:
    publication, crosswalk, sites = deepcopy(source_rows)
    target = next(row for row in sites if row["record_id"] == "937075:ABB")
    target["country"] = "Finland"
    with pytest.raises(ValueError, match="site metadata"):
        reconcile(publication, crosswalk, sites)
    target["country"] = "Sweden"
    target["popup_rows_json"] = target["popup_rows_json"].replace(
        '["Pollen samples", "107"]', '["Pollen samples", "108"]'
    )
    with pytest.raises(ValueError, match="site metadata"):
        reconcile(publication, crosswalk, sites)


def test_refused_coverage_cannot_become_numeric_without_source_change(
    source_rows: tuple[
        list[dict[str, Any]], list[dict[str, str]], list[dict[str, str]]
    ],
) -> None:
    publication, crosswalk, sites = deepcopy(source_rows)
    alan = next(row for row in sites if row["record_id"] == "937075:ALAN")
    alan["time_start_bp"] = "0"
    with pytest.raises(ValueError, match="temporal meaning"):
        reconcile(publication, crosswalk, sites)


def test_governed_review_is_byte_identical_to_source_replay(tmp_path: Path) -> None:
    output = tmp_path / "overlap"
    build(REPOSITORY, output)
    governed = REPOSITORY / "docs/report/source-relations/rootsi-landclim-overlap"
    for name in ("overlap.csv", "report.json"):
        assert (output / name).read_bytes() == (governed / name).read_bytes()


@pytest.fixture
def source_repository(tmp_path: Path) -> Path:
    repository = tmp_path / "source"
    for path in (ROOTSI, RAW_METADATA.parent):
        shutil.copytree(REPOSITORY / path, repository / path)
    for path in (PREDECESSOR_RECEIPT, SITES):
        destination = repository / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPOSITORY / path, destination)
    return repository


@pytest.mark.parametrize(
    "relative_path",
    (
        PREDECESSOR_RECEIPT,
        HISTORICAL_RECEIPT_PATH,
        RAW_METADATA,
        RAW_METADATA.with_name("landclim_i_land_cover_types.xlsx"),
    ),
)
def test_source_replay_refuses_one_byte_changes(
    source_repository: Path, relative_path: Path
) -> None:
    changed = source_repository / relative_path
    data = changed.read_bytes()
    changed.write_bytes(bytes((data[0] ^ 1,)) + data[1:])
    output = source_repository / "overlap"
    with pytest.raises(
        ValueError,
        match=r"LandClim (?:predecessor receipt|current (?:receipt|asset)) digest differs",
    ):
        build(source_repository, output)
    assert not output.exists()


def test_source_replay_binds_only_the_consumed_site_projection(
    source_repository: Path,
) -> None:
    sites = source_repository / SITES
    data = sites.read_bytes()
    other_dataset = data.replace(b"900966:", b"900967:", 1)
    assert other_dataset != data
    sites.write_bytes(other_dataset)
    output = source_repository / "overlap"
    build(source_repository, output)
    governed = REPOSITORY / "docs/report/source-relations/rootsi-landclim-overlap"
    assert (output / "report.json").read_bytes() == (
        governed / "report.json"
    ).read_bytes()

    changed = data.replace(b"937075:", b"937076:", 1)
    assert changed != data
    sites.write_bytes(changed)
    refused = source_repository / "refused"
    with pytest.raises(ValueError, match="site ledger differs"):
        build(source_repository, refused)
    assert not refused.exists()
