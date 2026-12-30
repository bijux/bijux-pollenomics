"""Keep reviewed source admission aligned with independently owned report paths."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import (
    ReportRebuildError,
    canonical_json_sha256,
)
from bijux_pollenomics_dev.ci.report_rebuild.maintained_sources import (
    MAINTAINED_ROLE_PATHS,
    _require_reviewed_membership,
)

REPOSITORY = Path(__file__).resolve().parents[6]


@pytest.mark.parametrize("role", tuple(MAINTAINED_ROLE_PATHS))
def test_reviewed_membership_matches_current_ownership(role: str) -> None:
    owners = json.loads((REPOSITORY / "configs/ci/report-ownership.json").read_bytes())[
        "owners"
    ]
    paths = sorted(
        path for owner in owners if owner["role"] == role for path in owner["paths"]
    )
    count, digest = MAINTAINED_ROLE_PATHS[role]
    assert len(paths) == len(set(paths)) == count
    assert canonical_json_sha256(paths) == digest


@pytest.mark.parametrize(
    "name", ("transport-sensitivity.json", "regional-extent-sensitivity.json")
)
def test_nordic_transport_protocols_are_reviewed_configuration(name: str) -> None:
    path = (
        "docs/report/pollen-reconstruction/nordic-static-basin-scenarios/"
        "assumptions/" + name
    )
    owners = json.loads((REPOSITORY / "configs/ci/report-ownership.json").read_bytes())[
        "owners"
    ]
    matching = [owner for owner in owners if path in owner["paths"]]
    assert len(matching) == 1
    assert matching[0]["role"] == "maintained_configuration"


def test_matched_physical_forward_protocol_has_one_configuration_owner() -> None:
    path = (
        "docs/report/pollen-reconstruction/matched-pollen-forward/"
        "assumptions/protocol.json"
    )
    owners = json.loads((REPOSITORY / "configs/ci/report-ownership.json").read_bytes())[
        "owners"
    ]
    matching = [owner for owner in owners if path in owner["paths"]]
    assert len(matching) == 1
    assert matching[0]["owner_id"] == (
        "pollen-reconstruction/matched-pollen-forward/protocol"
    )
    assert matching[0]["role"] == "maintained_configuration"
    assert matching[0]["paths"] == [path]
    assert matching[0]["producer_paths"] == []
    assert matching[0]["producer_inputs"] == []


@pytest.mark.parametrize("change", ["same_count_replacement", "different_role"])
def test_reviewed_admission_refuses_unreviewed_path_and_role_changes(
    change: str,
) -> None:
    owners = json.loads((REPOSITORY / "configs/ci/report-ownership.json").read_bytes())[
        "owners"
    ]
    paths = {
        role: sorted(
            path for owner in owners if owner["role"] == role for path in owner["paths"]
        )
        for role in MAINTAINED_ROLE_PATHS
    }
    original_counts = {role: len(rows) for role, rows in paths.items()}
    _require_reviewed_membership(paths, original_counts)
    if change == "same_count_replacement":
        paths["maintained_configuration"][-1] = "docs/report/unreviewed/protocol.json"
    else:
        paths["maintained_configuration"].append(paths["maintained_editorial"].pop())
    with pytest.raises(ReportRebuildError, match="reviewed .* path set changed"):
        _require_reviewed_membership(
            paths, {role: len(rows) for role, rows in paths.items()}
        )
