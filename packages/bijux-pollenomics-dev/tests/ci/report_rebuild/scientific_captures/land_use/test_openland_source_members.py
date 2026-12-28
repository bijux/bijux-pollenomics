"""Keep exact OpenLand source roles and reviewed intake correspondence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.land_use import (
    openland_members as subject,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.openland_intake import (
    INTAKE_PRODUCER,
)

PREFIX = "data/surface-reference/openland-member-source-capture"
EXTRAS = frozenset(
    [
        "source-code/artifacts/science/openland-member-telemetry-custody/check_contracts.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/common_runner.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/contracts.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/execute_source.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/metadata.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/observe.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/prepare.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/run.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/runtime_contracts.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/runtime_guarded_runner.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/source_runtime.py",
    ]
)
ROLES = frozenset(
    [
        "historical-source/open-land-authority.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/check_contracts.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/common_runner.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/contracts.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/execute_source.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/metadata.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/observe.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/prepare.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/run.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/runtime_contracts.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/runtime_guarded_runner.py",
        "source-code/artifacts/science/openland-member-telemetry-custody/source_runtime.py",
        "source-code/configs/ci/report-ownership.json",
        "source-code/packages/constructed_source.py",
    ]
)


def invoke(
    monkeypatch: pytest.MonkeyPatch, repository: Path, selected: frozenset[str]
) -> None:
    """Exercise only the role seam; complete transport authentication stays separate."""
    members: dict[str, Any] = {name: {"sha256": "a" * 64, "bytes": 0} for name in ROLES}
    result = selected
    monkeypatch.setattr(subject, "validate_capsule", lambda *args: result)
    subject._validate_source_transport(repository, PREFIX, members)


def test_exact_roles_include_previously_omitted_controllers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert EXTRAS == subject.ADDITIONAL_DETACHED_SOURCE_MEMBERS
    invoke(monkeypatch, tmp_path, ROLES)


@pytest.mark.parametrize("missing", sorted(ROLES))
def test_each_source_or_controller_role_is_required(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, missing: str
) -> None:
    with pytest.raises((ReportRebuildError, ValueError)):
        invoke(monkeypatch, tmp_path, ROLES - {missing})


@pytest.mark.parametrize(
    "extra", ["source-code/undeclared.py", "publication/non-source.json"]
)
def test_unknown_source_or_publication_role_cannot_replace_a_controller(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, extra: str
) -> None:
    with pytest.raises((ReportRebuildError, ValueError)):
        invoke(monkeypatch, tmp_path, ROLES | {extra})


def test_equal_population_wrong_role_still_refuses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    wrong = ROLES - {min(ROLES)} | {"source-code/other-controller.py"}
    assert len(wrong) == len(ROLES)
    with pytest.raises((ReportRebuildError, ValueError)):
        invoke(monkeypatch, tmp_path, wrong)


def test_existing_transport_failure_is_not_rescued(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    refusal = ReportRebuildError("constructed source ancestry or raw identity failure")

    def refused(*args: object) -> object:
        raise refusal

    monkeypatch.setattr(subject, "validate_capsule", refused)
    members: dict[str, Any] = {name: {"sha256": "a" * 64, "bytes": 0} for name in ROLES}
    with pytest.raises(ReportRebuildError) as caught:
        subject._validate_source_transport(tmp_path, PREFIX, members)
    assert caught.value is refusal


@pytest.mark.parametrize(
    "foreign",
    ["source-code/configs/ci/unknown.json", "source-code/docs/unreviewed.py"],
)
def test_declared_foreign_control_or_document_is_not_admitted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, foreign: str
) -> None:
    """Reject foreign roles even when both member and detached catalogues declare them."""
    members: dict[str, Any] = {
        name: {"sha256": "a" * 64, "bytes": 0} for name in ROLES | {foreign}
    }
    selected = frozenset(members)
    monkeypatch.setattr(subject, "validate_capsule", lambda *args: selected)
    with pytest.raises((ReportRebuildError, ValueError)):
        subject._validate_source_transport(tmp_path, PREFIX, members)


@pytest.fixture
def retained_intake_inputs(tmp_path: Path) -> tuple[bytes, bytes, dict[str, Any]]:
    """Set up the retained producer and report identity without source acquisition."""
    producer = b'        or not isinstance(entry.get("size"), int)\n'
    receipt = b'{"datasets":[{"dataset_id":"937075"}]}\n'
    for relative, content in (
        (INTAKE_PRODUCER, producer),
        (subject.LANDCLIM_RECEIPT, receipt),
        (subject.LANDCLIM_PREDECESSOR_RECEIPT, receipt),
    ):
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    report = {
        "public_member_admissions": 0,
        "rights": {"public_map_or_export_authorized": False},
        "inputs": {
            INTAKE_PRODUCER: hashlib.sha256(producer).hexdigest(),
            subject.LANDCLIM_RECEIPT: hashlib.sha256(receipt).hexdigest(),
        },
    }
    return producer, receipt, report


def test_current_report_changes_only_the_verified_producer_pin(
    tmp_path: Path, retained_intake_inputs: tuple[bytes, bytes, dict[str, Any]]
) -> None:
    producer, receipt, retained_report = retained_intake_inputs
    observed = subject._validate_current_intake_report(
        tmp_path, producer, receipt, retained_report
    )
    assert json.loads(observed) == retained_report
    corrected = b'        or type(entry.get("size")) is not int\n'
    (tmp_path / INTAKE_PRODUCER).write_bytes(corrected)
    observed = subject._validate_current_intake_report(
        tmp_path, producer, receipt, retained_report
    )
    expected = {
        **retained_report,
        "inputs": {
            **retained_report["inputs"],
            INTAKE_PRODUCER: hashlib.sha256(corrected).hexdigest(),
        },
    }
    assert json.loads(observed) == expected


def test_unrelated_current_producer_bytes_refuse(
    tmp_path: Path, retained_intake_inputs: tuple[bytes, bytes, dict[str, Any]]
) -> None:
    producer, receipt, retained_report = retained_intake_inputs
    (tmp_path / INTAKE_PRODUCER).write_bytes(
        b'        or type(entry.get("size")) is int\n'
    )

    with pytest.raises(ReportRebuildError, match="reviewed byte-count check"):
        subject._validate_current_intake_report(
            tmp_path, producer, receipt, retained_report
        )


def test_unrecognized_receipt_epoch_refuses(
    tmp_path: Path, retained_intake_inputs: tuple[bytes, bytes, dict[str, Any]]
) -> None:
    producer, receipt, retained_report = retained_intake_inputs
    (tmp_path / subject.LANDCLIM_RECEIPT).write_bytes(receipt + b"\n")

    with pytest.raises(ReportRebuildError, match="LandClim receipt epochs differ"):
        subject._validate_current_intake_report(
            tmp_path, producer, receipt, retained_report
        )
